"""RAG 混合检索单测：BM25 + 向量 RRF 融合、标量过滤、降级与 trace。"""

from __future__ import annotations

from typing import Any

import pytest

from finops.db.milvus.client import MilvusUnavailable
from finops.rag import retriever


class FakeEmbedder:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(list(texts))
        return [[0.5, 0.5] for _ in texts]


def _hit(
    chunk_id: str,
    source: str,
    score: float,
    text: str | None = None,
    **extra: Any,
) -> dict[str, Any]:
    base: dict[str, Any] = {
        "chunk_id": chunk_id,
        "score": score,
        "source": source,
        "doc_id": f"doc-{source}",
        "doc_title": f"文档 {source}",
        "title": f"T-{chunk_id}",
        "url": f"https://example.com/{chunk_id}",
        "chunk_index": 0,
        "category": "aliyun",
        "product": "ecs",
        "phase": "optimize",
        "tags": ["finops"],
        "updated_at": "2026-12-01T00:00:00+00:00",
        "text": text if text is not None else f"正文 {chunk_id}",
    }
    base.update(extra)
    return base


def _setup(
    monkeypatch: pytest.MonkeyPatch,
    vector_hits: list[dict[str, Any]],
    corpus: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    recorded: dict[str, Any] = {
        "search_calls": [],
        "query_calls": [],
        "embedder": FakeEmbedder(),
    }

    def fake_search(
        vector: list[float],
        top_k: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        recorded["search_calls"].append({"top_k": top_k, "filters": filters})
        return vector_hits[:top_k]

    def fake_query(filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        recorded["query_calls"].append(filters)
        return list(corpus or [])

    monkeypatch.setattr(retriever, "get_embedder", lambda: recorded["embedder"])
    monkeypatch.setattr(retriever.milvus_client, "search_chunks", fake_search)
    monkeypatch.setattr(retriever.milvus_client, "query_chunks", fake_query)
    return recorded


def test_rrf_fuse_orders_by_reciprocal_rank() -> None:
    vector_hits = [
        _hit("c1", "a.md", 0.9),
        _hit("c2", "a.md", 0.8),
        _hit("c3", "b.md", 0.7),
    ]
    bm25_hits = [
        {**_hit("c3", "b.md", 0.0), "bm25_score": 5.0},
        {**_hit("c2", "a.md", 0.0), "bm25_score": 4.0},
        {**_hit("c4", "c.md", 0.0), "bm25_score": 3.0},
    ]

    fused = retriever.rrf_fuse(vector_hits, bm25_hits, k=60)

    assert [hit["chunk_id"] for hit in fused] == ["c3", "c2", "c1", "c4"]
    by_id = {hit["chunk_id"]: hit for hit in fused}
    assert by_id["c3"]["rrf_score"] == pytest.approx(1 / 63 + 1 / 61)
    assert by_id["c2"]["rrf_score"] == pytest.approx(1 / 62 + 1 / 62)
    assert by_id["c1"]["rrf_score"] == pytest.approx(1 / 61)
    assert by_id["c4"]["rrf_score"] == pytest.approx(1 / 63)
    # 对外 score 保留向量相似度；纯 BM25 命中为 0
    assert by_id["c3"]["score"] == pytest.approx(0.7)
    assert by_id["c3"]["vector_score"] == pytest.approx(0.7)
    assert by_id["c3"]["bm25_score"] == pytest.approx(5.0)
    assert by_id["c4"]["score"] == 0.0
    assert by_id["c4"]["vector_score"] == 0.0
    assert by_id["c4"]["bm25_score"] == pytest.approx(3.0)


async def test_hybrid_search_fuses_vector_and_bm25(app_env, monkeypatch) -> None:
    vector_hits = [
        _hit("c1", "a.md", 0.9, text="billing only document"),
        _hit("c2", "a.md", 0.8, text="闲置资源 治理"),
    ]
    corpus = [
        _hit("c1", "a.md", 0.0, text="billing only document"),
        _hit("c2", "a.md", 0.0, text="闲置资源 治理 闲置资源 治理"),
        _hit(
            "c3",
            "b.md",
            0.0,
            text="闲置资源 治理 闲置资源 治理 闲置资源 治理",
        ),
    ]
    recorded = _setup(monkeypatch, vector_hits, corpus)

    detail = await retriever.trace("闲置资源治理", top_k=2)

    assert recorded["search_calls"] == [{"top_k": 20, "filters": None}]
    assert recorded["query_calls"] == [None]
    assert recorded["embedder"].calls == [["闲置资源治理"]]

    recall = detail["recall"]
    assert recall["method"] == "hybrid_bm25_vector"
    assert recall["index"] == "HNSW"
    assert recall["limit"] == 20
    assert recall["ef"] == 64
    assert recall["rrf_k"] == 60
    assert recall["vector_total"] == 2
    assert recall["bm25_total"] == 2
    assert recall["total"] == 3
    assert [hit["chunk_id"] for hit in recall["hits"]] == ["c2", "c1", "c3"]
    assert "text" not in recall["hits"][0]
    assert recall["hits"][0]["doc_id"] == "doc-a.md"
    assert recall["hits"][0]["title"] == "T-c2"

    rerank = detail["rerank"]
    assert rerank["method"] == "rrf"
    assert rerank["k"] == 60
    selected = rerank["selected"]
    assert [hit["chunk_id"] for hit in selected] == ["c2", "c1"]
    assert [hit["rerank_rank"] for hit in selected] == [1, 2]
    top = selected[0]
    assert top["rrf_score"] == pytest.approx(1 / 62 + 1 / 62)
    assert top["vector_score"] == pytest.approx(0.8)
    assert top["bm25_score"] > 0
    assert top["score"] == pytest.approx(0.8)
    assert top["text"] == "闲置资源 治理"
    assert top["doc_id"] == "doc-a.md"
    assert top["doc_title"] == "文档 a.md"
    assert top["category"] == "aliyun"
    assert top["product"] == "ecs"
    assert top["phase"] == "optimize"
    assert top["tags"] == ["finops"]
    assert selected[1]["bm25_score"] == 0.0
    assert selected[1]["vector_score"] == pytest.approx(0.9)

    dropped = rerank["dropped"]
    assert [hit["chunk_id"] for hit in dropped] == ["c3"]
    assert dropped[0]["drop_reason"] == "RRF 融合名次超出 Top-K"
    assert dropped[0]["vector_score"] == 0.0
    assert dropped[0]["bm25_score"] > 0
    assert "text" not in dropped[0]

    assert detail["degraded"] is True
    assert detail["hint"] is None
    assert detail["filters"] == {}


async def test_search_passes_scalar_filters(app_env, monkeypatch) -> None:
    vector_hits = [_hit("c1", "a.md", 0.8, text="标签规范")]
    corpus = [_hit("c1", "a.md", 0.0, text="标签规范")]
    recorded = _setup(monkeypatch, vector_hits, corpus)
    filters = {"category": "aliyun", "product": "ecs", "tags": ["finops"]}

    detail = await retriever.trace("标签规范", top_k=3, filters=filters)

    assert recorded["search_calls"] == [{"top_k": 20, "filters": filters}]
    assert recorded["query_calls"] == [filters]
    assert detail["filters"] == filters
    selected = detail["rerank"]["selected"]
    assert [hit["chunk_id"] for hit in selected] == ["c1"]
    assert selected[0]["doc_id"] == "doc-a.md"
    assert selected[0]["title"] == "T-c1"
    assert detail["hint"] is None
    assert detail["rerank"]["selected"][0]["text"] == "标签规范"


async def test_search_returns_raw_hits_with_traceability_fields(
    app_env, monkeypatch
) -> None:
    vector_hits = [
        _hit("c1", "a.md", 0.9, text="标签分账"),
        _hit("c2", "a.md", 0.8, text="标签规范"),
        _hit("c3", "b.md", 0.7, text="资源治理"),
        _hit("c4", "b.md", 0.6, text="成本优化"),
    ]
    _setup(monkeypatch, vector_hits, vector_hits)

    selected = await retriever.search("标签分账", top_k=3)

    assert [hit["chunk_id"] for hit in selected] == ["c1", "c2", "c3"]
    assert all(isinstance(hit["score"], float) for hit in selected)
    assert all(hit["doc_id"] and hit["title"] for hit in selected)
    required = {
        "chunk_id",
        "text",
        "source",
        "doc_id",
        "doc_title",
        "title",
        "chunk_index",
        "url",
        "category",
        "product",
        "phase",
        "tags",
        "updated_at",
        "score",
        "vector_score",
        "bm25_score",
        "rrf_score",
    }
    assert required <= set(selected[0])
    assert selected[0]["text"] == "标签分账"
    assert selected[0]["bm25_score"] > 0


async def test_trace_excerpt_is_bounded(app_env, monkeypatch) -> None:
    long_text = "费用 " * 200
    hits = [_hit("c1", "a.md", 0.95, long_text)]
    _setup(monkeypatch, hits, hits)

    detail = await retriever.trace("成本", top_k=5)

    hit = detail["rerank"]["selected"][0]
    assert hit["text_length"] == len(long_text)
    assert len(hit["excerpt"]) == retriever.EXCERPT_CHARS
    assert hit["excerpt"].endswith("…")
    assert hit["text"] == long_text


async def test_trace_marks_coverage_low_when_top1_below_threshold(
    app_env, monkeypatch
) -> None:
    hits = [_hit("c1", "a.md", 0.54, text="低相关")]
    _setup(monkeypatch, hits, hits)

    detail = await retriever.trace("无关问题", top_k=3)

    assert detail["hint"] == "coverage_low"
    assert detail["embedding"] == {
        "provider": "hash",
        "model": "hash-embedder",
        "dim": 1024,
        "degraded": True,
    }


async def test_trace_without_hits_marks_coverage_low(app_env, monkeypatch) -> None:
    _setup(monkeypatch, [], [])

    detail = await retriever.trace("不存在的内容", top_k=3)

    assert detail["rerank"]["selected"] == []
    assert detail["hint"] == "coverage_low"


def test_coverage_hint_boundary() -> None:
    assert retriever.coverage_hint([]) == "coverage_low"
    assert retriever.coverage_hint([{"score": 0.54}]) == "coverage_low"
    assert retriever.coverage_hint([{"score": 0.55}]) is None
    assert retriever.coverage_hint([{"score": 0.9}]) is None


def test_tokenize_handles_ascii_and_cjk() -> None:
    tokens = retriever.tokenize("ECS 闲置资源 Cost")
    assert "ecs" in tokens
    assert "cost" in tokens
    assert "闲置" in tokens
    assert "置资" in tokens
    assert "资源" in tokens


async def test_milvus_unavailable_propagates_without_fabricating(
    app_env, monkeypatch
) -> None:
    queried: list[bool] = []

    def failing_search(
        vector: list[float],
        top_k: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        raise MilvusUnavailable("connection refused")

    def failing_query(filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        queried.append(True)
        raise MilvusUnavailable("connection refused")

    monkeypatch.setattr(retriever, "get_embedder", lambda: FakeEmbedder())
    monkeypatch.setattr(retriever.milvus_client, "search_chunks", failing_search)
    monkeypatch.setattr(retriever.milvus_client, "query_chunks", failing_query)

    with pytest.raises(MilvusUnavailable):
        await retriever.search("标签规范", top_k=3)
    with pytest.raises(MilvusUnavailable):
        await retriever.trace("标签规范", top_k=3)
    assert queried == []
