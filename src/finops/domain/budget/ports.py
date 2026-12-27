"""预算上下文端口：预算/告警仓储与通知通道（由基础设施实现）。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from finops.domain.budget.model import (
    BudgetAlertRecord,
    BudgetRecord,
    NotificationChannelResult,
    NotificationMessage,
)
from finops.domain.shared.period import Period


class BudgetRepositoryPort(Protocol):
    """预算与告警仓储端口（实现方：infrastructure/persistence/sqlite）。"""

    def list_budgets(self, period: Period | None = None) -> Sequence[BudgetRecord]:
        """返回指定账期（None 为全部）的预算列表。"""
        ...

    def get_budget(self, budget_id: str) -> BudgetRecord | None: ...

    def find_by_scope(
        self, scope_type: str, scope_value: str, period: str
    ) -> BudgetRecord | None: ...

    def save_budget(self, budget: BudgetRecord) -> BudgetRecord:
        """按 budget_id 幂等写入/更新预算。"""
        ...

    def delete_budget(self, budget_id: str) -> bool:
        """删除预算，存在并删除返回 True；不存在返回 False。"""
        ...

    def list_alerts(self, period: Period) -> Sequence[BudgetAlertRecord]: ...

    def get_alert(
        self, budget_id: str, period: str, threshold_pct: int
    ) -> BudgetAlertRecord | None: ...

    def save_alert(self, alert: BudgetAlertRecord) -> BudgetAlertRecord:
        """按 alert_id 幂等写入/更新告警。"""
        ...


class NotificationPort(Protocol):
    """预算告警通知端口（钉钉/邮件/Webhook 组合，未配置通道如实 skipped）。"""

    def send(self, message: NotificationMessage) -> Sequence[NotificationChannelResult]: ...
