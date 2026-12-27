"""SQLite 预算仓储：BudgetRepositoryPort 的唯一实现。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from finops.db.sqlite.models import Budget, BudgetAlert
from finops.db.sqlite.repositories import budgets_repo
from finops.domain.budget.model import (
    DEFAULT_THRESHOLDS,
    BudgetAlertRecord,
    BudgetRecord,
    NotificationChannelResult,
)
from finops.domain.budget.ports import BudgetRepositoryPort
from finops.domain.shared.money import Money, as_decimal
from finops.domain.shared.period import Period
from finops.infrastructure.persistence.sqlite.scope import session_scope


def _to_budget(row: Budget) -> BudgetRecord:
    thresholds = tuple(int(item) for item in (row.thresholds or ()))
    if not thresholds:
        thresholds = DEFAULT_THRESHOLDS
    return BudgetRecord(
        budget_id=row.budget_id,
        scope_type=row.scope_type,
        scope_value=row.scope_value,
        period=row.period,
        amount=Money.of(row.amount),
        currency=row.currency or "CNY",
        owner=row.owner or "",
        thresholds=thresholds,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _to_channels(raw: object) -> tuple[NotificationChannelResult, ...]:
    if not isinstance(raw, list):
        return ()
    results: list[NotificationChannelResult] = []
    for item in raw:
        if not isinstance(item, Mapping):
            continue
        channel = str(item.get("channel", "") or "")
        if not channel:
            continue
        results.append(
            NotificationChannelResult(
                channel=channel,
                ok=bool(item.get("ok", False)),
                skipped=bool(item.get("skipped", False)),
                detail=str(item.get("detail", "") or ""),
            )
        )
    return tuple(results)


def _to_alert(alert: BudgetAlert, budget: Budget) -> BudgetAlertRecord:
    return BudgetAlertRecord(
        alert_id=alert.alert_id,
        budget_id=alert.budget_id,
        scope_type=budget.scope_type,
        scope_value=budget.scope_value,
        period=alert.period,
        threshold_pct=int(alert.threshold_pct),
        level=alert.level,
        spent=Money.of(alert.spent),
        amount=Money.of(alert.amount),
        usage_pct=as_decimal(alert.usage_pct),
        message=alert.message,
        channels=_to_channels(alert.channels),
        owner=budget.owner or "",
        notified_at=alert.notified_at,
        created_at=alert.created_at,
    )


class SqliteBudgetRepository(BudgetRepositoryPort):
    """预算与告警仓储端口实现。"""

    def list_budgets(self, period: Period | None = None) -> Sequence[BudgetRecord]:
        label = period.label if period is not None else None
        with session_scope() as session:
            rows = budgets_repo.list_budgets(session, label)
            return [_to_budget(row) for row in rows]

    def get_budget(self, budget_id: str) -> BudgetRecord | None:
        with session_scope() as session:
            row = budgets_repo.get_budget(session, budget_id)
            return None if row is None else _to_budget(row)

    def find_by_scope(
        self, scope_type: str, scope_value: str, period: str
    ) -> BudgetRecord | None:
        with session_scope() as session:
            row = budgets_repo.find_budget(session, scope_type, scope_value, period)
            return None if row is None else _to_budget(row)

    def save_budget(self, budget: BudgetRecord) -> BudgetRecord:
        with session_scope() as session:
            try:
                row = budgets_repo.save_budget(session, budget)
                session.commit()
            except Exception:
                session.rollback()
                raise
            return _to_budget(row)

    def delete_budget(self, budget_id: str) -> bool:
        with session_scope() as session:
            try:
                deleted = budgets_repo.delete_budget(session, budget_id)
                session.commit()
            except Exception:
                session.rollback()
                raise
            return deleted

    def list_alerts(self, period: Period) -> Sequence[BudgetAlertRecord]:
        with session_scope() as session:
            rows = budgets_repo.list_alerts(session, period.label)
            return [_to_alert(alert, budget) for alert, budget in rows]

    def get_alert(
        self, budget_id: str, period: str, threshold_pct: int
    ) -> BudgetAlertRecord | None:
        with session_scope() as session:
            row = budgets_repo.get_alert(session, budget_id, period, threshold_pct)
            if row is None:
                return None
            alert, budget = row
            return _to_alert(alert, budget)

    def save_alert(self, alert: BudgetAlertRecord) -> BudgetAlertRecord:
        with session_scope() as session:
            try:
                budgets_repo.save_alert(session, alert)
                session.commit()
                row = budgets_repo.get_alert(
                    session, alert.budget_id, alert.period, alert.threshold_pct
                )
                if row is None:  # pragma: no cover - 刚写入的告警应可回查
                    return alert
                alert_row, budget = row
                return _to_alert(alert_row, budget)
            except Exception:
                session.rollback()
                raise


__all__ = ["SqliteBudgetRepository"]
