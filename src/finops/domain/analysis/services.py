"""分析领域服务：异常检测与建议生成，纯计算、零 IO。

异常检测口径（与 specs 及历史实现保持一致）：
- 基线 = 账期开始前 30 天，按维度键分日聚合后的日均成本；
- 实际 = 账期内同维度键的日均成本；
- sigma = (实际 - 基线) / 基线日成本总体标准差；标准差为 0 时差异即视为 999σ；
- 无基线的键（新资源）不参与判定；|sigma| < 阈值不报告。
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

from finops.domain.analysis.model import (
    AnomalyFinding,
    AnomalyReport,
    RecommendationAction,
    RecommendationFinding,
    RecommendationPlan,
)
from finops.domain.billing.model import BillRecord
from finops.domain.enums import AnomalyDimension
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money
from finops.domain.shared.period import Period

BASELINE_DAYS = 30

# kind -> (title, effort, default_impact)
_KIND_RULES: dict[str, tuple[str, str, str]] = {
    "idle": ("释放或降配闲置资源", "低", "节省该资源持续产生的费用"),
    "anomaly": ("复核异常成本来源并止损", "中", "阻断异常支出的持续发生"),
    "tag_coverage": ("补齐缺失标签并重算分账", "中", "提升分账覆盖率，减少未分配成本"),
    "knowledge": ("参考最佳实践调整计费方式", "中", "按知识库建议优化选型与计费"),
    "IDLE_INSTANCE": ("停机、降配或释放闲置实例", "低", "节省该资源持续产生的费用"),
    "RIGHTSIZING": ("降低一档实例规格", "中", "预计节省 40% 资源成本"),
    "UNMOUNTED_DISK": ("快照后释放未挂载云盘", "低", "回收未挂载云盘存储费用"),
    "IDLE_EIP": ("释放闲置弹性 IP", "低", "回收闲置公网 IP 费用"),
    "PRICING_CONVERT": ("转为包年包月或节省计划", "中", "预计节省 20–40% 成本"),
    "SPOT_REPLACE": ("替换为抢占式实例", "高", "预计节省 70–80% 成本"),
    "SNAPSHOT_REDUNDANT": ("调整自动快照保留策略", "低", "降低快照存储冗余成本"),
    "TEMP_EXPIRED": ("通知 owner 清理到期临时资源", "低", "回收到期临时资源成本"),
}
_FALLBACK = ("复核该项并制定整改计划", "中", "降低潜在浪费")


def _resolve_kind(kind: str) -> tuple[str, str, str]:
    for candidate in (kind, kind.strip().upper(), kind.strip().lower()):
        if candidate in _KIND_RULES:
            return _KIND_RULES[candidate]
    return _FALLBACK


def _key_for(
    product_code: str, instance_id: str | None, tags: Mapping[str, str], dimension: str
) -> str:
    if dimension == AnomalyDimension.PRODUCT.value:
        return product_code
    if dimension == AnomalyDimension.INSTANCE.value:
        return instance_id or "(account)"
    if dimension == AnomalyDimension.TAG.value:
        rendered = ",".join(f"{key}={value}" for key, value in sorted(tags.items()))
        return rendered or "(untagged)"
    raise DomainError("INVALID_DIMENSION", f"不支持的维度: {dimension}")


def _daily_average(buckets: dict[date, Decimal]) -> float:
    if not buckets:
        return 0.0
    return float(sum(buckets.values(), Decimal("0"))) / len(buckets)


class AnomalyDetector:
    """按维度键对比账期成本与近 30 天基线，输出 sigma 偏离。"""

    @staticmethod
    def detect(
        period: Period,
        records: Sequence[BillRecord],
        dimension: str = AnomalyDimension.PRODUCT.value,
        threshold_sigma: float = 2.0,
    ) -> AnomalyReport:
        if not records:
            raise DomainError("BILL_NOT_SYNCED", "该账期尚未同步账单，请先执行 make sync")
        start = period.bounds().start

        baseline: dict[str, dict[date, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
        current: dict[str, dict[date, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
        for record in records:
            key = _key_for(record.product_code, record.instance_id, record.tags or {}, dimension)
            bucket = baseline if record.bill_date < start else current
            bucket[key][record.bill_date] += record.cost

        findings: list[AnomalyFinding] = []
        for key, days in current.items():
            baseline_days = baseline.get(key) or {}
            if not baseline_days:
                continue  # 无基线（新资源）不参与判定
            expected = _daily_average(baseline_days)
            actual = _daily_average(days)
            baseline_values = [float(value) for value in baseline_days.values()]
            stdev = statistics.pstdev(baseline_values) if len(baseline_values) > 1 else 0.0
            if stdev > 0:
                sigma = (actual - expected) / stdev
            else:
                sigma = 0.0 if actual == expected else 999.0
            if abs(sigma) < threshold_sigma:
                continue
            delta_pct = ((actual - expected) / expected * 100) if expected else 0.0
            findings.append(
                AnomalyFinding(
                    key=key,
                    expected=Money.of(expected),
                    actual=Money.of(actual),
                    delta_pct=Decimal(str(delta_pct)),
                    sigma=Decimal(str(sigma)),
                )
            )

        findings.sort(key=lambda finding: abs(finding.sigma), reverse=True)
        return AnomalyReport(period=period, dimension=dimension, findings=tuple(findings))


class RecommendationPlanner:
    """把发现项映射为去重后的优化动作，只做规则匹配与叙述组装。"""

    @staticmethod
    def plan(period: str, findings: Sequence[RecommendationFinding]) -> RecommendationPlan:
        actions: list[RecommendationAction] = []
        seen: set[str] = set()
        for finding in findings:
            title, effort, default_impact = _resolve_kind(finding.kind)
            if title in seen:
                continue
            seen.add(title)
            actions.append(
                RecommendationAction(
                    title=title,
                    impact=finding.impact_hint or default_impact,
                    effort=effort,
                    evidence_ref=finding.evidence_ref,
                    risk_level=finding.risk_level,
                    doc_id=finding.doc_id,
                    impact_amount=finding.impact_amount,
                )
            )
        return RecommendationPlan(period=period, actions=tuple(actions))
