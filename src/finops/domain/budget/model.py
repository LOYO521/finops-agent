"""预算上下文领域模型：月预算、预算告警、通知消息与通道结果。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal

from finops.domain.shared.money import Money

BUDGET_SCOPE_TYPES = ("cost_center", "project")
SCOPE_TYPE_LABELS: dict[str, str] = {"cost_center": "成本中心", "project": "项目"}
DEFAULT_THRESHOLDS: tuple[int, ...] = (50, 80, 100)
ALERT_LEVELS = ("warning", "critical", "exceeded")
LEVEL_LABELS: dict[str, str] = {
    "warning": "预警",
    "critical": "严重预警",
    "exceeded": "已超支",
}


@dataclass(frozen=True)
class BudgetRecord:
    """月预算：按成本中心或项目 + 账期唯一。"""

    budget_id: str
    scope_type: str
    scope_value: str
    period: str
    amount: Money
    currency: str = "CNY"
    owner: str = ""
    thresholds: tuple[int, ...] = DEFAULT_THRESHOLDS
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def scope_label(self) -> str:
        return SCOPE_TYPE_LABELS.get(self.scope_type, self.scope_type)


@dataclass(frozen=True)
class NotificationChannelResult:
    """单个通知通道的发送结果（未配置 skipped=True，不视为失败）。"""

    channel: str
    ok: bool
    skipped: bool = False
    detail: str = ""


@dataclass(frozen=True)
class NotificationMessage:
    """待发送通知：标题、正文（含 @owner）与责任人。"""

    title: str
    content: str
    owner: str = ""


@dataclass(frozen=True)
class BudgetAlertRecord:
    """预算告警记录：同一 (budget_id, period, threshold_pct) 仅通知一次。"""

    alert_id: str
    budget_id: str
    scope_type: str
    scope_value: str
    period: str
    threshold_pct: int
    level: str
    spent: Money
    amount: Money
    usage_pct: Decimal
    message: str
    channels: tuple[NotificationChannelResult, ...] = field(default_factory=tuple)
    owner: str = ""
    notified_at: datetime | None = None
    created_at: datetime | None = None

    @property
    def level_label(self) -> str:
        return LEVEL_LABELS.get(self.level, self.level)


@dataclass(frozen=True)
class BudgetEvaluation:
    """一次预算评估结果。"""

    period: str
    total_budgets: int
    triggered: int
    alerts: tuple[BudgetAlertRecord, ...]
