"""知识库用例：检索、带引用问答、文档目录管理与索引重建任务。

网关端口由基础设施实现（RAG 检索/问答/摄取）；端口抛出 KnowledgeUnavailable，
应用层统一翻译为 503 MILVUS_UNAVAILABLE（文案与旧实现逐字一致）。
"""

from __future__ import annotations

import asyncio
import hashlib
import inspect
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

from finops.application.job_service import JobService
from finops.core.config import get_settings
from finops.core.errors import AppError
from finops.domain.enums import SyncStatus
from finops.schemas.knowledge import (
    CitationOut,
    KnowledgeAskOut,
    KnowledgeCatalogDocumentOut,
    KnowledgeCatalogOut,
    KnowledgeDeleteOut,
    KnowledgeDocumentDeleteOut,
    KnowledgeDocumentOut,
    KnowledgeDocumentsOut,
    KnowledgeEmbeddingOut,
    KnowledgeHitOut,
    KnowledgeRebuildAcceptedOut,
    KnowledgeSearchOut,
    KnowledgeTaskOut,
    KnowledgeUploadOut,
)

_TASKS: set[asyncio.Task[None]] = set()
COVERAGE_LOW_THRESHOLD = 0.55
COVERAGE_LOW_HINT = "coverage_low"


class KnowledgeUnavailable(Exception):
    """知识库基础设施不可用（端口实现抛出，应用层翻译为标准 HTTP 错误）。"""


class KnowledgeDocumentInvalid(Exception):
    """文档不合法（类型、大小、路径或解析失败），应用层翻译为 422。"""


class KnowledgeDocumentNotFound(Exception):
    """文档不存在，应用层翻译为 404。"""


@dataclass(frozen=True)
class KnowledgeDocumentRecord:
    doc_id: str
    source: str
    name: str = ""
    title: str = ""
    url: str = ""
    kind: str = ""
    size_bytes: int = 0
    category: str = "general"
    product: str = "general"
    phase: str = "general"
    tags: tuple[str, ...] = ()
    status: str = "pending"
    failure_reason: str | None = None
    chunk_count: int = 0
    created_at: datetime | None = None
    updated_at: datetime | None = None
    indexed_at: datetime | None = None


@dataclass(frozen=True)
class KnowledgeTaskRecord:
    task_id: str
    status: str = "pending"
    total_files: int = 0
    processed_files: int = 0
    indexed_files: int = 0
    failed_files: int = 0
    total_chunks: int = 0
    detail: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class KnowledgeCatalogPort(Protocol):
    """知识文档目录 / 重建任务持久化端口（由 SQLite 适配器实现）。"""

    def upsert_document(self, data: Mapping[str, Any]) -> None: ...

    def update_document(self, doc_id: str, fields: Mapping[str, Any]) -> None: ...

    def get_document(self, doc_id: str) -> KnowledgeDocumentRecord | None: ...

    def get_document_by_source(self, source: str) -> KnowledgeDocumentRecord | None: ...

    def list_documents(self, category: str | None = None) -> Sequence[KnowledgeDocumentRecord]: ...

    def delete_document(self, doc_id: str) -> KnowledgeDocumentRecord | None: ...

    def delete_by_source(self, source: str) -> KnowledgeDocumentRecord | None: ...

    def create_task(self) -> str: ...

    def update_task(self, task_id: str, fields: Mapping[str, Any]) -> None: ...

    def finish_task(self, task_id: str, status: str, detail: str | None = None) -> None: ...

    def get_task(self, task_id: str) -> KnowledgeTaskRecord | None: ...


class KnowledgeGatewayPort(Protocol):
    """知识库网关端口：检索 / 问答 / 索引重建 / 文档管理。"""

    async def search(self, query: str, top_k: int) -> Sequence[Mapping[str, Any]]: ...

    async def answer(self, question: str, top_k: int) -> Mapping[str, Any]: ...

    async def build_index(self, *, reset: bool) -> Mapping[str, Any]: ...

    async def list_documents(self) -> Sequence[Mapping[str, Any]]: ...

    async def upload_document(self, filename: str, content: bytes) -> Mapping[str, Any]: ...

    async def delete_document(self, source: str) -> Mapping[str, Any]: ...


