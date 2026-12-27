"""RAG 混合检索：BM25 + 向量各取 Top20，RRF(k=60) 融合返回 Top-K。

引擎由 `RAG_ENGINE` 配置切换：
- `milvus`（默认）：Milvus 向量 + BM25 双路 RRF；
- `hybrid`：在双路基础上引入 SAG2（BM25 + JEV 多跳）作为第三路做三路 RRF；
- `sag2`：仅使用 SAG2 CLI 检索（不依赖 Milvus/Embedding），元数据由文档解析补齐。
"""

from __future__ import annotations

import hashlib
import logging
import math
import os
import re
from collections import defaultdict
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from finops.core.config import Settings, get_settings
from finops.db.milvus import client as milvus_client
from finops.rag import loader, sag2
from finops.rag.embedder import get_embedder
from finops.rag.graph_retriever import GraphRetriever
from finops.rag.sag2 import Sag2Unavailable

logger = logging.getLogger(__name__)

MAX_PER_SOURCE = 2
RECALL_MULTIPLIER = 2
EXCERPT_CHARS = 160
RECALL_TOP_K = 20
RRF_K = 60
COVERAGE_LOW_THRESHOLD = 0.55
COVERAGE_LOW_HINT = "coverage_low"
RAG_ENGINE_MILVUS = "milvus"
RAG_ENGINE_HYBRID = "hybrid"
RAG_ENGINE_SAG2 = "sag2"

_ASCII_TOKEN_RE = re.compile(r"[a-z0-9_]+")
_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")


def tokenize(text: str) -> list[str]:
    """轻量中英文分词：ASCII 单词小写化 + CJK 二元组（单字保留）。"""
    lowered = text.lower()
    tokens = _ASCII_TOKEN_RE.findall(lowered)
    for run in _CJK_RUN_RE.findall(lowered):
        if len(run) == 1:
            tokens.append(run)
            continue
        tokens.extend(run[index : index + 2] for index in range(len(run) - 1))
    return tokens


def _excerpt(text: str) -> str:
    flat = " ".join(text.split())
    if len(flat) <= EXCERPT_CHARS:
        return flat
    return flat[: EXCERPT_CHARS - 1] + "…"


def _normalize_tags(value: Any) -> list[str]:
    if isinstance(value, (list, tuple, set)):
        return [str(item) for item in value]
    if isinstance(value, str) and value.strip():
        return [item.strip() for item in value.split(",") if item.strip()]
    return []


def _normalize_hit(hit: Mapping[str, Any]) -> dict[str, Any]:
    chunk_id = str(hit.get("chunk_id") or hit.get("id") or "")
    source = str(hit.get("source") or "")
    title = str(hit.get("title") or hit.get("doc_title") or "")
    doc_title = str(hit.get("doc_title") or title or "")
    doc_id = str(hit.get("doc_id") or "")
    if not doc_id:
        doc_id = hashlib.sha1(source.encode("utf-8")).hexdigest()[:16] if source else chunk_id
    if not title:
        title = doc_title or source
    return {
        "chunk_id": chunk_id,
        "text": str(hit.get("text") or ""),
        "source": source,
        "doc_id": doc_id,
        "doc_title": doc_title or title,
        "title": title,
        "chunk_index": hit.get("chunk_index") if hit.get("chunk_index") is not None else 0,
        "url": str(hit.get("url") or ""),
        "category": str(hit.get("category") or ""),
        "product": str(hit.get("product") or ""),
        "phase": str(hit.get("phase") or ""),
        "tags": _normalize_tags(hit.get("tags")),
        "updated_at": str(hit.get("updated_at") or ""),
        "score": float(hit.get("score") or 0.0),
        "vector_score": float(hit.get("vector_score") or hit.get("score") or 0.0),
        "bm25_score": float(hit.get("bm25_score") or 0.0),
        "sag2_score": float(hit.get("sag2_score") or 0.0),
        "rrf_score": float(hit.get("rrf_score") or 0.0),
        "text_length": len(str(hit.get("text") or "")),
    }


