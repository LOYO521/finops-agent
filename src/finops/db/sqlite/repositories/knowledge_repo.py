"""知识文档目录与重建任务 SQLite 仓储。"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from finops.db.sqlite.models import KnowledgeDocument, KnowledgeTask

_DOC_FIELDS = (
    "source",
    "name",
    "title",
    "url",
    "kind",
    "size_bytes",
    "category",
    "product",
    "phase",
    "tags",
    "status",
    "failure_reason",
    "chunk_count",
    "indexed_at",
)
_NULLABLE_DOC_FIELDS = {"failure_reason", "indexed_at", "url", "title"}
_TASK_FIELDS = (
    "status",
    "total_files",
    "processed_files",
    "indexed_files",
    "failed_files",
    "total_chunks",
    "detail",
)


def _utcnow() -> datetime:
    return datetime.now(UTC)


def get_document(session: Session, doc_id: str) -> KnowledgeDocument | None:
    return session.get(KnowledgeDocument, doc_id)


def get_document_by_source(session: Session, source: str) -> KnowledgeDocument | None:
    return session.scalars(
        select(KnowledgeDocument).where(KnowledgeDocument.source == source)
    ).first()


def list_documents(session: Session, category: str | None = None) -> list[KnowledgeDocument]:
    stmt = select(KnowledgeDocument).order_by(
        KnowledgeDocument.category, KnowledgeDocument.source
    )
    if category:
        stmt = stmt.where(KnowledgeDocument.category == category)
    return list(session.scalars(stmt).all())


def upsert_document(session: Session, data: Mapping[str, Any]) -> KnowledgeDocument:
    doc_id = str(data["doc_id"])
    source = str(data["source"])
    doc = session.get(KnowledgeDocument, doc_id)
    if doc is None:
        by_source = get_document_by_source(session, source)
        if by_source is not None and by_source.doc_id != doc_id:
            session.delete(by_source)
            session.flush()
        else:
            doc = by_source
    now = _utcnow()
    if doc is None:
        doc = KnowledgeDocument(
            doc_id=doc_id,
            source=source,
            created_at=now,
            updated_at=now,
        )
        session.add(doc)
    for field in _DOC_FIELDS:
        if field not in data:
            if field not in data and field == "source":
                doc.source = source
            continue
        value = data[field]
        if value is None and field not in _NULLABLE_DOC_FIELDS:
            continue
        if field == "tags":
            value = [str(item) for item in (value or [])]
        setattr(doc, field, value)
    doc.source = source
    doc.updated_at = now
    return doc


def update_document(session: Session, doc_id: str, fields: Mapping[str, Any]) -> None:
    doc = session.get(KnowledgeDocument, doc_id)
    if doc is None:
        return
    for field in _DOC_FIELDS:
        if field not in fields:
            continue
        value = fields[field]
        if value is None and field not in _NULLABLE_DOC_FIELDS:
            continue
        if field == "tags":
            value = [str(item) for item in (value or [])]
        setattr(doc, field, value)
    doc.updated_at = fields.get("updated_at") or _utcnow()


def delete_document(session: Session, doc_id: str) -> KnowledgeDocument | None:
    doc = session.get(KnowledgeDocument, doc_id)
    if doc is not None:
        session.delete(doc)
    return doc


def delete_document_by_source(session: Session, source: str) -> KnowledgeDocument | None:
    doc = get_document_by_source(session, source)
    if doc is not None:
        session.delete(doc)
    return doc


def create_task(session: Session) -> str:
    now = _utcnow()
    task_id = uuid4().hex
    session.add(KnowledgeTask(task_id=task_id, status="pending", created_at=now, updated_at=now))
    return task_id


def get_task(session: Session, task_id: str) -> KnowledgeTask | None:
    return session.get(KnowledgeTask, task_id)


def update_task(session: Session, task_id: str, fields: Mapping[str, Any]) -> None:
    task = session.get(KnowledgeTask, task_id)
    if task is None:
        return
    for field in _TASK_FIELDS:
        if field in fields and fields[field] is not None:
            setattr(task, field, fields[field])
    task.updated_at = fields.get("updated_at") or _utcnow()


def finish_task(
    session: Session, task_id: str, status: str, detail: str | None = None
) -> None:
    task = session.get(KnowledgeTask, task_id)
    if task is None:
        return
    task.status = status
    task.detail = detail
    task.updated_at = _utcnow()
