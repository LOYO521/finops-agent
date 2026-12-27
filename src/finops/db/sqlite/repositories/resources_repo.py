"""资源仓储：快照的写入、分页查询、新增窗口过滤与标签更新。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from finops.db.sqlite.models import Resource
from finops.domain.resource.model import ResourceRecord


def list_resources(
    session: Session,
    resource_type: str | None = None,
    region_id: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Resource], int]:
    conditions = []
    if resource_type:
        conditions.append(Resource.resource_type == resource_type)
    if region_id:
        conditions.append(Resource.region_id == region_id)

    count_stmt = select(func.count()).select_from(Resource).where(*conditions)
    total = int(session.scalar(count_stmt) or 0)

    stmt = (
        select(Resource)
        .where(*conditions)
        .order_by(Resource.resource_id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    return list(session.scalars(stmt).all()), total


def all_resources(session: Session, resource_type: str | None = None) -> list[Resource]:
    stmt = select(Resource)
    if resource_type:
        stmt = stmt.where(Resource.resource_type == resource_type)
    return list(session.scalars(stmt.order_by(Resource.resource_id)).all())


def get_resource(session: Session, resource_id: str) -> Resource | None:
    return session.get(Resource, resource_id)


def list_created_between(
    session: Session,
    start: datetime,
    end: datetime,
    resource_type: str | None = None,
) -> list[Resource]:
    """创建时间落在 [start, end)；无云端创建时间时回退首次入库时间。"""
    effective = func.coalesce(Resource.created_at, Resource.first_seen_at)
    stmt = select(Resource).where(effective >= start, effective < end)
    if resource_type:
        stmt = stmt.where(Resource.resource_type == resource_type)
    return list(session.scalars(stmt.order_by(effective, Resource.resource_id)).all())


def update_tags(
    session: Session,
    resource_id: str,
    set_tags: Mapping[str, str],
    remove_keys: Sequence[str],
) -> Resource | None:
    row = session.get(Resource, resource_id)
    if row is None:
        return None
    tags = dict(row.tags or {})
    tags.update(set_tags)
    for key in remove_keys:
        tags.pop(key, None)
    row.tags = tags
    return row


def upsert_resource(session: Session, record: ResourceRecord) -> None:
    existing = session.get(Resource, record.resource_id)
    if existing is None:
        session.add(
            Resource(
                resource_id=record.resource_id,
                resource_type=record.resource_type,
                region_id=record.region_id,
                status=record.status,
                tags=record.tags,
                metrics=record.metrics,
                account_id=record.account_id,
                resource_group_id=record.resource_group_id,
                **({"snapshot_at": record.snapshot_at} if record.snapshot_at else {}),
                **({"created_at": record.created_at} if record.created_at else {}),
            )
        )
        return
    existing.resource_type = record.resource_type
    existing.region_id = record.region_id
    existing.status = record.status
    existing.tags = record.tags
    existing.metrics = record.metrics
    if record.snapshot_at:
        existing.snapshot_at = record.snapshot_at
    # 云端创建时间只补不丢：本次拉取缺失时保留既有值
    if record.created_at:
        existing.created_at = record.created_at
    # 账号 / 资源组只补不丢
    if record.account_id:
        existing.account_id = record.account_id
    if record.resource_group_id:
        existing.resource_group_id = record.resource_group_id