def _hit_view(hit: Mapping[str, Any], recall_rank: int, **extra: Any) -> dict[str, Any]:
    text = str(hit.get("text") or "")
    normalized = _normalize_hit(hit)
    return {
        "recall_rank": recall_rank,
        **extra,
        "chunk_id": normalized["chunk_id"],
        "doc_id": normalized["doc_id"],
        "doc_title": normalized["doc_title"],
        "title": normalized["title"],
        "source": normalized["source"],
        "url": normalized["url"],
        "score": normalized["score"],
        "vector_score": normalized["vector_score"],
        "bm25_score": normalized["bm25_score"],
        "sag2_score": normalized["sag2_score"],
        "rrf_score": normalized["rrf_score"],
        "chunk_index": normalized["chunk_index"],
        "category": normalized["category"],
        "product": normalized["product"],
        "phase": normalized["phase"],
        "tags": normalized["tags"],
        "updated_at": normalized["updated_at"],
        "text_length": len(text),
        "excerpt": _excerpt(text),
    }


def bm25_search(
    query: str,
    docs: Sequence[Mapping[str, Any]],
    top_k: int = RECALL_TOP_K,
    *,
    k1: float = 1.5,
    b: float = 0.75,
) -> list[dict[str, Any]]:
    """纯 Python BM25 关键词召回（语料为 Milvus 标量查询得到的候选切片）。"""
    query_tokens = tokenize(query)
    if not query_tokens or not docs:
        return []
    tokenized_docs: list[list[str]] = []
    for doc in docs:
        text = f"{doc.get('title') or ''} {doc.get('doc_title') or ''} {doc.get('text') or ''}"
        tokenized_docs.append(tokenize(text))
    doc_count = len(tokenized_docs)
    avgdl = sum(len(tokens) for tokens in tokenized_docs) / max(doc_count, 1) or 1.0
    df: dict[str, int] = defaultdict(int)
    for tokens in tokenized_docs:
        for token in set(tokens):
            df[token] += 1
    scored: list[tuple[float, int, dict[str, Any]]] = []
    for index, (doc, tokens) in enumerate(zip(docs, tokenized_docs, strict=True)):
        if not tokens:
            continue
        freq: dict[str, int] = defaultdict(int)
        for token in tokens:
            freq[token] += 1
        score = 0.0
        dl = len(tokens)
        for token in query_tokens:
            tf = freq.get(token, 0)
            if not tf:
                continue
            idf = math.log(1 + (doc_count - df[token] + 0.5) / (df[token] + 0.5))
            denominator = tf + k1 * (1 - b + b * dl / avgdl)
            score += idf * (tf * (k1 + 1)) / denominator
        if score <= 0:
            continue
        item = _normalize_hit(doc)
        item["bm25_score"] = float(score)
        item["score"] = item["vector_score"]
        scored.append((float(score), index, item))
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return [item for _, _, item in scored[:top_k]]


