"""RAG 检索：向量召回 + 图谱召回（三路 RRF）+ 来源多样性轻量重排。"""

from __future__ import annotations

from collections import Counter
from typing import Any

from finops.core.config import get_settings
from finops.db.milvus import client as milvus_client
from finops.rag.embedder import DashScopeEmbedder, get_embedder
from finops.rag.graph_retriever import GraphRetriever, fuse_rrf

MAX_PER_SOURCE = 2
RECALL_MULTIPLIER = 2
EXCERPT_CHARS = 160


def _excerpt(text: str) -> str:
    flat = " ".join(text.split())
    if len(flat) <= EXCERPT_CHARS:
        return flat
    return flat[: EXCERPT_CHARS - 1] + "…"


def _hit_view(hit: dict[str, Any], recall_rank: int, **extra: Any) -> dict[str, Any]:
    text = str(hit.get("text") or "")
    return {
        "recall_rank": recall_rank,
        **extra,
        "chunk_id": hit.get("chunk_id"),
        "score": float(hit.get("score") or 0.0),
        "source": hit.get("source") or "",
        "title": hit.get("title") or "",
        "url": hit.get("url") or "",
        "chunk_index": hit.get("chunk_index"),
        "text_length": len(text),
        "excerpt": _excerpt(text),
    }


async def _run(query: str, top_k: int) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    settings = get_settings()
    embedder = get_embedder()
    vector = (await embedder.embed([query]))[0]
    recall_limit = max(top_k * RECALL_MULTIPLIER, top_k)
    hits = milvus_client.search_chunks(vector, top_k=recall_limit)

    # ---- 第二路：图谱召回（实体关系多跳），失败自动降级为空 ----
    graph_hits: list[dict[str, Any]] = []
    graph_degraded = False
    try:
        graph_hits = await GraphRetriever().search(query, top_k=top_k)
    except Exception:  # noqa: BLE001 - 图谱路失败不能拖垮主链路
        graph_degraded = True

    # ---- 两路 RRF 融合：向量按原顺序、图谱按返回顺序 ----
    vector_ranked = [
        {
            "chunk_id": hit.get("chunk_id"),
            "score": float(hit.get("score") or 0.0),
            "source": hit.get("source") or "",
            "title": hit.get("title") or "",
            "url": hit.get("url") or "",
            "chunk_index": hit.get("chunk_index"),
            "text": str(hit.get("text") or ""),
        }
        for hit in hits
    ]
    fused = (
        fuse_rrf(vector_ranked, graph_hits, top_k=recall_limit * 2)
        if (vector_ranked and graph_hits)
        else []
    )
    # 没图谱命中就沿用向量顺序，避免无谓的重排扰动
    ordered = fused if fused else vector_ranked

    selected: list[dict[str, Any]] = []
    raw_selected: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    seen: Counter[str] = Counter()
    for recall_rank, hit in enumerate(ordered, start=1):
        source = hit.get("source") or ""
        if len(selected) >= top_k:
            dropped.append(_hit_view(hit, recall_rank, drop_reason="Top-K 已满"))
            continue
        if seen[source] >= MAX_PER_SOURCE:
            dropped.append(
                _hit_view(
                    hit,
                    recall_rank,
                    drop_reason=f"来源「{source or '(空)'}」已保留 {MAX_PER_SOURCE} 条",
                )
            )
            continue
        raw_selected.append(hit)
        view = _hit_view(hit, recall_rank, rerank_rank=len(selected) + 1)
        # 选中切片附带原文，供检索增强生成组装上下文；API 层 schema 仅输出 excerpt
        view["text"] = str(hit.get("text") or "")
        if hit.get("graph"):
            view["graph"] = True
            view["rrf_score"] = hit.get("rrf_score")
            view["rrf_rank"] = hit.get("rrf_rank")
        selected.append(view)
        seen[source] += 1

    is_dashscope = isinstance(embedder, DashScopeEmbedder)
    result = {
        "query": query,
        "top_k": top_k,
        "embedding": {
            "provider": "dashscope" if is_dashscope else "hash",
            "model": settings.embedding_model if is_dashscope else "hash-embedder",
            "dim": settings.embedding_dim,
            "degraded": not bool(settings.dashscope_api_key),
        },
        "recall": {
            "method": "vector_search+graph_rrf" if graph_hits else "vector_search",
            "index": "IVF_FLAT",
            "metric": "COSINE",
            "nprobe": 16,
            "limit": recall_limit,
            "total": len(hits),
            "hits": [_hit_view(hit, rank) for rank, hit in enumerate(hits, start=1)],
        },
        "graph": {
            "enabled": True,
            "degraded": graph_degraded,
            "hits": [
                {**_hit_view(hit, rank), "graph": True}
                for rank, hit in enumerate(graph_hits, start=1)
            ],
        },
        "rerank": {
            "method": "rule_diversity+rrf" if graph_hits else "rule_diversity",
            "rule": (
                f"按召回分数降序，同一来源最多保留 {MAX_PER_SOURCE} 条，截取 Top-{top_k}"
            ),
            "max_per_source": MAX_PER_SOURCE,
            "top_k": top_k,
            "selected": selected,
            "dropped": dropped,
        },
    }
    return result, raw_selected


async def trace(query: str, top_k: int = 5) -> dict[str, Any]:
    """返回召回 → 重排全链路明细，供技术透视页展示。"""
    result, _ = await _run(query, top_k)
    return result


async def search(query: str, top_k: int = 5) -> list[dict[str, Any]]:
    """检索 Top-K 切片；每个来源最多保留 2 条，保证多样性。"""
    _, selected = await _run(query, top_k)
    return selected
