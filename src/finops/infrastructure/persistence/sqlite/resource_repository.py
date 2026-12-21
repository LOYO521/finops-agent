"""SQLite 资源仓储：ResourceRepositoryPort 的唯一实现。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime

from finops.db.sqlite.models import Resource
from finops.db.sqlite.repositories import resources_repo
from finops.domain.resource.model import ResourceRecord
from finops.domain.resource.ports import ResourceRepositoryPort
from finops.infrastructure.persistence.sqlite.scope import session_scope


def _to_record(row: Resource) -> ResourceRecord:
    return ResourceRecord(
        resource_id=row.resource_id,
        resource_type=row.resource_type,
        region_id=row.region_id,
        status=row.status,
        tags=dict(row.tags or {}),
        metrics=dict(row.metrics or {}),
        snapshot_at=row.snapshot_at,
        created_at=row.created_at,
        first_seen_at=row.first_seen_at,
    )


class SqliteResourceRepository(ResourceRepositoryPort):
    """资源快照仓储端口实现。"""

    def list_page(
        self,
        resource_type: str | None = None,
        region_id: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[Sequence[ResourceRecord], int]:
        with session_scope() as session:
            rows, total = resources_repo.list_resources(
                session,
                resource_type=resource_type,
                region_id=region_id,
                page=page,
                page_size=page_size,
            )
            return [_to_record(row) for row in rows], total

    def iter_all(self, resource_type: str | None = None) -> Sequence[ResourceRecord]:
        with session_scope() as session:
            rows = resources_repo.all_resources(session, resource_type)
            return [_to_record(row) for row in rows]

    def get(self, resource_id: str) -> ResourceRecord | None:
        with session_scope() as session:
            row = resources_repo.get_resource(session, resource_id)
            return None if row is None else _to_record(row)

    def list_created_between(
        self,
        start: datetime,
        end: datetime,
        resource_type: str | None = None,
    ) -> Sequence[ResourceRecord]:
        with session_scope() as session:
            rows = resources_repo.list_created_between(session, start, end, resource_type)
            return [_to_record(row) for row in rows]

    def update_tags(
        self,
        resource_id: str,
        set_tags: Mapping[str, str],
        remove_keys: Sequence[str],
    ) -> ResourceRecord | None:
        with session_scope() as session:
            row = resources_repo.update_tags(session, resource_id, set_tags, remove_keys)
            if row is None:
                return None
            session.commit()
            return _to_record(row)

    def upsert_many(self, records: Sequence[ResourceRecord]) -> int:
        if not records:
            return 0
        with session_scope() as session:
            try:
                for record in records:
                    resources_repo.upsert_resource(session, record)
                session.commit()
            except Exception:
                session.rollback()
                raise
        return len(records)