def rrf_fuse(
    vector_hits: Sequence[Mapping[str, Any]],
    bm25_hits: Sequence[Mapping[str, Any]],
    *,
    k: int = RRF_K,
    sag2_hits: Sequence[Mapping[str, Any]] = (),
    graph_hits: Sequence[Mapping[str, Any]] = (),
) -> list[dict[str, Any]]:
    """Reciprocal Rank Fusion：按各路名次累加 1/(k+rank)，向量分数保留为 score。"""
    fused_scores: dict[str, float] = defaultdict(float)
    best: dict[str, dict[str, Any]] = {}
    vector_ranks: dict[str, int] = {}
    bm25_ranks: dict[str, int] = {}
    sag2_ranks: dict[str, int] = {}
    graph_ranks: dict[str, int] = {}

    def key_for(hit: Mapping[str, Any]) -> str:
        normalized = _normalize_hit(hit)
        return normalized["chunk_id"] or f"{normalized['source']}:{normalized['title']}"

    for rank, hit in enumerate(vector_hits, start=1):
        normalized = _normalize_hit(hit)
        key = key_for(hit)
        vector_ranks[key] = rank
        normalized["vector_score"] = float(hit.get("score") or normalized["score"] or 0.0)
        normalized["score"] = normalized["vector_score"]
        normalized["rrf_score"] = 0.0
        normalized["bm25_score"] = float(hit.get("bm25_score") or 0.0)
        best[key] = normalized
        fused_scores[key] += 1.0 / (k + rank)

    for rank, hit in enumerate(bm25_hits, start=1):
        key = key_for(hit)
        bm25_ranks[key] = rank
        normalized = _normalize_hit(hit)
        bm25_score = float(hit.get("bm25_score") or normalized["bm25_score"] or 0.0)
        if key in best:
            existing = best[key]
            existing["bm25_score"] = bm25_score
            for field in ("doc_id", "doc_title", "source", "url", "category", "product", "phase"):
                if not existing.get(field) and normalized.get(field):
                    existing[field] = normalized[field]
            if not existing.get("tags") and normalized.get("tags"):
                existing["tags"] = normalized["tags"]
        else:
            normalized["vector_score"] = 0.0
            normalized["score"] = 0.0
            normalized["bm25_score"] = bm25_score
            normalized["rrf_score"] = 0.0
            best[key] = normalized
        fused_scores[key] += 1.0 / (k + rank)

    for rank, hit in enumerate(sag2_hits, start=1):
        key = key_for(hit)
        sag2_ranks[key] = rank
        normalized = _normalize_hit(hit)
        sag2_score = float(hit.get("sag2_score") or normalized["sag2_score"] or 1.0 / rank)
        if key in best:
            existing = best[key]
            existing["sag2_score"] = sag2_score
            for field in ("doc_id", "doc_title", "source", "url", "category", "product", "phase"):
                if not existing.get(field) and normalized.get(field):
                    existing[field] = normalized[field]
            if not existing.get("tags") and normalized.get("tags"):
                existing["tags"] = normalized["tags"]
            if not existing.get("title") and normalized.get("title"):
                existing["title"] = normalized["title"]
        else:
            normalized["vector_score"] = 0.0
            normalized["score"] = 0.0
            normalized["bm25_score"] = 0.0
            normalized["sag2_score"] = sag2_score
            normalized["rrf_score"] = 0.0
            best[key] = normalized
        fused_scores[key] += 1.0 / (k + rank)

    for rank, hit in enumerate(graph_hits, start=1):
        key = key_for(hit)
        graph_ranks[key] = rank
        normalized = _normalize_hit(hit)
        graph_score = float(hit.get("score") or normalized["score"] or 1.0 / rank)
        if key in best:
            existing = best[key]
            existing["graph"] = True
            existing["graph_score"] = graph_score
            for field in ("doc_id", "doc_title", "source", "url", "category", "product", "phase"):
                if not existing.get(field) and normalized.get(field):
                    existing[field] = normalized[field]
            if not existing.get("title") and normalized.get("title"):
                existing["title"] = normalized["title"]
        else:
            normalized["vector_score"] = 0.0
            normalized["score"] = 0.0
            normalized["bm25_score"] = 0.0
            normalized["sag2_score"] = 0.0
            normalized["rrf_score"] = 0.0
            normalized["graph"] = True
            normalized["graph_score"] = graph_score
            best[key] = normalized
        fused_scores[key] += 1.0 / (k + rank)

    ordered_keys = sorted(
        best,
        key=lambda key: (
            -fused_scores[key],
            vector_ranks.get(key, 10**9),
            bm25_ranks.get(key, 10**9),
            sag2_ranks.get(key, 10**9),
            graph_ranks.get(key, 10**9),
            key,
        ),
    )
    fused: list[dict[str, Any]] = []
    for key in ordered_keys:
        item = dict(best[key])
        item["rrf_score"] = fused_scores[key]
        item["score"] = item.get("vector_score", 0.0)
        fused.append(item)
    return fused


