"""分析上下文领域模型：成本异常发现、优化建议、优化任务与日粒度异常。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from finops.domain.shared.money import Money
from finops.domain.shared.period import Period

TASK_STATUSES = ("pending", "in_progress", "done", "ignored")
TASK_STATUS_LABELS: dict[str, str] = {
    "pending": "待处理",
    "in_progress": "处理中",
    "done": "已完成",
    "ignored": "已忽略",
}
TASK_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "pending": ("in_progress", "done", "ignored"),
    "in_progress": ("pending", "done", "ignored"),
    "done": (),
    "ignored": (),
}
RISK_LEVELS = ("high", "mid", "low")


@dataclass(frozen=True)
class AnomalyFinding:
    """单个维度键的异常发现：基线均值、实际均值、偏离幅度与 sigma。"""

    key: str
    expected: Money
    actual: Money
    delta_pct: Decimal
    sigma: Decimal


@dataclass(frozen=True)
class AnomalyReport:
    """账期异常检测结果（按偏离度降序）。"""

    period: Period
    dimension: str
    findings: tuple[AnomalyFinding, ...]


@dataclass(frozen=True)
class DailyAnomalyFinding:
    """单日成本异常：日环比骤增或相对滚动基线 3σ 上穿。"""

    date: date
    key: str
    product_code: str
    product_name: str
    instance_id: str | None
    expected: Money
    actual: Money
    baseline_avg: Money
    prev_day_cost: Money
    delta_pct: Decimal | None
    sigma: Decimal
    triggers: tuple[str, ...]
    reason: str


@dataclass(frozen=True)
class DailyAnomalyReport:
    """日粒度异常检测结果（按日期升序、同日按 sigma 降序）。"""

    period: Period
    dimension: str
    mom_threshold_pct: Decimal
    sigma_threshold: Decimal
    findings: tuple[DailyAnomalyFinding, ...]


@dataclass(frozen=True)
class RecommendationFinding:
    """待转成动作的发现项（来自闲置/异常/分账覆盖率/知识库/优化规则）。"""

    kind: str
    summary: str
    evidence_ref: str
    impact_hint: str | None = None
    impact_amount: str | None = None
    risk_level: str | None = None
    doc_id: str | None = None


@dataclass(frozen=True)
class RecommendationAction:
    """可执行优化动作，必须携带 evidence_ref 以便追溯。"""

    title: str
    impact: str
    effort: str
    evidence_ref: str
    risk_level: str | None = None
    doc_id: str | None = None
    impact_amount: str | None = None


@dataclass(frozen=True)
class RecommendationPlan:
    """账期优化动作清单（period 保持请求原文，不做格式假设）。"""

    period: str
    actions: tuple[RecommendationAction, ...]


@dataclass(frozen=True)
class OptimizationFinding:
    """优化规则命中结果（问题 + 影响金额 + 动作 + 风险 + 知识引用）。"""

    rule_code: str
    title: str
    resource_id: str
    resource_type: str
    problem: str
    action: str
    impact_amount: Money
    currency: str = "CNY"
    risk_level: str = "low"
    doc_id: str | None = None
    owner: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class OptimizationTaskRecord:
    """优化任务：由规则扫描生成，支持指派 owner 与状态跟踪。"""

    task_id: str
    rule_code: str
    resource_id: str
    resource_type: str
    period: str
    problem: str
    recommendation: str
    impact_amount: Money
    currency: str = "CNY"
    risk_level: str = "low"
    doc_id: str | None = None
    owner: str | None = None
    status: str = "pending"
    ignore_reason: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @property
    def status_label(self) -> str:
        return TASK_STATUS_LABELS.get(self.status, self.status)
