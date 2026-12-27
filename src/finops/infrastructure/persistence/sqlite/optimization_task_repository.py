"""SQLite 优化任务仓储：OptimizationTaskRepositoryPort 的唯一实现。"""

from __future__ import annotations

from collections.abc import Sequence

from finops.db.sqlite.models import OptimizationTask
from finops.db.sqlite.repositories import optimization_repo
from finops.domain.analysis.model import OptimizationTaskRecord
from finops.domain.analysis.ports import OptimizationTaskRepositoryPort
from finops.domain.shared.money import Money
from finops.infrastructure.persistence.sqlite.scope import session_scope


def _to_record(row: OptimizationTask) -> OptimizationTaskRecord:
    return OptimizationTaskRecord(
        task_id=row.task_id,
        rule_code=row.rule_code,
        resource_id=row.resource_id,
        resource_type=row.resource_type,
        period=row.period,
        problem=row.problem,
        recommendation=row.recommendation,
        impact_amount=Money.of(row.impact_amount),
        currency=row.currency or "CNY",
        risk_level=row.risk_level or "low",
        doc_id=row.doc_id,
        owner=row.owner,
        status=row.status or "pending",
        ignore_reason=row.ignore_reason,
        evidence=dict(row.evidence or {}),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


class SqliteOptimizationTaskRepository(OptimizationTaskRepositoryPort):
    """优化任务仓储端口实现。"""

    def get(self, task_id: str) -> OptimizationTaskRecord | None:
        with session_scope() as session:
            row = optimization_repo.get_task(session, task_id)
            return None if row is None else _to_record(row)

    def find_by_key(
        self, rule_code: str, resource_id: str
    ) -> OptimizationTaskRecord | None:
        with session_scope() as session:
            row = optimization_repo.find_task_by_key(session, rule_code, resource_id)
            return None if row is None else _to_record(row)

    def list_tasks(
        self,
        *,
        status: str | None = None,
        owner: str | None = None,
        rule_code: str | None = None,
        period: str | None = None,
        limit: int = 100,
    ) -> tuple[Sequence[OptimizationTaskRecord], int]:
        with session_scope() as session:
            rows, total = optimization_repo.list_tasks(
                session,
                status=status,
                owner=owner,
                rule_code=rule_code,
                period=period,
                limit=limit,
            )
            return [_to_record(row) for row in rows], total

    def save(self, task: OptimizationTaskRecord) -> OptimizationTaskRecord:
        with session_scope() as session:
            try:
                row = optimization_repo.save_task(session, task)
                session.commit()
            except Exception:
                session.rollback()
                raise
            return _to_record(row)


__all__ = ["SqliteOptimizationTaskRepository"]