def embedding_info() -> dict[str, Any]:
    """返回当前检索链路的 embedding 元数据（无 Key 降级 Hash 向量）。"""
    settings = get_settings()
    is_dashscope = bool(settings.dashscope_api_key)
    return {
        "provider": "dashscope" if is_dashscope else "hash",
        "model": settings.embedding_model if is_dashscope else "hash-embedder",
        "dim": settings.embedding_dim,
        "degraded": not is_dashscope,
    }


def coverage_hint(
    hits: Sequence[Mapping[str, Any]], *, engine: str | None = None
) -> str | None:
    """Top1 向量相似度低于 0.55 或无命中时返回 coverage_low。

    SAG2 引擎有命中即视为覆盖充分；hybrid 中由 SAG2 第三路命中的 Top1 也不判低覆盖。
    """
    resolved = (engine or get_settings().rag_engine).strip().lower()
    if not hits:
        return COVERAGE_LOW_HINT
    if resolved == RAG_ENGINE_SAG2:
        return None
    top = hits[0]
    top_score = float(top.get("score") or 0.0)
    if (
        resolved == RAG_ENGINE_HYBRID
        and top_score < COVERAGE_LOW_THRESHOLD
        and float(top.get("sag2_score") or 0.0) > 0.0
    ):
        return None
    if top_score < COVERAGE_LOW_THRESHOLD:
        return COVERAGE_LOW_HINT
    return None


def search_degraded(engine: str | None = None) -> bool:
    """当前检索引擎是否处于降级状态（SAG2 引擎不依赖 Embedding）。"""
    resolved = (engine or get_settings().rag_engine).strip().lower()
    if resolved == RAG_ENGINE_SAG2:
        return False
    return bool(embedding_info().get("degraded", False))


def _squash_text(value: str) -> str:
    return " ".join(str(value or "").split()).lower()


def _matches_filters(meta: Mapping[str, Any], filters: Mapping[str, Any] | None) -> bool:
    if not filters:
        return True
    for key in ("doc_id", "category", "product", "phase"):
        expected = str(filters.get(key) or "").strip()
        if expected and str(meta.get(key) or "") != expected:
            return False
    required_tags = _normalize_tags(filters.get("tags"))
    if required_tags:
        own_tags = set(_normalize_tags(meta.get("tags")))
        if any(tag not in own_tags for tag in required_tags):
            return False
    return True


def _clean_relative_path(raw: str) -> str:
    rel = str(raw or "").replace("\\", "/").strip()
    while rel.startswith("./"):
        rel = rel[2:]
    return rel.lstrip("/")


def _resolve_sag2_file(item: Mapping[str, Any], root: Path) -> tuple[str, Path | None]:
    """解析 SAG2 返回的文件路径，返回（相对知识目录的 source，本地文件路径）。"""
    root_resolved = root.resolve()
    raw_abs = str(item.get("absolute_path") or "").strip().strip('"')
    candidate: Path | None = None
    if raw_abs:
        normalized = raw_abs.replace("\\", "/")
        if normalized.startswith("//?/"):
            normalized = normalized[4:]
        candidate = Path(normalized)
    raw_path = _clean_relative_path(str(item.get("path") or ""))
    if candidate is None and raw_path:
        candidate = root_resolved / raw_path
    source = ""
    file_path: Path | None = None
    if candidate is not None:
        try:
            resolved = candidate.resolve()
        except OSError:
            resolved = candidate
        if resolved.is_file():
            file_path = resolved
        try:
            source = resolved.relative_to(root_resolved).as_posix()
        except ValueError:
            source = raw_path or resolved.name
    return source, file_path


