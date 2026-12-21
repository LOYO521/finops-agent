"""知识库用例：检索、带引用问答与索引重建（Milvus 不可用时翻译为 503）。

网关端口由基础设施实现（RAG 检索/问答/摄取）；端口抛出 KnowledgeUnavailable，
应用层统一翻译为 503 MILVUS_UNAVAILABLE（文案与旧实现逐字一致）。
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from datetime import date
from typing import Any, Protocol

from finops.application.job_service import JobService
from finops.core.errors import AppError
from finops.domain.enums import SyncStatus
from finops.schemas.knowledge import (
    CitationOut,
    KnowledgeAskOut,
    KnowledgeDeleteOut,
    KnowledgeDocumentOut,
    KnowledgeDocumentsOut,
    KnowledgeHitOut,
    KnowledgeSearchOut,
    KnowledgeUploadOut,
)

_TASKS: set[asyncio.Task[None]] = set()


class KnowledgeUnavailable(Exception):
    """知识库基础设施不可用（端口实现抛出，应用层翻译为标准 HTTP 错误）。"""


class KnowledgeDocumentInvalid(Exception):
    """文档不合法（类型、大小、路径或解析失败），应用层翻译为 422。"""


class KnowledgeDocumentNotFound(Exception):
    """文档不存在，应用层翻译为 404。"""


class KnowledgeGatewayPort(Protocol):
    """知识库网关端口：检索 / 问答 / 索引重建 / 文档管理。"""

    async def search(self, query: str, top_k: int) -> Sequence[Mapping[str, Any]]: ...

    async def answer(self, question: str, top_k: int) -> Mapping[str, Any]: ...

    async def build_index(self, *, reset: bool) -> Mapping[str, Any]: ...

    async def list_documents(self) -> Sequence[Mapping[str, Any]]: ...

    async def upload_document(self, filename: str, content: bytes) -> Mapping[str, Any]: ...

    async def delete_document(self, source: str) -> Mapping[str, Any]: ...


def _unavailable(exc: Exception) -> AppError:
    return AppError(
        "MILVUS_UNAVAILABLE",
        f"知识库暂不可用（{exc}），请先启动 Milvus 并执行 make index",
        503,
    )


class KnowledgeService:
    """知识库应用服务。"""

    def __init__(self, gateway: KnowledgeGatewayPort, job_service: JobService) -> None:
        self._gateway = gateway
        self._jobs = job_service

    async def search(self, query: str, top_k: int = 5) -> KnowledgeSearchOut:
        try:
            hits = await self._gateway.search(query, top_k)
        except KnowledgeUnavailable as exc:
            raise _unavailable(exc) from exc
        return KnowledgeSearchOut(
            hits=[
                KnowledgeHitOut(
                    chunk_id=str(hit.get("chunk_id")),
                    text=str(hit.get("text") or ""),
                    source=str(hit.get("source") or ""),
                    title=str(hit.get("title") or ""),
                    score=float(hit.get("score") or 0.0),
                    url=str(hit.get("url") or ""),
                    graph=bool(hit.get("graph")),
                    rrf_score=hit.get("rrf_score"),
                    rrf_rank=hit.get("rrf_rank"),
                )
                for hit in hits
            ]
        )

    async def ask(self, question: str, top_k: int = 5) -> KnowledgeAskOut:
        try:
            result = await self._gateway.answer(question, top_k)
        except KnowledgeUnavailable as exc:
            raise _unavailable(exc) from exc
        return KnowledgeAskOut(
            answer=str(result.get("answer") or ""),
            citations=[CitationOut.model_validate(item) for item in result.get("citations") or []],
        )

    async def documents(self) -> KnowledgeDocumentsOut:
        """列出知识目录内的文档（按相对路径排序）。"""
        items = await self._gateway.list_documents()
        documents = [KnowledgeDocumentOut.model_validate(dict(item)) for item in items]
        return KnowledgeDocumentsOut(items=documents, total=len(documents))

    async def upload_document(self, filename: str, content: bytes) -> KnowledgeUploadOut:
        """上传单个文档并增量入库。"""
        try:
            result = await self._gateway.upload_document(filename, content)
        except KnowledgeUnavailable as exc:
            raise _unavailable(exc) from exc
        except KnowledgeDocumentInvalid as exc:
            raise AppError("VALIDATION_ERROR", str(exc), 422) from exc
        return KnowledgeUploadOut.model_validate(dict(result))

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
        return KnowledgeDeleteOut(
            source=str(result.get("source") or source),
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


__all__ = [
    "KnowledgeDocumentInvalid",
    "KnowledgeDocumentNotFound",
    "KnowledgeGatewayPort",
    "KnowledgeService",
    "KnowledgeUnavailable",
]
