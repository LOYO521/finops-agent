"""分析上下文领域模型：成本异常发现与优化建议。"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from finops.domain.shared.money import Money
from finops.domain.shared.period import Period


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
class RecommendationFinding:
    """待转成动作的发现项（来自闲置/异常/分账覆盖率/知识库）。"""

    kind: str
    summary: str
    evidence_ref: str
    impact_hint: str | None = None


@dataclass(frozen=True)
class RecommendationAction:
    """可执行优化动作，必须携带 evidence_ref 以便追溯。"""

    title: str
    impact: str
    effort: str
    evidence_ref: str


@dataclass(frozen=True)
class RecommendationPlan:
    """账期优化动作清单（period 保持请求原文，不做格式假设）。"""

    period: str
    actions: tuple[RecommendationAction, ...]