def _match_source_chunk(
    source: str,
    content: str,
    heading: str,
    chunks_by_source: Mapping[str, Sequence[Mapping[str, Any]]],
) -> Mapping[str, Any] | None:
    candidates = chunks_by_source.get(source) or ()
    if not candidates:
        return None
    heading_key = _squash_text(heading)
    if heading_key:
        for chunk in candidates:
            title_key = _squash_text(str(chunk.get("title") or ""))
            if title_key and (
                title_key == heading_key
                or title_key in heading_key
                or heading_key in title_key
            ):
                return chunk
    content_key = _squash_text(content)
    if content_key:
        probe = content_key[:80]
        for chunk in candidates:
            chunk_text = _squash_text(str(chunk.get("text") or ""))
            if chunk_text and (probe in chunk_text or chunk_text[:80] in content_key):
                return chunk
    return None


def _sag2_to_hits(
    raw_hits: Sequence[Mapping[str, Any]],
    *,
    knowledge_root: Path,
    corpus: Sequence[Mapping[str, Any]] = (),
    filters: Mapping[str, Any] | None = None,
    require_corpus_match: bool = False,
) -> list[dict[str, Any]]:
    """把 SAG2 证据条目转换为项目统一 hit 结构（补齐元数据并校验过滤条件）。"""
    chunks_by_source: dict[str, list[Mapping[str, Any]]] = defaultdict(list)
    for chunk in corpus:
        source_key = str(chunk.get("source") or "")
        if source_key:
            chunks_by_source[source_key].append(chunk)
    converted: list[dict[str, Any]] = []
    for raw in raw_hits:
        source, file_path = _resolve_sag2_file(raw, knowledge_root)
        if not source:
            continue
        if require_corpus_match and source not in chunks_by_source:
            continue
        content = str(raw.get("content") or "")
        heading = str(raw.get("heading") or "")
        matched = _match_source_chunk(source, content, heading, chunks_by_source)
        if matched is not None:
            base = dict(matched)
            chunk_id = str(matched.get("chunk_id") or matched.get("id") or "")
            text = str(matched.get("text") or "") or content
        else:
            if source in chunks_by_source:
                base = dict(chunks_by_source[source][0])
            else:
                if file_path is None or not file_path.is_file():
                    continue
                meta = loader.document_metadata(file_path, source)
                base = {
                    "source": source,
                    "doc_id": meta.get("doc_id") or "",
                    "doc_title": meta.get("title") or "",
                    "title": meta.get("title") or file_path.stem,
                    "url": meta.get("url") or "",
                    "category": meta.get("category") or "",
                    "product": meta.get("product") or "",
                    "phase": meta.get("phase") or "",
                    "tags": list(meta.get("tags") or []),
                    "updated_at": meta.get("updated_at") or "",
                    "chunk_index": 0,
                }
            start_line = raw.get("start_line")
            end_line = raw.get("end_line")
            digest = hashlib.sha1(
                f"{source}:{start_line}:{end_line}:{content[:64]}".encode()
            ).hexdigest()[:16]
            chunk_id = f"sag2:{digest}"
            text = content
        if not _matches_filters(base, filters) or not text:
            continue
        rank = int(raw.get("rank") or len(converted) + 1)
        hit = _normalize_hit(
            {
                **base,
                "chunk_id": chunk_id,
                "text": text,
                "title": heading or base.get("title") or base.get("doc_title") or source,
                "score": 0.0,
                "vector_score": 0.0,
                "bm25_score": 0.0,
                "sag2_score": 1.0 / rank,
            }
        )
        hit["sag2_score"] = 1.0 / rank
        converted.append(hit)
    return converted


