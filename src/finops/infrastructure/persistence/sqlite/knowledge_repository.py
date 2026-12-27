"""SQLite 知识文档目录/重建任务仓储：KnowledgeCatalogPort 的实现（短会话）。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from finops.application.knowledge_service import (
    KnowledgeCatalogPort,
    KnowledgeDocumentRecord,
    KnowledgeTaskRecord,
)
from finops.db.sqlite.models import KnowledgeDocument, KnowledgeTask
from finops.db.sqlite.repositories import knowledge_repo
from finops.infrastructure.persistence.sqlite.scope import session_scope


def _doc_record(doc: KnowledgeDocument) -> KnowledgeDocumentRecord:
    return KnowledgeDocumentRecord(
        doc_id=doc.doc_id,
        source=doc.source,
        name=doc.name or "",
        title=doc.title or "",
        url=doc.url or "",
        kind=doc.kind or "",
        size_bytes=int(doc.size_bytes or 0),
        category=doc.category or "general",
        product=doc.product or "general",
        phase=doc.phase or "general",
        tags=tuple(str(item) for item in (doc.tags or [])),
        status=doc.status or "pending",
        failure_reason=doc.failure_reason,
        chunk_count=int(doc.chunk_count or 0),
        created_at=doc.created_at,
        updated_at=doc.updated_at,
        indexed_at=doc.indexed_at,
    )


def _task_record(task: KnowledgeTask) -> KnowledgeTaskRecord:
    return KnowledgeTaskRecord(
        task_id=task.task_id,
        status=task.status or "pending",
        total_files=int(task.total_files or 0),
        processed_files=int(task.processed_files or 0),
        indexed_files=int(task.indexed_files or 0),
        failed_files=int(task.failed_files or 0),
        total_chunks=int(task.total_chunks or 0),
        detail=task.detail,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )


class SqliteKnowledgeRepository(KnowledgeCatalogPort):
    """知识文档目录与重建任务端口实现。"""

    def upsert_document(self, data: Mapping[str, Any]) -> None:
        with session_scope() as session:
            knowledge_repo.upsert_document(session, data)
            session.commit()

    def update_document(self, doc_id: str, fields: Mapping[str, Any]) -> None:
        with session_scope() as session:
            knowledge_repo.update_document(session, doc_id, fields)
            session.commit()

    def get_document(self, doc_id: str) -> KnowledgeDocumentRecord | None:
        with session_scope() as session:
            doc = knowledge_repo.get_document(session, doc_id)
            return _doc_record(doc) if doc is not None else None

    def get_document_by_source(self, source: str) -> KnowledgeDocumentRecord | None:
        with session_scope() as session:
            doc = knowledge_repo.get_document_by_source(session, source)
            return _doc_record(doc) if doc is not None else None

    def list_documents(self, category: str | None = None) -> list[KnowledgeDocumentRecord]:
        with session_scope() as session:
            docs = knowledge_repo.list_documents(session, category)
            return [_doc_record(doc) for doc in docs]

    def delete_document(self, doc_id: str) -> KnowledgeDocumentRecord | None:
        with session_scope() as session:
            doc = knowledge_repo.delete_document(session, doc_id)
            record = _doc_record(doc) if doc is not None else None
            session.commit()
            return record

    def delete_by_source(self, source: str) -> KnowledgeDocumentRecord | None:
        with session_scope() as session:
            doc = knowledge_repo.delete_document_by_source(session, source)
            record = _doc_record(doc) if doc is not None else None
            session.commit()
            return record

    def create_task(self) -> str:
        with session_scope() as session:
            task_id = knowledge_repo.create_task(session)
            session.commit()
            return task_id

    def update_task(self, task_id: str, fields: Mapping[str, Any]) -> None:
        with session_scope() as session:
            knowledge_repo.update_task(session, task_id, fields)
            session.commit()

    def finish_task(self, task_id: str, status: str, detail: str | None = None) -> None:
        with session_scope() as session:
            knowledge_repo.finish_task(session, task_id, status, detail)
            session.commit()

    def get_task(self, task_id: str) -> KnowledgeTaskRecord | None:
        with session_scope() as session:
            task = knowledge_repo.get_task(session, task_id)
            return _task_record(task) if task is not None else None


__all__ = ["SqliteKnowledgeRepository"]
