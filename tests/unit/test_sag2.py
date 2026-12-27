"""SAG2 集成单测：三路 RRF、hybrid 降级、sag2 独立引擎与 CLI 适配（不调用真实 CLI）。"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest

from finops.core import config
from finops.rag import retriever, sag2
from finops.rag.sag2 import Sag2Unavailable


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
        "url": "",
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


def _setup_milvus(
    monkeypatch: pytest.MonkeyPatch,
    vector_hits: list[dict[str, Any]],
    corpus: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    recorded: dict[str, Any] = {"embedder": FakeEmbedder()}

    def fake_search(
        vector: list[float],
        top_k: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        return vector_hits[:top_k]

    def fake_query(filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        return list(corpus or [])

    monkeypatch.setattr(retriever, "get_embedder", lambda: recorded["embedder"])
    monkeypatch.setattr(retriever.milvus_client, "search_chunks", fake_search)
    monkeypatch.setattr(retriever.milvus_client, "query_chunks", fake_query)
    return recorded


def test_rrf_fuse_three_ways_sums_scores_and_keeps_sag2_score() -> None:
    vector_hits = [_hit("c1", "a.md", 0.9), _hit("c2", "a.md", 0.8)]
    bm25_hits = [{**_hit("c2", "a.md", 0.0), "bm25_score": 4.0}]
    sag2_hits = [
        {**_hit("c2", "a.md", 0.0), "sag2_score": 1.0},
        {**_hit("c3", "b.md", 0.0), "sag2_score": 0.5},
    ]

    fused = retriever.rrf_fuse(vector_hits, bm25_hits, k=60, sag2_hits=sag2_hits)

    assert [hit["chunk_id"] for hit in fused] == ["c2", "c1", "c3"]
    by_id = {hit["chunk_id"]: hit for hit in fused}
    assert by_id["c2"]["rrf_score"] == pytest.approx(1 / 62 + 1 / 61 + 1 / 61)
    assert by_id["c1"]["rrf_score"] == pytest.approx(1 / 61)
    assert by_id["c3"]["rrf_score"] == pytest.approx(1 / 62)
    assert by_id["c2"]["sag2_score"] == pytest.approx(1.0)
    assert by_id["c1"]["sag2_score"] == 0.0
    assert by_id["c3"]["sag2_score"] == pytest.approx(0.5)
    assert by_id["c3"]["score"] == 0.0
    assert by_id["c3"]["vector_score"] == 0.0
    assert by_id["c3"]["bm25_score"] == 0.0


def test_coverage_hint_is_engine_aware() -> None:
    assert retriever.coverage_hint([], engine="sag2") == "coverage_low"
    assert retriever.coverage_hint([{"score": 0.1, "sag2_score": 1.0}], engine="sag2") is None
    assert (
        retriever.coverage_hint([{"score": 0.1, "sag2_score": 0.5}], engine="hybrid") is None
    )
    assert (
        retriever.coverage_hint([{"score": 0.1, "sag2_score": 0.0}], engine="hybrid")
        == "coverage_low"
    )


async def test_hybrid_engine_adds_sag2_as_third_route(app_env, monkeypatch) -> None:
    monkeypatch.setenv("RAG_ENGINE", "hybrid")
    config.get_settings.cache_clear()
    vector_hits = [_hit("c1", "a.md", 0.9, text="标签分账 规范")]
    corpus = [
        _hit("c1", "a.md", 0.0, text="标签分账 规范", title="T-c1"),
        _hit("c3", "b.md", 0.0, text="闲置资源治理", title="闲置资源"),
    ]
    _setup_milvus(monkeypatch, vector_hits, corpus)
    calls: list[dict[str, Any]] = []

    async def fake_sag2_search(
        query: str,
        top_k: int = 20,
        *,
        knowledge_root: Path | None = None,
    ) -> list[dict[str, Any]]:
        calls.append({"query": query, "top_k": top_k, "root": knowledge_root})
        return [
            {
                "rank": 1,
                "path": "b.md",
                "absolute_path": "",
                "start_line": 1,
                "end_line": 3,
                "heading": "闲置资源",
                "content": "闲置资源治理",
                "truncated": False,
            }
        ]

    monkeypatch.setattr(retriever.sag2, "search", fake_sag2_search)

    detail = await retriever.trace("标签分账", top_k=3)

    assert calls and calls[0]["top_k"] == 20
    assert detail["engine"] == "hybrid"
    assert detail["recall"]["method"] == "hybrid_bm25_vector_sag2"
    assert detail["recall"]["sag2_total"] == 1
    assert "SAG2" in detail["rerank"]["rule"]
    assert detail["sag2"] == {
        "enabled": True,
        "mode": "fast",
        "ok": True,
        "total": 1,
        "error": None,
    }
    selected = detail["rerank"]["selected"]
    by_id = {hit["chunk_id"]: hit for hit in selected}
    assert "c3" in by_id
    assert by_id["c3"]["sag2_score"] == pytest.approx(1.0)
    assert by_id["c1"]["sag2_score"] == 0.0


async def test_hybrid_engine_degrades_when_sag2_unavailable(app_env, monkeypatch) -> None:
    monkeypatch.setenv("RAG_ENGINE", "hybrid")
    config.get_settings.cache_clear()
    vector_hits = [_hit("c1", "a.md", 0.9, text="标签分账")]
    _setup_milvus(monkeypatch, vector_hits, vector_hits)

    async def failing_sag2(
        query: str,
        top_k: int = 20,
        *,
        knowledge_root: Path | None = None,
    ) -> list[dict[str, Any]]:
        raise Sag2Unavailable("未找到 SAG2 CLI（sag）")

    monkeypatch.setattr(retriever.sag2, "search", failing_sag2)

    detail = await retriever.trace("标签分账", top_k=3)

    assert detail["engine"] == "hybrid"
    assert detail["recall"]["method"] == "hybrid_bm25_vector_sag2"
    assert detail["recall"]["sag2_total"] == 0
    assert detail["sag2"] is not None
    assert detail["sag2"]["enabled"] is True
    assert detail["sag2"]["ok"] is False
    assert "SAG2" in (detail["sag2"]["error"] or "")
    assert [hit["chunk_id"] for hit in detail["rerank"]["selected"]] == ["c1"]


async def test_sag2_only_engine_fills_metadata_without_milvus(
    app_env, tmp_path, monkeypatch
) -> None:
    root = tmp_path / "knowledge"
    root.mkdir()
    doc = root / "finops-basics.md"
    doc.write_text(
        "---\n"
        "title: 闲置治理\n"
        "category: aliyun\n"
        "product: ecs\n"
        "phase: optimize\n"
        "tags: finops,idle\n"
        "---\n"
        "# 闲置治理\n\n"
        "## 关闭空转实例\n关闭长期空转的 ECS 实例。\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("RAG_ENGINE", "sag2")
    config.get_settings.cache_clear()

    def forbidden(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("sag2 引擎不应访问 Milvus")

    monkeypatch.setattr(retriever.milvus_client, "search_chunks", forbidden)
    monkeypatch.setattr(retriever.milvus_client, "query_chunks", forbidden)

    async def fake_sag2_search(
        query: str,
        top_k: int = 20,
        *,
        knowledge_root: Path | None = None,
    ) -> list[dict[str, Any]]:
        return [
            {
                "rank": 1,
                "path": "finops-basics.md",
                "absolute_path": str(doc),
                "start_line": 4,
                "end_line": 6,
                "heading": "关闭空转实例",
                "content": "关闭长期空转的 ECS 实例。",
                "truncated": False,
            }
        ]

    monkeypatch.setattr(retriever.sag2, "search", fake_sag2_search)

    detail = await retriever.trace("闲置 ECS", top_k=3)

    assert detail["engine"] == "sag2"
    assert detail["degraded"] is False
    recall = detail["recall"]
    assert recall["method"] == "sag2_fast"
    assert recall["index"] == "FTS5"
    assert recall["metric"] == "BM25"
    assert recall["vector_total"] == 0
    assert recall["bm25_total"] == 0
    assert recall["sag2_total"] == 1
    assert detail["sag2"]["ok"] is True
    assert detail["hint"] is None

    selected = detail["rerank"]["selected"]
    assert len(selected) == 1
    top = selected[0]
    assert top["source"] == "finops-basics.md"
    assert top["doc_id"] == retriever.loader.doc_id_for("finops-basics.md")
    assert top["title"] == "关闭空转实例"
    assert top["category"] == "aliyun"
    assert top["product"] == "ecs"
    assert top["phase"] == "optimize"
    assert top["tags"] == ["finops", "idle"]
    assert top["sag2_score"] == pytest.approx(1.0)
    assert top["score"] == pytest.approx(1.0)
    assert top["text"] == "关闭长期空转的 ECS 实例。"

    # 过滤条件不满足时无命中并返回 coverage_low
    filtered = await retriever.trace("闲置 ECS", top_k=3, filters={"category": "other"})
    assert filtered["rerank"]["selected"] == []
    assert filtered["hint"] == "coverage_low"


async def test_sag2_only_failure_propagates(app_env, monkeypatch) -> None:
    monkeypatch.setenv("RAG_ENGINE", "sag2")
    config.get_settings.cache_clear()

    async def failing_sag2(
        query: str,
        top_k: int = 20,
        *,
        knowledge_root: Path | None = None,
    ) -> list[dict[str, Any]]:
        raise Sag2Unavailable("SAG2 执行失败：JEV 未配置")

    monkeypatch.setattr(retriever.sag2, "search", failing_sag2)

    with pytest.raises(Sag2Unavailable):
        await retriever.search("标签规范", top_k=3)


def test_parse_json_output_accepts_trailing_log_and_rejects_invalid() -> None:
    assert sag2._parse_json_output('{"index_status": "ready"}') == {
        "index_status": "ready"
    }
    noisy = 'INFO loading\n{"results": [{"path": "a.md"}]}\n'
    assert sag2._parse_json_output(noisy) == {"results": [{"path": "a.md"}]}
    with pytest.raises(Sag2Unavailable):
        sag2._parse_json_output("not json at all")
    with pytest.raises(Sag2Unavailable):
        sag2._parse_json_output("")


async def test_ensure_ready_adds_index_and_enables_cli_once(app_env, tmp_path, monkeypatch) -> None:
    root = tmp_path / "kb"
    root.mkdir()
    calls: list[list[str]] = []

    async def fake_run_cli(args: Any, *, timeout: float | None = None) -> str:
        call = list(args)
        calls.append(call)
        if call[0] == "check":
            return '{"index_status": "missing"}'
        if call[0] == "add":
            if len([item for item in calls if item[0] == "add"]) == 1:
                raise Sag2Unavailable("CLI 接入未开启")
            return '{"index_status": "ready", "cli_authorized": true}'
        if call[:2] == ["config", "--enable"]:
            return '{"ok": true}'
        return "{}"

    monkeypatch.setattr(sag2, "_run_cli", fake_run_cli)

    ready = await sag2.ensure_ready(root)

    assert ready == root.resolve()
    assert [call[0] for call in calls] == ["check", "add", "config", "add"]
    # 就绪后命中进程内缓存，不再调用 CLI
    await sag2.ensure_ready(root)
    assert len(calls) == 4


async def test_ensure_ready_rejects_missing_directory(app_env, tmp_path) -> None:
    with pytest.raises(Sag2Unavailable, match="知识目录不存在"):
        await sag2.ensure_ready(tmp_path / "missing")


async def test_search_builds_cli_args_and_normalizes_results(
    app_env, tmp_path, monkeypatch
) -> None:
    root = tmp_path / "kb"
    root.mkdir()
    captured: list[tuple[list[str], float | None]] = []

    async def fake_ensure_ready(knowledge_root: Path | None = None) -> Path:
        return root.resolve()

    async def fake_run_json(args: Any, *, timeout: float | None = None) -> dict[str, Any]:
        captured.append((list(args), timeout))
        return {
            "results": [
                {
                    "path": "a.md",
                    "absolute_path": "C:/kb/a.md",
                    "start_line": 1,
                    "end_line": 3,
                    "heading": "标题",
                    "content": "内容",
                    "truncated": True,
                },
                "ignored-non-object",
            ]
        }

    monkeypatch.setattr(sag2, "ensure_ready", fake_ensure_ready)
    monkeypatch.setattr(sag2, "_run_json", fake_run_json)

    hits = await sag2.search("标签规范", top_k=2, knowledge_root=root)

    assert hits == [
        {
            "rank": 1,
            "path": "a.md",
            "absolute_path": "C:/kb/a.md",
            "start_line": 1,
            "end_line": 3,
            "heading": "标题",
            "content": "内容",
            "truncated": True,
        }
    ]
    args, timeout = captured[0]
    assert args[:2] == ["标签规范", str(root.resolve())]
    assert args[args.index("--mode") + 1] == "fast"
    assert args[args.index("-m") + 1] == "2"
    assert args[args.index("--timeout") + 1] == "30"
    assert args[-1] == "--json"
    assert timeout == 40.0
    info = sag2.engine_info()
    assert info == {"engine": "milvus", "mode": "fast", "command": "sag", "timeout": 30.0}


def test_command_argv_wraps_cmd_shim_on_windows(monkeypatch) -> None:
    monkeypatch.setattr(sag2.shutil, "which", lambda command: r"C:\tools\sag.cmd")
    argv = sag2._command_argv("sag")
    if os.name == "nt":
        assert argv[1:] == ["/d", "/c", r"C:\tools\sag.cmd"]
    else:
        assert argv == [r"C:\tools\sag.cmd"]


async def test_gateway_maps_sag2_unavailable_to_knowledge_unavailable(app_env, monkeypatch) -> None:
    from finops.application.knowledge_service import KnowledgeUnavailable
    from finops.infrastructure.gateway.rag.knowledge_gateway import RagKnowledgeGateway

    async def failing_search(
        query: str,
        top_k: int = 5,
        filters: Any = None,
    ) -> list[dict[str, Any]]:
        raise Sag2Unavailable("SAG2 CLI 执行超时")

    monkeypatch.setattr(retriever, "search", failing_search)
    gateway = RagKnowledgeGateway()

    with pytest.raises(KnowledgeUnavailable, match="SAG2 CLI 执行超时"):
        await gateway.search("标签规范", 3)