def _select_hits(
    fused: Sequence[Mapping[str, Any]], top_k: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    selected: list[dict[str, Any]] = []
    raw_selected: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    for rank, hit in enumerate(fused, start=1):
        if len(raw_selected) >= top_k:
            dropped.append(_hit_view(hit, rank, drop_reason="RRF 融合名次超出 Top-K"))
            continue
        raw_selected.append(dict(hit))
        view = _hit_view(hit, rank, rerank_rank=len(selected) + 1)
        # 选中切片附带原文，供检索增强生成组装上下文；API 层 schema 仅输出 excerpt
        view["text"] = str(hit.get("text") or "")
        selected.append(view)
    return selected, dropped, raw_selected


async def _run_sag2_only(
    query: str,
    top_k: int,
    filters: Mapping[str, Any] | None,
    settings: Settings,
    knowledge_root: Path,
    sag2_meta: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    raw_hits = await sag2.search(query, top_k=RECALL_TOP_K, knowledge_root=knowledge_root)
    sag2_hits = _sag2_to_hits(raw_hits, knowledge_root=knowledge_root, filters=filters)
    sag2_meta["ok"] = True
    sag2_meta["total"] = len(sag2_hits)
    fused = rrf_fuse([], [], k=RRF_K, sag2_hits=sag2_hits)
    for hit in fused:
        hit["score"] = float(hit.get("sag2_score") or 0.0)
    selected, dropped, raw_selected = _select_hits(fused, top_k)
    mode = settings.sag2_mode
    result = {
        "query": query,
        "top_k": top_k,
        "filters": dict(filters or {}),
        "engine": RAG_ENGINE_SAG2,
        "embedding": embedding_info(),
        "degraded": False,
        "hint": coverage_hint(fused[:top_k], engine=RAG_ENGINE_SAG2),
        "sag2": sag2_meta,
        "recall": {
            "method": f"sag2_{mode}",
            "index": "FTS5" if mode == "fast" else "JEV",
            "metric": "BM25",
            "nprobe": 0,
            "ef": None,
            "limit": RECALL_TOP_K,
            "rrf_k": RRF_K,
            "total": len(fused),
            "vector_total": 0,
            "bm25_total": 0,
            "sag2_total": len(sag2_hits),
            "hits": [_hit_view(hit, rank) for rank, hit in enumerate(fused, start=1)],
        },
        "rerank": {
            "method": "rrf",
            "rule": (
                f"SAG2（{mode}）取 Top{RECALL_TOP_K}，RRF(k={RRF_K}) 排序后截取 Top-{top_k}"
            ),
            "k": RRF_K,
            "max_per_source": MAX_PER_SOURCE,
            "top_k": top_k,
            "selected": selected,
            "dropped": dropped,
        },
    }
    return result, raw_selected


async def _run(
    query: str,
    top_k: int,
    filters: Mapping[str, Any] | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    settings = get_settings()
    engine = settings.rag_engine.strip().lower()
    knowledge_root = settings.knowledge_dir
    sag2_meta: dict[str, Any] = {
        "enabled": engine in {RAG_ENGINE_HYBRID, RAG_ENGINE_SAG2},
        "mode": settings.sag2_mode,
        "ok": False,
        "total": 0,
        "error": None,
    }
    if engine == RAG_ENGINE_SAG2:
        return await _run_sag2_only(
            query, top_k, filters, settings, knowledge_root, sag2_meta
        )

    embedder = get_embedder()
    vector = (await embedder.embed([query]))[0]
    if filters:
        vector_hits = milvus_client.search_chunks(
            vector, top_k=RECALL_TOP_K, filters=filters
        )
        corpus = milvus_client.query_chunks(filters=filters)
    else:
        vector_hits = milvus_client.search_chunks(vector, top_k=RECALL_TOP_K)
        corpus = milvus_client.query_chunks()
    bm25_hits = bm25_search(query, corpus, top_k=RECALL_TOP_K)
    # 图谱路（Neo4j 已配置时启用；实体识别失败或图谱不可用自动降级为空）
    graph_enabled = bool(os.environ.get("NEO4J_URI", "").strip())
    graph_degraded = False
    graph_hits: list[dict[str, Any]] = []
    if graph_enabled:
        try:
            graph_hits = await GraphRetriever().search(query, top_k=RECALL_TOP_K)
        except Exception as exc:  # noqa: BLE001 - 图谱路失败不能拖垮检索主链路
            graph_degraded = True
            logger.warning("图谱路检索不可用，降级为向量+BM25: %s", exc)
    sag2_hits: list[dict[str, Any]] = []
    if engine == RAG_ENGINE_HYBRID:
        try:
            raw_sag2 = await sag2.search(
                query, top_k=RECALL_TOP_K, knowledge_root=knowledge_root
            )
            sag2_hits = _sag2_to_hits(
                raw_sag2,
                knowledge_root=knowledge_root,
                corpus=corpus,
                filters=filters,
                require_corpus_match=bool(filters),
            )
            sag2_meta["ok"] = True
            sag2_meta["total"] = len(sag2_hits)
        except Sag2Unavailable as exc:
            sag2_meta["error"] = str(exc)
            logger.warning("SAG2 第三路检索不可用，降级为向量+BM25: %s", exc)
    fused = rrf_fuse(
        vector_hits, bm25_hits, k=RRF_K, sag2_hits=sag2_hits, graph_hits=graph_hits
    )
    selected, dropped, raw_selected = _select_hits(fused, top_k)

    info = embedding_info()
    if engine == RAG_ENGINE_HYBRID:
        method = "hybrid_bm25_vector_sag2"
        rule = (
            f"BM25 与向量各取 Top{RECALL_TOP_K}，SAG2 取 Top{RECALL_TOP_K}，"
            f"RRF(k={RRF_K}) 融合后截取 Top-{top_k}"
        )
    else:
        method = "hybrid_bm25_vector"
        rule = f"BM25 与向量各取 Top{RECALL_TOP_K}，RRF(k={RRF_K}) 融合后截取 Top-{top_k}"
    if graph_hits:
        method = f"{method}+graph"
        rule = f"{rule}，图谱路命中并入 RRF 融合"
    result = {
        "query": query,
        "top_k": top_k,
        "filters": dict(filters or {}),
        "engine": engine,
        "embedding": info,
        "degraded": bool(info["degraded"]),
        "hint": coverage_hint(fused[:top_k], engine=engine),
        "sag2": sag2_meta if engine == RAG_ENGINE_HYBRID else None,
        "graph": {
            "enabled": graph_enabled,
            "degraded": graph_degraded,
            "total": len(graph_hits),
            "hits": [
                {**_hit_view(hit, rank), "graph": True}
                for rank, hit in enumerate(graph_hits, start=1)
            ],
        },
        "recall": {
            "method": method,
            "index": "HNSW",
            "metric": "COSINE",
            "nprobe": 16,
            "ef": max(64, RECALL_TOP_K),
            "limit": RECALL_TOP_K,
            "rrf_k": RRF_K,
            "total": len(fused),
            "vector_total": len(vector_hits),
            "bm25_total": len(bm25_hits),
            "sag2_total": len(sag2_hits),
            "graph_total": len(graph_hits),
            "hits": [_hit_view(hit, rank) for rank, hit in enumerate(fused, start=1)],
        },
        "rerank": {
            "method": "rrf",
            "rule": rule,
            "k": RRF_K,
            "max_per_source": MAX_PER_SOURCE,
            "top_k": top_k,
            "selected": selected,
            "dropped": dropped,
        },
    }
    return result, raw_selected


async def trace(
    query: str,
    top_k: int = 5,
    filters: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """返回召回 → 重排全链路明细，供技术透视页展示。"""
    result, _ = await _run(query, top_k, filters)
    return result


async def search(
    query: str,
    top_k: int = 5,
    filters: Mapping[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """混合检索 Top-K 切片：每条结果必带 doc_id 与标题。"""
    _, selected = await _run(query, top_k, filters)
    return selected
