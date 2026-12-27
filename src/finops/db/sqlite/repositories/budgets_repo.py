"""预算与预算告警仓储：按范围/账期查询、幂等写入与删除。"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from finops.db.sqlite.models import Budget, BudgetAlert
from finops.domain.budget.model import BudgetAlertRecord, BudgetRecord


def list_budgets(session: Session, period: str | None = None) -> list[Budget]:
    stmt = select(Budget).order_by(
        Budget.period.desc(), Budget.scope_type, Budget.scope_value
    )
    if period:
        stmt = stmt.where(Budget.period == period)
    return list(session.scalars(stmt).all())


def get_budget(session: Session, budget_id: str) -> Budget | None:
    return session.get(Budget, budget_id)


def find_budget(
    session: Session, scope_type: str, scope_value: str, period: str
) -> Budget | None:
    stmt = select(Budget).where(
        Budget.scope_type == scope_type,
        Budget.scope_value == scope_value,
        Budget.period == period,
    )
    return session.scalars(stmt).first()


def save_budget(session: Session, record: BudgetRecord) -> Budget:
    stamp = record.updated_at or datetime.now(UTC)
    row = session.get(Budget, record.budget_id)
    if row is None:
        row = Budget(
            budget_id=record.budget_id,
            scope_type=record.scope_type,
            scope_value=record.scope_value,
            period=record.period,
            amount=record.amount.amount,
            currency=record.currency,
            owner=record.owner,
            thresholds=[int(item) for item in record.thresholds],
            created_at=record.created_at or stamp,
            updated_at=stamp,
        )
        session.add(row)
        return row
    row.scope_type = record.scope_type
    row.scope_value = record.scope_value
    row.period = record.period
    row.amount = record.amount.amount
    row.currency = record.currency
    row.owner = record.owner
    row.thresholds = [int(item) for item in record.thresholds]
    if record.created_at:
        row.created_at = record.created_at
    row.updated_at = stamp
    return row


def delete_budget(session: Session, budget_id: str) -> bool:
    row = session.get(Budget, budget_id)
    if row is None:
        return False
    session.delete(row)
    return True


def get_alert(
    session: Session, budget_id: str, period: str, threshold_pct: int
) -> tuple[BudgetAlert, Budget] | None:
    stmt = (
        select(BudgetAlert, Budget)
        .join(Budget, Budget.budget_id == BudgetAlert.budget_id)
        .where(
            BudgetAlert.budget_id == budget_id,
            BudgetAlert.period == period,
            BudgetAlert.threshold_pct == threshold_pct,
        )
    )
    row = session.execute(stmt).first()
    if row is None:
        return None
    alert, budget = row
    return alert, budget


def list_alerts(session: Session, period: str) -> list[tuple[BudgetAlert, Budget]]:
    stmt = (
        select(BudgetAlert, Budget)
        .join(Budget, Budget.budget_id == BudgetAlert.budget_id)
        .where(BudgetAlert.period == period)
        .order_by(
            BudgetAlert.created_at,
            BudgetAlert.budget_id,
            BudgetAlert.threshold_pct,
        )
    )
    return [(alert, budget) for alert, budget in session.execute(stmt).all()]


def save_alert(session: Session, record: BudgetAlertRecord) -> BudgetAlert:
    stamp = record.created_at or datetime.now(UTC)
    channels = [
        {
            "channel": item.channel,
            "ok": item.ok,
            "skipped": item.skipped,
            "detail": item.detail,
        }
        for item in record.channels
    ]
    row = session.get(BudgetAlert, record.alert_id)
    if row is None:
        row = BudgetAlert(
            alert_id=record.alert_id,
            budget_id=record.budget_id,
            period=record.period,
            threshold_pct=record.threshold_pct,
            level=record.level,
            spent=record.spent.amount,
            amount=record.amount.amount,
            usage_pct=record.usage_pct,
            message=record.message,
            channels=channels,
            notified_at=record.notified_at,
            created_at=stamp,
        )
        session.add(row)
        return row
    row.budget_id = record.budget_id
    row.period = record.period
    row.threshold_pct = record.threshold_pct
    row.level = record.level
    row.spent = record.spent.amount
    row.amount = record.amount.amount
    row.usage_pct = record.usage_pct
    row.message = record.message
    row.channels = channels
    row.notified_at = record.notified_at
    if record.created_at:
        row.created_at = record.created_at
    return row