def _unavailable(exc: Exception) -> AppError:
    if get_settings().rag_engine == "sag2":
        return AppError(
            "MILVUS_UNAVAILABLE",
            f"知识库暂不可用（{exc}），请确认 SAG2 CLI 已安装并完成索引（sag add）",
            503,
        )
    return AppError(
        "MILVUS_UNAVAILABLE",
        f"知识库暂不可用（{exc}），请先启动 Milvus 并执行 make index",
        503,
    )


def _doc_id_for_source(source: str) -> str:
    return hashlib.sha1(source.encode("utf-8")).hexdigest()[:16]


def _iso(value: datetime | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(UTC).isoformat()


def _clean_filters(filters: Mapping[str, Any] | None) -> dict[str, Any]:
    if not filters:
        return {}
    return {
        str(key): value
        for key, value in filters.items()
        if value not in (None, "", [])
    }


def _float(value: Any, fallback: float = 0.0) -> float:
    if value is None:
        return fallback
    try:
        return float(value)
    except (TypeError, ValueError):
        return fallback


def _hint_for_hits(hits: Sequence[KnowledgeHitOut]) -> str | None:
    if not hits:
        return COVERAGE_LOW_HINT
    if hits[0].score < COVERAGE_LOW_THRESHOLD:
        return COVERAGE_LOW_HINT
    return None


def _hit_out(hit: Mapping[str, Any]) -> KnowledgeHitOut:
    source = str(hit.get("source") or "")
    title = str(hit.get("title") or "")
    chunk_id = str(hit.get("chunk_id") or "")
    score = _float(hit.get("score"))
    doc_id = str(hit.get("doc_id") or "")
    if not doc_id:
        doc_id = _doc_id_for_source(source) if source else chunk_id
    doc_title = str(hit.get("doc_title") or title or "")
    raw_tags = hit.get("tags") or []
    tags = [str(item) for item in raw_tags] if isinstance(raw_tags, (list, tuple, set)) else []
    vector_score = (
        _float(hit.get("vector_score"), score)
        if "vector_score" in hit
        else score
    )
    return KnowledgeHitOut(
        chunk_id=chunk_id,
        text=str(hit.get("text") or ""),
        source=source,
        title=title,
        score=score,
        url=str(hit.get("url") or ""),
        doc_id=doc_id,
        doc_title=doc_title,
        rrf_score=_float(hit.get("rrf_score")),
        vector_score=vector_score,
        bm25_score=_float(hit.get("bm25_score")),
        sag2_score=_float(hit.get("sag2_score")),
        category=str(hit.get("category") or ""),
        product=str(hit.get("product") or ""),
        phase=str(hit.get("phase") or ""),
        tags=tags,
        updated_at=str(hit.get("updated_at") or ""),
    )


class _MemoryCatalog:
    """无目录端口注入时的进程内兜底（测试或独立调用 KnowledgeService 时使用）。"""

    def __init__(self) -> None:
        self._docs: dict[str, KnowledgeDocumentRecord] = {}
        self._tasks: dict[str, KnowledgeTaskRecord] = {}

    def upsert_document(self, data: Mapping[str, Any]) -> None:
        now = datetime.now(UTC)
        doc_id = str(data["doc_id"])
        source = str(data["source"])
        existing = self._docs.get(doc_id)
        if existing is None:
            for other in list(self._docs.values()):
                if other.source == source:
                    self._docs.pop(other.doc_id, None)
        base = existing or KnowledgeDocumentRecord(
            doc_id=doc_id, source=source, created_at=now, updated_at=now
        )
        fields: dict[str, Any] = {}
        for name in (
            "source",
            "name",
            "title",
            "url",
            "kind",
            "size_bytes",
            "category",
            "product",
            "phase",
            "status",
            "failure_reason",
            "chunk_count",
            "indexed_at",
        ):
            if name in data and data[name] is not None:
                fields[name] = data[name]
        if "tags" in data:
            fields["tags"] = tuple(str(item) for item in (data.get("tags") or []))
        fields["doc_id"] = doc_id
        fields["source"] = source
        fields["updated_at"] = now
        self._docs[doc_id] = replace(base, **fields)

    def update_document(self, doc_id: str, fields: Mapping[str, Any]) -> None:
        record = self._docs.get(doc_id)
        if record is None:
            return
        updates: dict[str, Any] = {"updated_at": datetime.now(UTC)}
        for name in (
            "name",
            "title",
            "url",
            "kind",
            "size_bytes",
            "category",
            "product",
            "phase",
            "status",
            "failure_reason",
            "chunk_count",
            "indexed_at",
        ):
            if name in fields:
                updates[name] = fields[name]
        if "tags" in fields:
            updates["tags"] = tuple(str(item) for item in (fields.get("tags") or []))
        self._docs[doc_id] = replace(record, **updates)

    def get_document(self, doc_id: str) -> KnowledgeDocumentRecord | None:
        return self._docs.get(doc_id)

    def get_document_by_source(self, source: str) -> KnowledgeDocumentRecord | None:
        for record in self._docs.values():
            if record.source == source:
                return record
        return None

    def list_documents(self, category: str | None = None) -> list[KnowledgeDocumentRecord]:
        records = list(self._docs.values())
        if category:
            records = [record for record in records if record.category == category]
        records.sort(key=lambda record: (record.category, record.source))
        return records

    def delete_document(self, doc_id: str) -> KnowledgeDocumentRecord | None:
        return self._docs.pop(doc_id, None)

    def delete_by_source(self, source: str) -> KnowledgeDocumentRecord | None:
        record = self.get_document_by_source(source)
        if record is not None:
            self._docs.pop(record.doc_id, None)
        return record

    def create_task(self) -> str:
        now = datetime.now(UTC)
        task_id = uuid4().hex
        self._tasks[task_id] = KnowledgeTaskRecord(
            task_id=task_id, status="pending", created_at=now, updated_at=now
        )
        return task_id

    def update_task(self, task_id: str, fields: Mapping[str, Any]) -> None:
        record = self._tasks.get(task_id)
        if record is None:
            return
        updates: dict[str, Any] = {"updated_at": datetime.now(UTC)}
        for name in (
            "status",
            "total_files",
            "processed_files",
            "indexed_files",
            "failed_files",
            "total_chunks",
            "detail",
        ):
            if name in fields and fields[name] is not None:
                updates[name] = fields[name]
        self._tasks[task_id] = replace(record, **updates)

    def finish_task(self, task_id: str, status: str, detail: str | None = None) -> None:
        record = self._tasks.get(task_id)
        if record is None:
            return
        self._tasks[task_id] = replace(
            record, status=status, detail=detail, updated_at=datetime.now(UTC)
        )

    def get_task(self, task_id: str) -> KnowledgeTaskRecord | None:
        return self._tasks.get(task_id)


def _supports_param(func: Any, name: str) -> bool:
    try:
        signature = inspect.signature(func)
    except (TypeError, ValueError):
        return False
    if name in signature.parameters:
        return True
    return any(
        param.kind == inspect.Parameter.VAR_KEYWORD
        for param in signature.parameters.values()
    )


class KnowledgeService:
    """知识库应用服务。"""

    def __init__(
        self,
        gateway: KnowledgeGatewayPort,
        job_service: JobService,
        catalog: KnowledgeCatalogPort | None = None,
    ) -> None:
        self._gateway = gateway
        self._jobs = job_service
        self._catalog: KnowledgeCatalogPort = catalog or _MemoryCatalog()

    async def search(
        self,
        query: str,
        top_k: int = 5,
        filters: Mapping[str, Any] | None = None,
    ) -> KnowledgeSearchOut:
        filter_dict = _clean_filters(filters)
        meta: dict[str, Any] = {}
        try:
            detail_fn = getattr(self._gateway, "search_detail", None)
            if callable(detail_fn):
                if filter_dict:
                    raw = await detail_fn(query, top_k, filters=filter_dict)
                else:
                    raw = await detail_fn(query, top_k)
            elif filter_dict and _supports_param(self._gateway.search, "filters"):
                raw = await self._gateway.search(query, top_k, filters=filter_dict)
            else:
                raw = await self._gateway.search(query, top_k)
        except KnowledgeUnavailable as exc:
            raise _unavailable(exc) from exc
        if isinstance(raw, Mapping) and "hits" in raw:
            meta = dict(raw)
            hits_raw = list(raw.get("hits") or [])
        else:
            hits_raw = list(raw or [])
        hits = [_hit_out(hit) for hit in hits_raw if isinstance(hit, Mapping)]

        embedding: KnowledgeEmbeddingOut | None = None
        raw_embedding = meta.get("embedding")
        if isinstance(raw_embedding, KnowledgeEmbeddingOut):
            embedding = raw_embedding
        elif isinstance(raw_embedding, Mapping):
            embedding = KnowledgeEmbeddingOut.model_validate(dict(raw_embedding))
        if "degraded" in meta:
            degraded = bool(meta.get("degraded"))
        elif embedding is not None:
            degraded = bool(embedding.degraded)
        else:
            degraded = False
        if "hint" in meta:
            hint = meta.get("hint")
        else:
            hint = _hint_for_hits(hits)
        return KnowledgeSearchOut(
            hits=hits,
            degraded=degraded,
            embedding=embedding,
            hint=hint,
            filters=filter_dict,
        )

    async def ask(
        self,
        question: str,
        top_k: int = 5,
        filters: Mapping[str, Any] | None = None,
    ) -> KnowledgeAskOut:
        filter_dict = _clean_filters(filters)
        try:
            if filter_dict and _supports_param(self._gateway.answer, "filters"):
                result = await self._gateway.answer(question, top_k, filters=filter_dict)
            else:
                result = await self._gateway.answer(question, top_k)
        except KnowledgeUnavailable as exc:
            raise _unavailable(exc) from exc
        payload = dict(result or {})
        citations = [
            CitationOut.model_validate(item) for item in payload.get("citations") or []
        ]
        if "hint" in payload:
            hint = payload.get("hint")
        else:
            hint = COVERAGE_LOW_HINT if not citations else None
        return KnowledgeAskOut(
            answer=str(payload.get("answer") or ""),
            citations=citations,
            degraded=bool(payload.get("degraded", False)),
            hint=hint,
        )

    async def documents(self) -> KnowledgeDocumentsOut:
        """列出知识目录内的文档（按相对路径排序）。"""
        items = await self._gateway.list_documents()
        documents = [KnowledgeDocumentOut.model_validate(dict(item)) for item in items]
        return KnowledgeDocumentsOut(items=documents, total=len(documents))

    async def list_documents(self, category: str | None = None) -> KnowledgeCatalogOut:
        """列出文档目录（含 chunk 数、入库时间、状态与 category 筛选）。"""
        category_filter = category.strip() if category and category.strip() else None
        scan = getattr(self._gateway, "scan_documents", None)
        scanned: list[dict[str, Any]] = []
        if callable(scan):
            scanned = [dict(item) for item in await scan()]
        for doc in scanned:
            source = str(doc.get("source") or "")
            if not source:
                continue
            doc_id = str(doc.get("doc_id") or _doc_id_for_source(source))
            existing = self._catalog.get_document(doc_id)
            if existing is None:
                record = dict(doc)
                record["doc_id"] = doc_id
                record.setdefault("category", "general")
                record.setdefault("product", "general")
                record.setdefault("phase", "general")
                record.setdefault("tags", [])
                record["status"] = "pending"
                record["chunk_count"] = 0
                record["failure_reason"] = None
                record["indexed_at"] = None
                self._catalog.upsert_document(record)
        records = list(self._catalog.list_documents(category=category_filter))
        items = [self._document_out(record) for record in records]
        return KnowledgeCatalogOut(items=items, total=len(items))

    @staticmethod
    def _document_out(record: KnowledgeDocumentRecord) -> KnowledgeCatalogDocumentOut:
        return KnowledgeCatalogDocumentOut(
            doc_id=record.doc_id,
            source=record.source,
            name=record.name,
            title=record.title,
            url=record.url,
            kind=record.kind,
            size_bytes=record.size_bytes,
            category=record.category,
            product=record.product,
            phase=record.phase,
            tags=list(record.tags),
            status=record.status,
            chunk_count=record.chunk_count,
            failure_reason=record.failure_reason,
            created_at=_iso(record.created_at) or "",
            updated_at=_iso(record.updated_at) or "",
            indexed_at=_iso(record.indexed_at),
        )

    async def upload_document(
        self,
        filename: str,
        content: bytes,
        metadata: Mapping[str, Any] | None = None,
    ) -> KnowledgeUploadOut:
        """上传单个文档并增量入库（状态机由网关持久化到文档目录）。"""
        clean_meta = _clean_filters(metadata)
        try:
            if clean_meta and _supports_param(self._gateway.upload_document, "metadata"):
                result = await self._gateway.upload_document(
                    filename, content, metadata=clean_meta
                )
            else:
                result = await self._gateway.upload_document(filename, content)
        except KnowledgeUnavailable as exc:
            raise _unavailable(exc) from exc
        except KnowledgeDocumentInvalid as exc:
            raise AppError("VALIDATION_ERROR", str(exc), 422) from exc
        data = dict(result)
        if not data.get("doc_id"):
            source = str(data.get("source") or "")
            if source:
                data["doc_id"] = _doc_id_for_source(source)
        if not data.get("chunk_count"):
            data["chunk_count"] = int(data.get("chunks") or 0)
        if not data.get("status"):
            data["status"] = "indexed"
        return KnowledgeUploadOut.model_validate(data)

    async def delete_document(self, source: str) -> KnowledgeDeleteOut:
        """删除文档文件并清理对应向量切片。"""
        try:
            result = await self._gateway.delete_document(source)
        except KnowledgeUnavailable as exc:
            raise _unavailable(exc) from exc
        except KnowledgeDocumentInvalid as exc:
            raise AppError("VALIDATION_ERROR", str(exc), 422) from exc
        except KnowledgeDocumentNotFound as exc:
            raise AppError("NOT_FOUND", str(exc), 404) from exc
        actual_source = str(result.get("source") or source)
        self._catalog.delete_by_source(actual_source)
        return KnowledgeDeleteOut(
            source=actual_source,
            removed=bool(result.get("removed", True)),
        )

    async def delete_document_by_id(self, doc_id: str) -> KnowledgeDocumentDeleteOut:
        """按 doc_id 删除文档文件、目录记录与向量切片。"""
        record = self._catalog.get_document(doc_id)
        source = record.source if record is not None else None
        if source is None:
            scan = getattr(self._gateway, "scan_documents", None)
            if callable(scan):
                for item in await scan():
                    doc = dict(item)
                    item_source = str(doc.get("source") or "")
                    if not item_source:
                        continue
                    item_doc_id = str(doc.get("doc_id") or _doc_id_for_source(item_source))
                    if item_doc_id == doc_id or item_source == doc_id:
                        source = item_source
                        break
        if source is None:
            resolver = getattr(self._gateway, "resolve_source_by_doc_id", None)
            if callable(resolver):
                resolved = resolver(doc_id)
                if inspect.isawaitable(resolved):
                    resolved = await resolved
                if resolved:
                    source = str(resolved)
        if not source:
            raise AppError("NOT_FOUND", f"文档不存在: {doc_id}", 404)
        try:
            result = await self._gateway.delete_document(source)
        except KnowledgeUnavailable as exc:
            raise _unavailable(exc) from exc
        except KnowledgeDocumentInvalid as exc:
            raise AppError("VALIDATION_ERROR", str(exc), 422) from exc
        except KnowledgeDocumentNotFound as exc:
            raise AppError("NOT_FOUND", str(exc), 404) from exc
        actual_source = str(result.get("source") or source)
        self._catalog.delete_by_source(actual_source)
        return KnowledgeDocumentDeleteOut(
            doc_id=doc_id,
            source=actual_source,
            removed=bool(result.get("removed", True)),
        )

    async def reindex(self) -> str:
        """后台重建知识索引，返回 job_id；进度通过 /jobs/{job_id} 查询。"""
        today = date.today()
        job_id = self._jobs.open("knowledge_reindex", today, today)
        task = asyncio.create_task(self._reindex_job(job_id))
        _TASKS.add(task)
        task.add_done_callback(_TASKS.discard)
        return job_id

    async def _reindex_job(self, job_id: str) -> None:
        try:
            stats = await self._gateway.build_index(reset=True)
        except Exception as exc:  # noqa: BLE001 - 后台作业需记录所有失败
            self._jobs.close(job_id, SyncStatus.FAILED, f"{type(exc).__name__}: {exc}")
            return
        self._jobs.close(
            job_id, SyncStatus.SUCCESS, f"files={stats['files']}, chunks={stats['chunks']}"
        )

    async def rebuild(self) -> KnowledgeRebuildAcceptedOut:
        """异步重建知识库索引，返回 task_id；进度通过 /knowledge/tasks/{task_id} 查询。"""
        task_id = self._catalog.create_task()
        task = asyncio.create_task(self._rebuild_task(task_id))
        _TASKS.add(task)
        task.add_done_callback(_TASKS.discard)
        return KnowledgeRebuildAcceptedOut(task_id=task_id, status="pending")

    async def _rebuild_task(self, task_id: str) -> None:
        try:
            self._catalog.update_task(task_id, {"status": "running"})
            build = self._gateway.build_index
            if _supports_param(build, "on_progress"):
                stats = await build(
                    reset=True,
                    on_progress=lambda event: self._on_rebuild_event(task_id, event),
                )
            else:
                stats = await build(reset=True)
            self._catalog.finish_task(
                task_id,
                "done",
                f"files={stats.get('files', 0)}, chunks={stats.get('chunks', 0)}",
            )
        except Exception as exc:  # noqa: BLE001 - 后台任务需记录所有失败
            self._catalog.finish_task(task_id, "failed", f"{type(exc).__name__}: {exc}")

    def _on_rebuild_event(self, task_id: str, event: Mapping[str, Any]) -> None:
        if not isinstance(event, Mapping):
            return
        kind = event.get("event")
        if kind == "start":
            self._catalog.update_task(
                task_id,
                {
                    "status": "running",
                    "total_files": int(event.get("total_files") or 0),
                },
            )
            return
        if kind != "file":
            return
        source = str(event.get("source") or "")
        ok = bool(event.get("ok"))
        chunks = int(event.get("chunks") or 0)
        error = event.get("error")
        self._catalog.update_task(
            task_id,
            {
                "status": "running",
                "total_files": int(event.get("total_files") or 0),
                "processed_files": int(event.get("processed_files") or 0),
                "indexed_files": int(event.get("indexed_files") or 0),
                "failed_files": int(event.get("failed_files") or 0),
                "total_chunks": int(event.get("total_chunks") or 0),
                "detail": f"正在索引 {source}" if source else None,
            },
        )
        if not source:
            return
        meta = event.get("meta")
        now = datetime.now(UTC)
        if isinstance(meta, Mapping):
            record = dict(meta)
            record["doc_id"] = str(record.get("doc_id") or _doc_id_for_source(source))
            record["source"] = source
            record["name"] = str(record.get("name") or source.rsplit("/", 1)[-1])
            record["status"] = "indexed" if ok else "failed"
            record["chunk_count"] = chunks if ok else 0
            record["failure_reason"] = None if ok else (str(error) if error else "解析失败")
            record["indexed_at"] = now if ok else None
            self._catalog.upsert_document(record)
        else:
            existing = self._catalog.get_document_by_source(source)
            if existing is None:
                self._catalog.upsert_document(
                    {
                        "doc_id": _doc_id_for_source(source),
                        "source": source,
                        "name": source.rsplit("/", 1)[-1],
                        "title": Path(source).stem,
                        "kind": Path(source).suffix.lstrip("."),
                        "status": "failed",
                        "chunk_count": 0,
                        "failure_reason": str(error) if error else "解析失败",
                    }
                )
            else:
                self._catalog.update_document(
                    existing.doc_id,
                    {
                        "status": "failed",
                        "chunk_count": 0,
                        "failure_reason": str(error) if error else "解析失败",
                        "indexed_at": None,
                    },
                )

    async def get_task(self, task_id: str) -> KnowledgeTaskOut:
        record = self._catalog.get_task(task_id)
        if record is None:
            raise AppError("NOT_FOUND", f"重建任务不存在: {task_id}", 404)
        return KnowledgeTaskOut(
            task_id=record.task_id,
            status=record.status,
            total_files=record.total_files,
            processed_files=record.processed_files,
            indexed_files=record.indexed_files,
            failed_files=record.failed_files,
            total_chunks=record.total_chunks,
            detail=record.detail,
            created_at=_iso(record.created_at) or "",
            updated_at=_iso(record.updated_at) or "",
        )


__all__ = [
    "KnowledgeCatalogPort",
    "KnowledgeDocumentInvalid",
    "KnowledgeDocumentNotFound",
    "KnowledgeDocumentRecord",
    "KnowledgeGatewayPort",
    "KnowledgeService",
    "KnowledgeTaskRecord",
    "KnowledgeUnavailable",
]
