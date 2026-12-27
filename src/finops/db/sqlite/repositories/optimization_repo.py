"""优化任务仓储：任务幂等查询、筛选分页与写入更新。"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from finops.db.sqlite.models import OptimizationTask
from finops.domain.analysis.model import OptimizationTaskRecord


def get_task(session: Session, task_id: str) -> OptimizationTask | None:
    return session.get(OptimizationTask, task_id)


def find_task_by_key(
    session: Session, rule_code: str, resource_id: str
) -> OptimizationTask | None:
    stmt = select(OptimizationTask).where(
        OptimizationTask.rule_code == rule_code,
        OptimizationTask.resource_id == resource_id,
    )
    return session.scalars(stmt).first()


def list_tasks(
    session: Session,
    *,
    status: str | None = None,
    owner: str | None = None,
    rule_code: str | None = None,
    period: str | None = None,
    limit: int = 100,
) -> tuple[list[OptimizationTask], int]:
    conditions = []
    if status:
        conditions.append(OptimizationTask.status == status)
    if owner:
        conditions.append(OptimizationTask.owner == owner)
    if rule_code:
        conditions.append(OptimizationTask.rule_code == rule_code)
    if period:
        conditions.append(OptimizationTask.period == period)

    count_stmt = select(func.count()).select_from(OptimizationTask)
    stmt = select(OptimizationTask)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
        stmt = stmt.where(*conditions)
    total = int(session.scalar(count_stmt) or 0)
    stmt = stmt.order_by(
        OptimizationTask.updated_at.desc(), OptimizationTask.task_id
    ).limit(limit)
    return list(session.scalars(stmt).all()), total


def save_task(session: Session, record: OptimizationTaskRecord) -> OptimizationTask:
    """按 task_id 幂等写入/更新任务行（未提供时间戳时取当前 UTC）。"""
    stamp = record.updated_at or datetime.now(UTC)
    row = session.get(OptimizationTask, record.task_id)
    if row is None:
        row = OptimizationTask(
            task_id=record.task_id,
            rule_code=record.rule_code,
            resource_id=record.resource_id,
            resource_type=record.resource_type,
            period=record.period,
            problem=record.problem,
            recommendation=record.recommendation,
            impact_amount=record.impact_amount.amount,
            currency=record.currency,
            risk_level=record.risk_level,
            doc_id=record.doc_id,
            owner=record.owner,
            status=record.status,
            ignore_reason=record.ignore_reason,
            evidence=dict(record.evidence or {}),
            created_at=record.created_at or stamp,
            updated_at=stamp,
        )
        session.add(row)
        return row
    row.rule_code = record.rule_code
    row.resource_id = record.resource_id
    row.resource_type = record.resource_type
    row.period = record.period
    row.problem = record.problem
    row.recommendation = record.recommendation
    row.impact_amount = record.impact_amount.amount
    row.currency = record.currency
    row.risk_level = record.risk_level
    row.doc_id = record.doc_id
    row.owner = record.owner
    row.status = record.status
    row.ignore_reason = record.ignore_reason
    row.evidence = dict(record.evidence or {})
    if record.created_at:
        row.created_at = record.created_at
    row.updated_at = stamp
    return row
