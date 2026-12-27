"""KnowledgeService 假网关单测：输出映射、503 翻译与重建作业收尾。"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any

import pytest

from finops.application.knowledge_service import (
    KnowledgeDocumentInvalid,
    KnowledgeDocumentNotFound,
    KnowledgeService,
    KnowledgeUnavailable,
)
from finops.core.errors import AppError
from finops.domain.enums import SyncStatus


class FakeGateway:
    """KnowledgeGatewayPort 的内存实现（可注入失败）。"""

    def __init__(self) -> None:
        self.hits: list[dict[str, Any]] = []
        self.answer_result: dict[str, Any] = {"answer": "", "citations": []}
        self.index_stats: dict[str, Any] = {"files": 1, "chunks": 2}
        self.documents_list: list[dict[str, Any]] = []
        self.upload_result: dict[str, Any] = {
            "source": "uploads/a.md",
            "name": "a.md",
            "title": "A",
            "url": "",
            "kind": "md",
            "size_bytes": 12,
            "chunks": 1,
        }
        self.uploads: list[tuple[str, bytes]] = []
        self.deletes: list[str] = []
        self.fail: Exception | None = None

    async def search(self, query: str, top_k: int) -> Sequence[Mapping[str, Any]]:
        if self.fail is not None:
            raise self.fail
        return self.hits

    async def answer(self, question: str, top_k: int) -> Mapping[str, Any]:
        if self.fail is not None:
            raise self.fail
        return self.answer_result

    async def build_index(self, *, reset: bool) -> Mapping[str, Any]:
        if self.fail is not None:
            raise self.fail
        return self.index_stats

    async def list_documents(self) -> Sequence[Mapping[str, Any]]:
        if self.fail is not None:
            raise self.fail
        return self.documents_list

    async def upload_document(self, filename: str, content: bytes) -> Mapping[str, Any]:
        if self.fail is not None:
            raise self.fail
        self.uploads.append((filename, content))
        return self.upload_result

    async def delete_document(self, source: str) -> Mapping[str, Any]:
        if self.fail is not None:
            raise self.fail
        self.deletes.append(source)
        return {"source": source, "removed": True}


class FakeJobService:
    """记录开立/收尾调用的作业服务替身。"""

    def __init__(self) -> None:
        self.opened: list[tuple[str, date, date]] = []
        self.closed: list[tuple[str, SyncStatus, str | None]] = []

    def open(self, job_type: str, range_start: date, range_end: date) -> str:
        self.opened.append((job_type, range_start, range_end))
        return "job-1"

    def close(self, job_id: str, status: SyncStatus, detail: str | None = None) -> None:
        self.closed.append((job_id, status, detail))


async def _wait_closed(jobs: FakeJobService) -> None:
    for _ in range(100):
        if jobs.closed:
            return
        await asyncio.sleep(0)
    raise AssertionError("后台任务未在预期轮次内收尾")


async def test_search_maps_hits_with_defaults() -> None:
    gateway = FakeGateway()
    gateway.hits = [
        {
            "chunk_id": "c-1",
            "text": "文本",
            "source": "a.md",
            "title": "标题",
            "score": 0.9,
            "url": "https://help.aliyun.com/zh/ecs/savings-plans",
        },
        {"chunk_id": 2},
    ]
    result = await KnowledgeService(gateway, FakeJobService()).search("标签规范", top_k=3)  # type: ignore[arg-type]

    assert [hit.chunk_id for hit in result.hits] == ["c-1", "2"]
    assert result.hits[0].score == 0.9
    assert result.hits[0].url == "https://help.aliyun.com/zh/ecs/savings-plans"
    assert result.hits[1].text == ""
    assert result.hits[1].source == ""
    assert result.hits[1].score == 0.0
    assert result.hits[1].url == ""


async def test_search_unavailable_raises_503() -> None:
    gateway = FakeGateway()
    gateway.fail = KnowledgeUnavailable("connection refused")
    with pytest.raises(AppError) as excinfo:
        await KnowledgeService(gateway, FakeJobService()).search("标签规范")  # type: ignore[arg-type]
    assert excinfo.value.code == "MILVUS_UNAVAILABLE"
    assert excinfo.value.http_status == 503
    assert (
        excinfo.value.message
        == "知识库暂不可用（connection refused），请先启动 Milvus 并执行 make index"
    )


async def test_ask_maps_answer_and_citations() -> None:
    gateway = FakeGateway()
    gateway.answer_result = {
        "answer": "按标签分账",
        "citations": [
            {
                "chunk_id": "c-1",
                "source": "a.md",
                "title": "标签",
                "url": "https://help.aliyun.com/zh/ecs/savings-plans",
            }
        ],
    }
    result = await KnowledgeService(gateway, FakeJobService()).ask("如何分账？")  # type: ignore[arg-type]

    assert result.answer == "按标签分账"
    (citation,) = result.citations
    assert citation.chunk_id == "c-1"
    assert citation.source == "a.md"
    assert citation.url == "https://help.aliyun.com/zh/ecs/savings-plans"


async def test_ask_unavailable_raises_503() -> None:
    gateway = FakeGateway()
    gateway.fail = KnowledgeUnavailable("connection refused")
    with pytest.raises(AppError) as excinfo:
        await KnowledgeService(gateway, FakeJobService()).ask("如何分账？")  # type: ignore[arg-type]
    assert excinfo.value.code == "MILVUS_UNAVAILABLE"
    assert excinfo.value.http_status == 503


async def test_reindex_opens_job_and_records_stats() -> None:
    jobs = FakeJobService()
    service = KnowledgeService(FakeGateway(), jobs)  # type: ignore[arg-type]

    job_id = await service.reindex()
    assert job_id == "job-1"
    today = date.today()
    assert jobs.opened == [("knowledge_reindex", today, today)]

    await _wait_closed(jobs)
    assert jobs.closed == [("job-1", SyncStatus.SUCCESS, "files=1, chunks=2")]


async def test_reindex_failure_records_detail() -> None:
    gateway = FakeGateway()
    gateway.fail = RuntimeError("milvus down")
    jobs = FakeJobService()
    service = KnowledgeService(gateway, jobs)  # type: ignore[arg-type]

    await service.reindex()
    await _wait_closed(jobs)
    assert jobs.closed == [("job-1", SyncStatus.FAILED, "RuntimeError: milvus down")]


async def test_documents_lists_mapped_items() -> None:
    gateway = FakeGateway()
    gateway.documents_list = [
        {
            "source": "aliyun/ecs-savings-plans.md",
            "name": "ecs-savings-plans.md",
            "title": "什么是节省计划",
            "url": "https://help.aliyun.com/zh/ecs/savings-plans",
            "kind": "md",
            "size_bytes": 1234,
            "updated_at": "2026-12-15T00:00:00+00:00",
        }
    ]
    result = await KnowledgeService(gateway, FakeJobService()).documents()  # type: ignore[arg-type]
    assert result.total == 1
    assert result.items[0].source == "aliyun/ecs-savings-plans.md"
    assert result.items[0].url == "https://help.aliyun.com/zh/ecs/savings-plans"


async def test_upload_document_success_and_invalid() -> None:
    gateway = FakeGateway()
    issue = KnowledgeService(gateway, FakeJobService())
    result = await issue.upload_document("a.md", b"# A")
    assert result.source == "uploads/a.md"
    assert gateway.uploads == [("a.md", b"# A")]

    gateway.fail = KnowledgeDocumentInvalid("不支持的文件类型：.exe")
    with pytest.raises(AppError) as excinfo:
        await issue.upload_document("a.exe", b"x")
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.http_status == 422

    gateway.fail = KnowledgeUnavailable("connection refused")
    with pytest.raises(AppError) as excinfo2:
        await issue.upload_document("a.md", b"x")
    assert excinfo2.value.code == "MILVUS_UNAVAILABLE"
    assert excinfo2.value.http_status == 503


async def test_delete_document_success_and_errors() -> None:
    gateway = FakeGateway()
    issue = KnowledgeService(gateway, FakeJobService())
    result = await issue.delete_document("uploads/a.md")
    assert result.removed is True
    assert gateway.deletes == ["uploads/a.md"]

    gateway.fail = KnowledgeDocumentNotFound("文档不存在: uploads/a.md")
    with pytest.raises(AppError) as excinfo:
        await issue.delete_document("uploads/a.md")
    assert excinfo.value.code == "NOT_FOUND"
    assert excinfo.value.http_status == 404

    gateway.fail = KnowledgeDocumentInvalid("非法路径")
    with pytest.raises(AppError) as excinfo2:
        await issue.delete_document("../a.md")
    assert excinfo2.value.code == "VALIDATION_ERROR"
    assert excinfo2.value.http_status == 422

    gateway.fail = KnowledgeUnavailable("connection refused")
    with pytest.raises(AppError) as excinfo3:
        await issue.delete_document("uploads/a.md")
    assert excinfo3.value.code == "MILVUS_UNAVAILABLE"
    assert excinfo3.value.http_status == 503


class RichGateway(FakeGateway):
    """支持 filters、目录扫描、状态进度与目录元数据的网关替身。"""

    def __init__(self) -> None:
        super().__init__()
        self.detail_calls: list[dict[str, Any]] = []
        self.answer_calls: list[dict[str, Any]] = []
        self.scan_items: list[dict[str, Any]] = []
        self.upload_calls: list[dict[str, Any]] = []
        self.build_calls: list[dict[str, Any]] = []
        self.build_events: list[dict[str, Any]] = []
        self.build_fail: Exception | None = None

    async def search_detail(
        self,
        query: str,
        top_k: int,
        filters: Mapping[str, Any] | None = None,
    ) -> Mapping[str, Any]:
        if self.fail is not None:
            raise self.fail
        self.detail_calls.append({"query": query, "top_k": top_k, "filters": filters})
        return {
            "hits": [
                {
                    "chunk_id": "c-1",
                    "doc_id": "doc-001",
                    "doc_title": "文档标题",
                    "title": "章节",
                    "text": "正文",
                    "source": "aliyun/a.md",
                    "score": 0.42,
                    "vector_score": 0.42,
                    "bm25_score": 1.5,
                    "rrf_score": 0.03,
                    "url": "",
                    "category": "aliyun",
                    "product": "ecs",
                    "phase": "optimize",
                    "tags": ["finops"],
                    "updated_at": "2026-12-01T00:00:00+00:00",
                }
            ],
            "embedding": {
                "provider": "hash",
                "model": "hash-embedder",
                "dim": 1024,
                "degraded": True,
            },
            "degraded": True,
            "hint": "coverage_low",
            "filters": dict(filters or {}),
        }

    async def answer(
        self,
        question: str,
        top_k: int,
        filters: Mapping[str, Any] | None = None,
    ) -> Mapping[str, Any]:
        if self.fail is not None:
            raise self.fail
        self.answer_calls.append(
            {"question": question, "top_k": top_k, "filters": filters}
        )
        return {
            "answer": "按标签分账",
            "citations": [
                {
                    "chunk_id": "c-1",
                    "doc_id": "doc-001",
                    "source": "aliyun/a.md",
                    "title": "标签规范",
                    "url": "",
                }
            ],
            "degraded": True,
            "hint": None,
        }

    async def scan_documents(self) -> Sequence[Mapping[str, Any]]:
        return [dict(item) for item in self.scan_items]

    async def upload_document(
        self,
        filename: str,
        content: bytes,
        metadata: Mapping[str, Any] | None = None,
    ) -> Mapping[str, Any]:
        if self.fail is not None:
            raise self.fail
        self.upload_calls.append(
            {"filename": filename, "content": content, "metadata": metadata}
        )
        return {
            "doc_id": "doc-up",
            "source": "uploads/b.md",
            "name": "b.md",
            "title": "B",
            "url": "",
            "kind": "md",
            "size_bytes": len(content),
            "chunks": 3,
            "category": "custom",
            "product": "ecs",
            "phase": "optimize",
            "tags": ["finops"],
            "status": "indexed",
            "updated_at": "2026-12-01T00:00:00+00:00",
        }

    def resolve_source_by_doc_id(self, doc_id: str) -> str | None:
        if doc_id == "doc-resolved":
            return "uploads/resolved.md"
        return None

    async def build_index(
        self,
        *,
        reset: bool,
        on_progress: Any = None,
    ) -> Mapping[str, Any]:
        self.build_calls.append({"reset": reset})
        if self.build_fail is not None:
            raise self.build_fail
        if on_progress is not None:
            for event in self.build_events:
                on_progress(event)
        return {"files": 1, "chunks": 2}


async def test_search_detail_passes_filters_and_reports_degraded() -> None:
    gateway = RichGateway()
    service = KnowledgeService(gateway, FakeJobService())  # type: ignore[arg-type]

    result = await service.search(
        "标签规范",
        top_k=3,
        filters={"category": "aliyun", "product": "", "tags": []},
    )

    assert gateway.detail_calls == [
        {"query": "标签规范", "top_k": 3, "filters": {"category": "aliyun"}}
    ]
    assert result.degraded is True
    assert result.hint == "coverage_low"
    assert result.filters == {"category": "aliyun"}
    assert result.embedding is not None
    assert result.embedding.provider == "hash"
    assert result.embedding.degraded is True
    hit = result.hits[0]
    assert hit.doc_id == "doc-001"
    assert hit.doc_title == "文档标题"
    assert hit.rrf_score == pytest.approx(0.03)
    assert hit.bm25_score == pytest.approx(1.5)
    assert hit.vector_score == pytest.approx(0.42)
    assert hit.tags == ["finops"]
    assert hit.category == "aliyun"


async def test_search_legacy_fake_infers_coverage_low() -> None:
    gateway = FakeGateway()
    gateway.hits = [
        {
            "chunk_id": "c-1",
            "text": "低分",
            "source": "a.md",
            "title": "T",
            "score": 0.3,
        }
    ]
    result = await KnowledgeService(gateway, FakeJobService()).search("问题")  # type: ignore[arg-type]
    assert result.hint == "coverage_low"
    assert result.degraded is False


async def test_ask_passes_filters_and_maps_degraded_hint() -> None:
    gateway = RichGateway()
    service = KnowledgeService(gateway, FakeJobService())  # type: ignore[arg-type]

    result = await service.ask("分账怎么做？", top_k=4, filters={"phase": "operate"})

    assert gateway.answer_calls == [
        {"question": "分账怎么做？", "top_k": 4, "filters": {"phase": "operate"}}
    ]
    assert result.answer == "按标签分账"
    assert result.degraded is True
    assert result.hint is None
    assert result.citations[0].doc_id == "doc-001"


async def test_list_documents_syncs_disk_metadata_into_catalog() -> None:
    gateway = RichGateway()
    gateway.scan_items = [
        {
            "doc_id": "doc-a",
            "source": "aliyun/a.md",
            "name": "a.md",
            "title": "A",
            "url": "https://example.com/a",
            "kind": "md",
            "size_bytes": 10,
            "category": "aliyun",
            "product": "ecs",
            "phase": "optimize",
            "tags": ["finops"],
            "updated_at": "2026-12-01T00:00:00+00:00",
        },
        {
            "doc_id": "doc-b",
            "source": "uploads/b.md",
            "name": "b.md",
            "title": "B",
            "url": "",
            "kind": "md",
            "size_bytes": 20,
            "category": "upload",
            "product": "finops",
            "phase": "operate",
            "tags": [],
            "updated_at": "2026-12-01T00:00:00+00:00",
        },
    ]
    service = KnowledgeService(gateway, FakeJobService())  # type: ignore[arg-type]

    first = await service.list_documents()
    second = await service.list_documents()
    filtered = await service.list_documents(category="upload")

    assert first.total == 2
    assert second.total == 2
    assert filtered.total == 1
    assert filtered.items[0].source == "uploads/b.md"
    assert filtered.items[0].category == "upload"
    assert filtered.items[0].status == "pending"
    assert filtered.items[0].chunk_count == 0
    aliyun_item = next(item for item in first.items if item.doc_id == "doc-a")
    assert aliyun_item.tags == ["finops"]
    assert aliyun_item.created_at and aliyun_item.updated_at


async def test_upload_document_passes_metadata_and_maps_counts() -> None:
    gateway = RichGateway()
    service = KnowledgeService(gateway, FakeJobService())  # type: ignore[arg-type]

    result = await service.upload_document(
        "b.md",
        b"# B",
        metadata={"category": "custom", "tags": ["finops"], "product": ""},
    )

    assert gateway.upload_calls == [
        {
            "filename": "b.md",
            "content": b"# B",
            "metadata": {"category": "custom", "tags": ["finops"]},
        }
    ]
    assert result.doc_id == "doc-up"
    assert result.chunk_count == 3
    assert result.chunks == 3
    assert result.category == "custom"
    assert result.status == "indexed"
    assert result.tags == ["finops"]


async def test_delete_document_by_id_uses_catalog_scan_and_resolver() -> None:
    gateway = RichGateway()
    gateway.scan_items = [
        {
            "doc_id": "doc-a",
            "source": "uploads/a.md",
            "name": "a.md",
            "category": "upload",
        }
    ]
    service = KnowledgeService(gateway, FakeJobService())  # type: ignore[arg-type]
    await service.list_documents()

    result = await service.delete_document_by_id("doc-a")
    assert result.doc_id == "doc-a"
    assert result.source == "uploads/a.md"
    assert gateway.deletes == ["uploads/a.md"]

    via_resolver = await service.delete_document_by_id("doc-resolved")
    assert via_resolver.source == "uploads/resolved.md"
    assert gateway.deletes[-1] == "uploads/resolved.md"

    with pytest.raises(AppError) as excinfo:
        await service.delete_document_by_id("missing-doc")
    assert excinfo.value.code == "NOT_FOUND"
    assert excinfo.value.http_status == 404

    gateway.fail = KnowledgeUnavailable("connection refused")
    with pytest.raises(AppError) as excinfo2:
        await service.delete_document_by_id("doc-a")
    assert excinfo2.value.code == "MILVUS_UNAVAILABLE"


async def test_rebuild_progress_updates_task_and_catalog() -> None:
    gateway = RichGateway()
    gateway.build_events = [
        {"event": "start", "total_files": 2},
        {
            "event": "file",
            "source": "aliyun/a.md",
            "ok": True,
            "chunks": 4,
            "error": None,
            "total_files": 2,
            "processed_files": 1,
            "indexed_files": 1,
            "failed_files": 0,
            "total_chunks": 4,
            "meta": {
                "doc_id": "doc-a",
                "source": "aliyun/a.md",
                "name": "a.md",
                "title": "A",
                "category": "aliyun",
                "product": "ecs",
                "phase": "optimize",
                "tags": ["finops"],
            },
        },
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
            "total_chunks": 4,
            "meta": None,
        },
    ]
    service = KnowledgeService(gateway, FakeJobService())  # type: ignore[arg-type]

    accepted = await service.rebuild()
    assert accepted.status == "pending"
    assert accepted.task_id

    for _ in range(100):
        task = await service.get_task(accepted.task_id)
        if task.status in {"done", "failed"}:
            break
        await asyncio.sleep(0)
    assert task.status == "done"
    assert task.total_files == 2
    assert task.processed_files == 2
    assert task.indexed_files == 1
    assert task.failed_files == 1
    assert task.total_chunks == 4
    assert task.detail == "files=1, chunks=2"
    assert gateway.build_calls == [{"reset": True}]

    catalog = await service.list_documents()
    items = {item.doc_id: item for item in catalog.items}
    assert items["doc-a"].status == "indexed"
    assert items["doc-a"].chunk_count == 4
    assert items["doc-a"].indexed_at is not None
    broken = next(
        item for item in catalog.items if item.source == "broken.pdf"
    )
    assert broken.status == "failed"
    assert broken.failure_reason == "PDF 解析失败"

    with pytest.raises(AppError) as excinfo:
        await service.get_task("missing-task")
    assert excinfo.value.code == "NOT_FOUND"
    assert excinfo.value.http_status == 404


async def test_rebuild_failure_marks_task_failed() -> None:
    gateway = RichGateway()
    gateway.build_fail = RuntimeError("milvus down")
    service = KnowledgeService(gateway, FakeJobService())  # type: ignore[arg-type]

    accepted = await service.rebuild()
    for _ in range(100):
        task = await service.get_task(accepted.task_id)
        if task.status == "failed":
            break
        await asyncio.sleep(0)

    assert task.status == "failed"
    assert task.detail == "RuntimeError: milvus down"
