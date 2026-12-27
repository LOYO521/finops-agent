"""知识库 RAG 增强 API 集成测试（Milvus/LLM 全部打桩，不打真实网络）。"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest

from finops.db.milvus.client import MilvusUnavailable
from finops.rag.loader import doc_id_for


def _knowledge_dir() -> Path:
    from finops.core.config import get_settings

    return get_settings().knowledge_dir


def _poll_task(client, task_id: str, timeout: float = 10.0) -> dict[str, Any]:
    deadline = time.time() + timeout
    task: dict[str, Any] = {}
    while time.time() < deadline:
        response = client.get(f"/api/v1/knowledge/tasks/{task_id}")
        assert response.status_code == 200
        task = response.json()
        if task["status"] in {"done", "failed"}:
            return task
        time.sleep(0.05)
    raise AssertionError(f"重建任务未在超时内完成: {task}")


def test_upload_with_metadata_list_and_delete_by_doc_id(client, monkeypatch) -> None:
    indexed: list[dict[str, Any]] = []
    removed: list[str] = []

    async def fake_index(
        path: Path,
        knowledge_dir: Path | None = None,
        metadata_overrides: dict[str, Any] | None = None,
    ) -> dict[str, int]:
        indexed.append(
            {
                "path": Path(path),
                "knowledge_dir": Path(knowledge_dir) if knowledge_dir else None,
                "overrides": metadata_overrides,
            }
        )
        return {"files": 1, "chunks": 3, "rebuilt": 0}

    def fake_remove(source: str) -> int:
        removed.append(source)
        return 3

    monkeypatch.setattr("finops.rag.ingest.index_file", fake_index)
    monkeypatch.setattr("finops.rag.ingest.remove_document", fake_remove)

    content = (
        "# ECS 降配指南\n\n"
        "## 规格降配\n\n"
        "低利用率实例建议降配规格，释放闲置资源并降低账单成本。\n"
    ).encode()
    response = client.post(
        "/api/v1/knowledge/upload",
        files={"file": ("ecs-guide.md", content, "text/markdown")},
        data={
            "category": "aliyun",
            "product": "ecs",
            "phase": "optimize",
            "tags": "finops，ecs",
        },
    )
    assert response.status_code == 201
    body = response.json()
    expected_doc_id = doc_id_for("uploads/ecs-guide.md")
    assert body["doc_id"] == expected_doc_id
    assert body["source"] == "uploads/ecs-guide.md"
    assert body["chunks"] == 3
    assert body["chunk_count"] == 3
    assert body["status"] == "indexed"
    assert body["category"] == "aliyun"
    assert body["product"] == "ecs"
    assert body["phase"] == "optimize"
    assert body["tags"] == ["finops", "ecs"]
    assert body["updated_at"]
    saved = _knowledge_dir() / "uploads" / "ecs-guide.md"
    assert saved.is_file()
    assert indexed and indexed[0]["path"] == saved.resolve()
    assert indexed[0]["overrides"] == {
        "category": "aliyun",
        "product": "ecs",
        "phase": "optimize",
        "tags": ["finops", "ecs"],
    }

    listed = client.get("/api/v1/knowledge/list", params={"category": "aliyun"})
    assert listed.status_code == 200
    catalog = listed.json()
    assert catalog["total"] == 1
    item = catalog["items"][0]
    assert item["doc_id"] == expected_doc_id
    assert item["source"] == "uploads/ecs-guide.md"
    assert item["category"] == "aliyun"
    assert item["product"] == "ecs"
    assert item["phase"] == "optimize"
    assert item["tags"] == ["finops", "ecs"]
    assert item["status"] == "indexed"
    assert item["chunk_count"] == 3
    assert item["indexed_at"]
    assert item["failure_reason"] is None

    other = client.get("/api/v1/knowledge/list", params={"category": "upload"}).json()
    assert other["total"] == 0

    deleted = client.delete(f"/api/v1/knowledge/{expected_doc_id}")
    assert deleted.status_code == 200
    assert deleted.json() == {
        "doc_id": expected_doc_id,
        "source": "uploads/ecs-guide.md",
        "removed": True,
    }
    assert removed == ["uploads/ecs-guide.md"]
    assert not saved.exists()
    assert client.get("/api/v1/knowledge/list").json()["total"] == 0

    missing = client.delete(f"/api/v1/knowledge/{expected_doc_id}")
    assert missing.status_code == 404
    missing_body = missing.json()
    assert missing_body["code"] == "NOT_FOUND"
    assert missing_body["message"]
    assert "request_id" in missing_body


def test_upload_defaults_category_upload(client, monkeypatch) -> None:
    async def fake_index(
        path: Path,
        knowledge_dir: Path | None = None,
        metadata_overrides: dict[str, Any] | None = None,
    ) -> dict[str, int]:
        return {"files": 1, "chunks": 1, "rebuilt": 0}

    monkeypatch.setattr("finops.rag.ingest.index_file", fake_index)
    response = client.post(
        "/api/v1/knowledge/upload",
        files={"file": ("note.md", b"# Note\n\ncontent", "text/markdown")},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["category"] == "upload"
    assert body["chunk_count"] == 1
    assert body["doc_id"] == doc_id_for("uploads/note.md")


def test_upload_failures_record_failed_status_and_rollback(client, monkeypatch) -> None:
    parsed_fail = client.post(
        "/api/v1/knowledge/upload",
        files={"file": ("bad.md", b"---\ntitle: empty\n---\n", "text/markdown")},
    )
    assert parsed_fail.status_code == 422
    assert parsed_fail.json()["code"] == "VALIDATION_ERROR"
    uploads = _knowledge_dir() / "uploads"
    assert not (uploads / "bad.md").exists()

    async def unavailable(
        path: Path,
        knowledge_dir: Path | None = None,
        metadata_overrides: dict[str, Any] | None = None,
    ) -> dict[str, int]:
        raise MilvusUnavailable("connection refused")

    monkeypatch.setattr("finops.rag.ingest.index_file", unavailable)
    milvus_fail = client.post(
        "/api/v1/knowledge/upload",
        files={"file": ("fail.md", b"# Fail\n\n## X\n\ncontent", "text/markdown")},
    )
    assert milvus_fail.status_code == 503
    assert milvus_fail.json()["code"] == "MILVUS_UNAVAILABLE"
    assert not (uploads / "fail.md").exists()

    catalog = client.get("/api/v1/knowledge/list").json()
    by_source = {item["source"]: item for item in catalog["items"]}
    bad = by_source["uploads/bad.md"]
    assert bad["doc_id"] == doc_id_for("uploads/bad.md")
    assert bad["status"] == "failed"
    assert bad["chunk_count"] == 0
    assert "文档解析失败" in bad["failure_reason"]
    failed = by_source["uploads/fail.md"]
    assert failed["status"] == "failed"
    assert failed["chunk_count"] == 0
    assert "知识库不可用" in failed["failure_reason"]
    assert "connection refused" in failed["failure_reason"]


def test_upload_failure_restores_previous_file(client, monkeypatch) -> None:
    async def ok_index(
        path: Path,
        knowledge_dir: Path | None = None,
        metadata_overrides: dict[str, Any] | None = None,
    ) -> dict[str, int]:
        return {"files": 1, "chunks": 1, "rebuilt": 0}

    async def fail_index(
        path: Path,
        knowledge_dir: Path | None = None,
        metadata_overrides: dict[str, Any] | None = None,
    ) -> dict[str, int]:
        raise MilvusUnavailable("connection refused")

    monkeypatch.setattr("finops.rag.ingest.index_file", ok_index)
    old_content = b"# Old\n\n## Section\n\nold content"
    first = client.post(
        "/api/v1/knowledge/upload",
        files={"file": ("guide.md", old_content, "text/markdown")},
    )
    assert first.status_code == 201

    monkeypatch.setattr("finops.rag.ingest.index_file", fail_index)
    second = client.post(
        "/api/v1/knowledge/upload",
        files={"file": ("guide.md", b"# New\n\n## Section\n\nnew content", "text/markdown")},
    )
    assert second.status_code == 503
    saved = _knowledge_dir() / "uploads" / "guide.md"
    assert saved.read_bytes() == old_content
    catalog = client.get("/api/v1/knowledge/list").json()
    item = next(
        entry for entry in catalog["items"] if entry["source"] == "uploads/guide.md"
    )
    assert item["status"] == "failed"


def test_delete_by_doc_id_milvus_failure_keeps_file(client, monkeypatch) -> None:
    def failing(source: str) -> int:
        raise MilvusUnavailable("connection refused")

    monkeypatch.setattr("finops.rag.ingest.remove_document", failing)
    uploads = _knowledge_dir() / "uploads"
    uploads.mkdir(parents=True)
    target = uploads / "keep.md"
    target.write_text("# Keep\n\n## X\n\ncontent", encoding="utf-8")
    doc_id = doc_id_for("uploads/keep.md")

    response = client.delete(f"/api/v1/knowledge/{doc_id}")
    assert response.status_code == 503
    assert response.json()["code"] == "MILVUS_UNAVAILABLE"
    assert target.exists()


def test_rebuild_runs_async_and_reports_progress(client, monkeypatch) -> None:
    build_calls: list[bool] = []

    async def fake_build(
        knowledge_dir: Path | None = None,
        reset: bool = True,
        *,
        on_progress: Any = None,
    ) -> dict[str, int]:
        build_calls.append(reset)
        assert on_progress is not None
        on_progress({"event": "start", "total_files": 2})
        on_progress(
            {
                "event": "file",
                "source": "aliyun/a.md",
                "ok": True,
                "chunks": 3,
                "error": None,
                "total_files": 2,
                "processed_files": 1,
                "indexed_files": 1,
                "failed_files": 0,
                "total_chunks": 3,
                "meta": {
                    "doc_id": "doc-a",
                    "source": "aliyun/a.md",
                    "name": "a.md",
                    "title": "A 指南",
                    "url": "https://example.com/a",
                    "kind": "md",
                    "size_bytes": 42,
                    "category": "aliyun",
                    "product": "ecs",
                    "phase": "optimize",
                    "tags": ["finops"],
                    "updated_at": "2026-12-01T00:00:00+00:00",
                },
            }
        )
        on_progress(
            {
                "event": "file",
                "source": "broken.pdf",
                "ok": False,
                "chunks": 0,
                "error": "PDF 解析失败",
                "total_files": 2,
                "processed_files": 2,
                "indexed_files": 1,
                "failed_files": 1,
                "total_chunks": 3,
                "meta": None,
            }
        )
        return {"files": 1, "chunks": 3}

    monkeypatch.setattr("finops.rag.ingest.build_index", fake_build)

    accepted = client.post("/api/v1/knowledge/rebuild", json={})
    assert accepted.status_code == 202
    body = accepted.json()
    assert body["status"] == "pending"
    assert body["task_id"]

    task = _poll_task(client, body["task_id"])
    assert task["status"] == "done"
    assert task["total_files"] == 2
    assert task["processed_files"] == 2
    assert task["indexed_files"] == 1
    assert task["failed_files"] == 1
    assert task["total_chunks"] == 3
    assert task["detail"] == "files=1, chunks=3"
    assert build_calls == [True]

    catalog = client.get("/api/v1/knowledge/list").json()
    by_source = {item["source"]: item for item in catalog["items"]}
    indexed = by_source["aliyun/a.md"]
    assert indexed["doc_id"] == "doc-a"
    assert indexed["status"] == "indexed"
    assert indexed["chunk_count"] == 3
    assert indexed["indexed_at"]
    assert indexed["category"] == "aliyun"
    assert indexed["tags"] == ["finops"]
    failed = by_source["broken.pdf"]
    assert failed["status"] == "failed"
    assert failed["failure_reason"] == "PDF 解析失败"

    missing = client.get("/api/v1/knowledge/tasks/does-not-exist")
    assert missing.status_code == 404
    assert missing.json()["code"] == "NOT_FOUND"


def test_rebuild_failure_marks_task_failed(client, monkeypatch) -> None:
    async def failing_build(
        knowledge_dir: Path | None = None,
        reset: bool = True,
        *,
        on_progress: Any = None,
    ) -> dict[str, int]:
        raise RuntimeError("milvus down")

    monkeypatch.setattr("finops.rag.ingest.build_index", failing_build)
    accepted = client.post("/api/v1/knowledge/rebuild")
    assert accepted.status_code == 202

    task = _poll_task(client, accepted.json()["task_id"])
    assert task["status"] == "failed"
    assert task["detail"] == "RuntimeError: milvus down"


def test_search_hybrid_reports_degraded_coverage_low_and_filters(
    client, monkeypatch
) -> None:
    captured: dict[str, Any] = {}
    hit = {
        "chunk_id": "chunk-1",
        "doc_id": "doc-a",
        "doc_title": "成本治理手册",
        "title": "标签规范",
        "text": "部门标签用于分账，finops 标签需覆盖全部资源。",
        "source": "aliyun/a.md",
        "score": 0.42,
        "url": "https://example.com/a",
        "chunk_index": 0,
        "category": "aliyun",
        "product": "finops",
        "phase": "operate",
        "tags": ["finops"],
        "updated_at": "2026-12-01T00:00:00+00:00",
    }

    def fake_search_chunks(
        vector: list[float],
        top_k: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        captured["vector_top_k"] = top_k
        captured["vector_filters"] = filters
        assert len(vector) == 1024
        return [hit]

    def fake_query_chunks(filters: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        captured["query_filters"] = filters
        return [hit]

    monkeypatch.setattr(
        "finops.rag.retriever.milvus_client.search_chunks", fake_search_chunks
    )
    monkeypatch.setattr(
        "finops.rag.retriever.milvus_client.query_chunks", fake_query_chunks
    )

    response = client.post(
        "/api/v1/knowledge/search",
        json={
            "query": "标签规范",
            "top_k": 3,
            "filters": {"category": "aliyun", "product": "", "tags": ["finops"]},
        },
    )
    assert response.status_code == 200
    body = response.json()
    expected_filters = {"category": "aliyun", "tags": ["finops"]}
    assert captured["vector_top_k"] == 20
    assert captured["vector_filters"] == expected_filters
    assert captured["query_filters"] == expected_filters
    assert body["filters"] == expected_filters
    assert body["degraded"] is True
    assert body["embedding"] == {
        "provider": "hash",
        "model": "hash-embedder",
        "dim": 1024,
        "degraded": True,
    }
    assert body["hint"] == "coverage_low"
    assert len(body["hits"]) == 1
    out = body["hits"][0]
    assert out["chunk_id"] == "chunk-1"
    assert out["doc_id"] == "doc-a"
    assert out["doc_title"] == "成本治理手册"
    assert out["title"] == "标签规范"
    assert out["score"] == pytest.approx(0.42)
    assert out["vector_score"] == pytest.approx(0.42)
    assert out["bm25_score"] > 0
    assert out["rrf_score"] > 0
    assert out["category"] == "aliyun"
    assert out["product"] == "finops"
    assert out["phase"] == "operate"
    assert out["tags"] == ["finops"]


def test_search_high_score_has_no_coverage_low_hint(client, monkeypatch) -> None:
    hit = {
        "chunk_id": "chunk-1",
        "doc_id": "doc-a",
        "doc_title": "成本治理手册",
        "title": "标签规范",
        "text": "部门标签用于分账。",
        "source": "aliyun/a.md",
        "score": 0.9,
        "url": "",
        "category": "aliyun",
        "product": "finops",
        "phase": "operate",
        "tags": [],
        "updated_at": "",
    }

    def fake_search_chunks(
        vector: list[float],
        top_k: int = 20,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        return [hit]

    monkeypatch.setattr(
        "finops.rag.retriever.milvus_client.search_chunks", fake_search_chunks
    )
    monkeypatch.setattr(
        "finops.rag.retriever.milvus_client.query_chunks", lambda filters=None: [hit]
    )

    response = client.post("/api/v1/knowledge/search", json={"query": "标签规范"})
    assert response.status_code == 200
    body = response.json()
    assert body["hint"] is None
    assert body["hits"][0]["score"] == pytest.approx(0.9)
    assert body["degraded"] is True


def test_search_without_hits_marks_coverage_low(client, monkeypatch) -> None:
    monkeypatch.setattr(
        "finops.rag.retriever.milvus_client.search_chunks",
        lambda vector, top_k=20, filters=None: [],
    )
    monkeypatch.setattr(
        "finops.rag.retriever.milvus_client.query_chunks",
        lambda filters=None: [],
    )

    response = client.post("/api/v1/knowledge/search", json={"query": "未知主题"})
    assert response.status_code == 200
    body = response.json()
    assert body["hits"] == []
    assert body["hint"] == "coverage_low"
    assert body["degraded"] is True


def test_ask_passes_filters_and_exposes_doc_id_degraded(client, monkeypatch) -> None:
    captured: dict[str, Any] = {}

    async def fake_search(
        query: str,
        top_k: int = 5,
        filters: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        captured.update({"query": query, "top_k": top_k, "filters": filters})
        return [
            {
                "chunk_id": "c-1",
                "doc_id": "doc-a",
                "doc_title": "成本治理手册",
                "source": "aliyun/a.md",
                "title": "标签规范",
                "url": "",
                "score": 0.42,
                "text": "部门标签用于分账。",
            }
        ]

    monkeypatch.setattr("finops.rag.retriever.search", fake_search)

    response = client.post(
        "/api/v1/knowledge/ask",
        json={
            "question": "如何做标签分账？",
            "top_k": 3,
            "filters": {"category": "aliyun"},
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert captured == {
        "query": "如何做标签分账？",
        "top_k": 3,
        "filters": {"category": "aliyun"},
    }
    assert body["degraded"] is True
    assert body["hint"] == "coverage_low"
    assert body["citations"]
    citation = body["citations"][0]
    assert citation["doc_id"] == "doc-a"
    assert citation["chunk_id"] == "c-1"
    assert citation["source"] == "aliyun/a.md"


def test_milvus_unavailable_returns_503_without_fabricating_citations(
    client, monkeypatch
) -> None:
    async def unavailable(*_args: Any, **_kwargs: Any) -> Any:
        raise MilvusUnavailable("connection refused")

    monkeypatch.setattr("finops.rag.retriever.search", unavailable)

    search = client.post("/api/v1/knowledge/search", json={"query": "标签规范"})
    assert search.status_code == 503
    search_body = search.json()
    assert search_body["code"] == "MILVUS_UNAVAILABLE"
    assert "hits" not in search_body

    ask = client.post("/api/v1/knowledge/ask", json={"question": "怎么分账？"})
    assert ask.status_code == 503
    ask_body = ask.json()
    assert ask_body["code"] == "MILVUS_UNAVAILABLE"
    assert "citations" not in ask_body
    assert "answer" not in ask_body


def test_search_validation_errors(client) -> None:
    response = client.post("/api/v1/knowledge/search", json={"query": "x", "top_k": 0})
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
