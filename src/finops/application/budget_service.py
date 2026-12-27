"""预算用例：月预算 CRUD、预算评估、三级告警通知与告警查询。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from typing import cast
from uuid import uuid4

from finops.application.common import not_synced_409, parse_current_period_or_422
from finops.core.errors import AppError
from finops.domain.billing.model import BillRecord
from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.billing.tags import apply_resource_tags
from finops.domain.budget.model import (
    DEFAULT_THRESHOLDS,
    BudgetAlertRecord,
    BudgetRecord,
    NotificationChannelResult,
    NotificationMessage,
)
from finops.domain.budget.ports import BudgetRepositoryPort, NotificationPort
from finops.domain.budget.services import BudgetRules
from finops.domain.resource.ports import ResourceRepositoryPort
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money
from finops.domain.shared.tags import lookup_tag
from finops.schemas.budgets import (
    BudgetAlertChannelOut,
    BudgetAlertListOut,
    BudgetAlertOut,
    BudgetCreateIn,
    BudgetDeleteOut,
    BudgetEvaluateOut,
    BudgetListOut,
    BudgetOut,
    BudgetUpdateIn,
)

_ZERO = Decimal("0")
_HTTP_BY_CODE = {
    "VALIDATION_ERROR": 422,
    "INVALID_RANGE": 422,
    "BILL_NOT_SYNCED": 409,
}
_SCOPE_TAG_KEYS = {"cost_center": "cost_center", "project": "project"}


def _translate(exc: DomainError) -> AppError:
    return AppError(exc.code, exc.message, _HTTP_BY_CODE.get(exc.code, 422))


def _budget_out(budget: BudgetRecord) -> BudgetOut:
    return BudgetOut(
        budget_id=budget.budget_id,
        scope_type=budget.scope_type,
        scope_value=budget.scope_value,
        period=budget.period,
        amount=budget.amount.render(),
        currency=budget.currency,
        owner=budget.owner,
        thresholds=list(budget.thresholds),
        created_at=budget.created_at,
        updated_at=budget.updated_at,
    )


def _alert_out(alert: BudgetAlertRecord) -> BudgetAlertOut:
    return BudgetAlertOut(
        alert_id=alert.alert_id,
        budget_id=alert.budget_id,
        scope_type=alert.scope_type,
        scope_value=alert.scope_value,
        period=alert.period,
        threshold_pct=alert.threshold_pct,
        level=alert.level,
        level_label=alert.level_label,
        spent=alert.spent.render(),
        amount=alert.amount.render(),
        usage_pct=str(alert.usage_pct),
        message=alert.message,
        channels=[
            BudgetAlertChannelOut(
                channel=channel.channel,
                ok=channel.ok,
                skipped=channel.skipped,
                detail=channel.detail,
            )
            for channel in alert.channels
        ],
        owner=alert.owner,
        notified_at=alert.notified_at,
        created_at=alert.created_at,
    )


class BudgetService:
    """预算与预算告警应用服务。"""

    def __init__(
        self,
        budget_repository: BudgetRepositoryPort,
        billing_repository: BillingRepositoryPort,
        resource_repository: ResourceRepositoryPort | None = None,
        notifier: NotificationPort | None = None,
    ) -> None:
        self._budgets = budget_repository
        self._billing = billing_repository
        self._resources = resource_repository
        self._notifier = notifier

    def list_budgets(self, period_text: str | None = None) -> BudgetListOut:
        month = parse_current_period_or_422(period_text)
        budgets = list(self._budgets.list_budgets(month))
        return BudgetListOut(
            period=month.label,
            items=[_budget_out(budget) for budget in budgets],
            total=len(budgets),
        )

    def create_budget(self, payload: BudgetCreateIn) -> BudgetOut:
        try:
            scope_type = BudgetRules.validate_scope_type(payload.scope_type)
            scope_value = BudgetRules.validate_scope_value(payload.scope_value)
            amount = BudgetRules.validate_amount(Money.of(payload.amount))
            thresholds = _resolve_thresholds(payload.thresholds)
        except DomainError as exc:
            raise _translate(exc) from exc
        month = parse_current_period_or_422(payload.period)
        currency = (payload.currency or "").strip() or "CNY"
        owner = (payload.owner or "").strip()
        existing = self._budgets.find_by_scope(
            scope_type, scope_value, month.label
        )
        now = datetime.now(UTC)
        budget = BudgetRecord(
            budget_id=existing.budget_id if existing is not None else uuid4().hex,
            scope_type=scope_type,
            scope_value=scope_value,
            period=month.label,
            amount=amount,
            currency=currency,
            owner=owner,
            thresholds=thresholds,
            created_at=existing.created_at or now if existing is not None else now,
            updated_at=now,
        )
        return _budget_out(self._budgets.save_budget(budget))

    def update_budget(self, budget_id: str, payload: BudgetUpdateIn) -> BudgetOut:
        existing = self._budgets.get_budget(budget_id)
        if existing is None:
            raise AppError("NOT_FOUND", f"预算不存在: {budget_id}", 404)
        try:
            amount = existing.amount
            if payload.amount is not None:
                amount = BudgetRules.validate_amount(Money.of(payload.amount))
            thresholds = existing.thresholds
            if payload.thresholds is not None:
                thresholds = BudgetRules.validate_thresholds(
                    cast("Sequence[int]", payload.thresholds)
                )
        except DomainError as exc:
            raise _translate(exc) from exc
        owner = existing.owner if payload.owner is None else payload.owner.strip()
        updated = replace(
            existing,
            amount=amount,
            owner=owner,
            thresholds=thresholds,
            updated_at=datetime.now(UTC),
        )
        return _budget_out(self._budgets.save_budget(updated))

    def delete_budget(self, budget_id: str) -> BudgetDeleteOut:
        if not self._budgets.delete_budget(budget_id):
            raise AppError("NOT_FOUND", f"预算不存在: {budget_id}", 404)
        return BudgetDeleteOut(budget_id=budget_id, deleted=True)

    def list_alerts(self, period_text: str | None = None) -> BudgetAlertListOut:
        month = parse_current_period_or_422(period_text)
        alerts = list(self._budgets.list_alerts(month))
        return BudgetAlertListOut(
            period=month.label,
            items=[_alert_out(alert) for alert in alerts],
            total=len(alerts),
        )

    def evaluate(self, period_text: str | None = None) -> BudgetEvaluateOut:
        month = parse_current_period_or_422(period_text)
        if not self._billing.has_data(month):
            raise not_synced_409(month.label)
        budgets = list(self._budgets.list_budgets(month))
        records: list[BillRecord] = []
        if budgets:
            resource_tags: dict[str, dict[str, str]] = {}
            if self._resources is not None:
                resource_tags = {
                    row.resource_id: dict(row.tags or {})
                    for row in self._resources.iter_all()
                }
            records = apply_resource_tags(
                list(self._billing.fetch_range(month.bounds())), resource_tags
            )
        now = datetime.now(UTC)
        triggered = 0
        for budget in budgets:
            spent_money = self._spent_for(budget, records)
            usage_pct = BudgetRules.usage_pct(spent_money, budget.amount)
            threshold = BudgetRules.highest_threshold(usage_pct, budget.thresholds)
            if threshold is None:
                continue
            level = BudgetRules.level_for(threshold)
            message = BudgetRules.alert_message(budget, spent_money, usage_pct, level)
            existing = self._budgets.get_alert(
                budget.budget_id, month.label, threshold
            )
            if existing is None:
                channels = self._notify(budget, message)
                alert = BudgetAlertRecord(
                    alert_id=uuid4().hex,
                    budget_id=budget.budget_id,
                    scope_type=budget.scope_type,
                    scope_value=budget.scope_value,
                    period=month.label,
                    threshold_pct=threshold,
                    level=level,
                    spent=spent_money,
                    amount=budget.amount,
                    usage_pct=usage_pct,
                    message=message,
                    channels=channels,
                    owner=budget.owner,
                    notified_at=now,
                    created_at=now,
                )
                self._budgets.save_alert(alert)
                triggered += 1
            else:
                updated_alert = replace(
                    existing,
                    level=level,
                    spent=spent_money,
                    amount=budget.amount,
                    usage_pct=usage_pct,
                    message=message,
                    owner=budget.owner,
                )
                self._budgets.save_alert(updated_alert)
        alerts = list(self._budgets.list_alerts(month))
        return BudgetEvaluateOut(
            period=month.label,
            total_budgets=len(budgets),
            triggered=triggered,
            alerts=[_alert_out(alert) for alert in alerts],
        )

    @staticmethod
    def _spent_for(budget: BudgetRecord, records: Sequence[BillRecord]) -> Money:
        tag_key = _SCOPE_TAG_KEYS.get(budget.scope_type, budget.scope_type)
        total = _ZERO
        for record in records:
            if lookup_tag(record.tags, tag_key) == budget.scope_value:
                total += record.cost
        return Money.of(total)

    def _notify(
        self, budget: BudgetRecord, message: str
    ) -> tuple[NotificationChannelResult, ...]:
        if self._notifier is None:
            return ()
        title = f"预算告警：{budget.scope_label} {budget.scope_value} {budget.period}"
        try:
            results = self._notifier.send(
                NotificationMessage(title=title, content=message, owner=budget.owner)
            )
        except Exception as exc:
            # 通知异常不影响预算评估主流程，detail 仅记录异常类型
            return (
                NotificationChannelResult(
                    channel="notify",
                    ok=False,
                    skipped=False,
                    detail=f"发送失败: {type(exc).__name__}",
                ),
            )
        return tuple(results)


def _resolve_thresholds(raw: Sequence[object] | None) -> tuple[int, ...]:
    if raw is None:
        return DEFAULT_THRESHOLDS
    return BudgetRules.validate_thresholds(cast("Sequence[int]", raw))


__all__ = ["BudgetService"]
