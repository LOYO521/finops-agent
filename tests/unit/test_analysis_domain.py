"""分析领域单测：sigma 异常检测口径与建议映射规则。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from finops.domain.analysis.model import RecommendationFinding
from finops.domain.analysis.services import AnomalyDetector, RecommendationPlanner
from finops.domain.billing.model import BillRecord
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import percent
from finops.domain.shared.period import Period

_PERIOD = Period.parse("2026-11")


def _bill(
    day: date, product: str, cost: str, instance: str | None = None, **tags: str
) -> BillRecord:
    return BillRecord(
        bill_date=day,
        product_code=product,
        cost=Decimal(cost),
        instance_id=instance,
        tags=tags,
    )


def _baseline(day: int, product: str, cost: str) -> BillRecord:
    return _bill(date(2026, 10, day), product, cost)


def test_empty_records_raise_bill_not_synced() -> None:
    with pytest.raises(DomainError) as excinfo:
        AnomalyDetector.detect(_PERIOD, [])
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.message == "该账期尚未同步账单，请先执行 make sync"


def test_sigma_detects_spike_against_varied_baseline() -> None:
    records = [
        _baseline(10, "ecs", "8"),
        _baseline(11, "ecs", "10"),
        _baseline(12, "ecs", "12"),
        _bill(date(2026, 11, 5), "ecs", "20"),
        _bill(date(2026, 11, 6), "ecs", "20"),
    ]
    report = AnomalyDetector.detect(_PERIOD, records)
    assert report.period.label == "2026-11"
    assert report.dimension == "product"
    (finding,) = report.findings
    assert finding.key == "ecs"
    assert finding.expected.render() == "10.00"
    assert finding.actual.render() == "20.00"
    assert finding.delta_pct == Decimal("100")
    assert f"{finding.sigma:.2f}" == "6.12"


def test_zero_stdev_with_change_reports_999_sigma() -> None:
    records = [
        _baseline(10, "ecs", "10"),
        _baseline(11, "ecs", "10"),
        _bill(date(2026, 11, 5), "ecs", "20"),
    ]
    report = AnomalyDetector.detect(_PERIOD, records)
    (finding,) = report.findings
    assert f"{finding.sigma:.2f}" == "999.00"


def test_below_threshold_not_reported() -> None:
    records = [
        _baseline(10, "ecs", "8"),
        _baseline(11, "ecs", "10"),
        _baseline(12, "ecs", "12"),
        _bill(date(2026, 11, 5), "ecs", "11"),
    ]
    assert AnomalyDetector.detect(_PERIOD, records).findings == ()


def test_new_keys_without_baseline_are_skipped() -> None:
    records = [
        _baseline(10, "ecs", "10"),
        _baseline(11, "ecs", "10"),
        _baseline(12, "rds", "50"),  # 仅基线出现的键不应上报
        _bill(date(2026, 11, 5), "oss", "99"),  # 仅当前出现的键无基线，跳过
    ]
    assert AnomalyDetector.detect(_PERIOD, records).findings == ()


def test_threshold_override_can_surface_small_deviation() -> None:
    records = [
        _baseline(10, "ecs", "8"),
        _baseline(11, "ecs", "10"),
        _baseline(12, "ecs", "12"),
        _bill(date(2026, 11, 5), "ecs", "11"),
    ]
    report = AnomalyDetector.detect(_PERIOD, records, threshold_sigma=0.5)
    (finding,) = report.findings
    assert percent(finding.delta_pct) == "10.0"


def test_instance_dimension_keys() -> None:
    records = [
        _baseline(10, "ecs", "10"),
        _baseline(11, "ecs", "10"),
        _bill(date(2026, 11, 5), "ecs", "30", instance="i-1"),
        _bill(date(2026, 11, 6), "ecs", "30"),
    ]
    report = AnomalyDetector.detect(_PERIOD, records, "instance")
    keys = {finding.key for finding in report.findings}
    # 账单明细粒度下 i-1 无基线被跳过，(account) 以 999σ 上报
    assert keys == {"(account)"}


def test_tag_dimension_keys_and_untagged() -> None:
    records = [
        _bill(date(2026, 10, 10), "ecs", "10", env="prod", team="core"),
        _bill(date(2026, 10, 11), "ecs", "10", env="prod", team="core"),
        _bill(date(2026, 11, 5), "ecs", "40", env="prod", team="core"),
        _bill(date(2026, 11, 5), "ecs", "40"),
    ]
    report = AnomalyDetector.detect(_PERIOD, records, "tag")
    assert [finding.key for finding in report.findings] == ["env=prod,team=core"]


def test_invalid_dimension_raises_domain_error() -> None:
    records = [_bill(date(2026, 11, 5), "ecs", "10")]
    with pytest.raises(DomainError) as excinfo:
        AnomalyDetector.detect(_PERIOD, records, "owner")
    assert excinfo.value.code == "INVALID_DIMENSION"
    assert excinfo.value.message == "不支持的维度: owner"


def test_findings_sorted_by_absolute_sigma() -> None:
    records = [
        _baseline(10, "ecs", "8"),
        _baseline(11, "ecs", "10"),
        _baseline(12, "ecs", "12"),
        _bill(date(2026, 11, 5), "ecs", "20"),
        _baseline(10, "oss", "5"),
        _baseline(11, "oss", "5"),
        _bill(date(2026, 11, 5), "oss", "50"),
    ]
    findings = AnomalyDetector.detect(_PERIOD, records).findings
    assert [finding.key for finding in findings] == ["oss", "ecs"]


def test_recommendation_planner_maps_kinds_and_dedups() -> None:
    findings = [
        RecommendationFinding(kind="idle", summary="i-1 闲置", evidence_ref="idle_detection:i-1"),
        RecommendationFinding(
            kind="anomaly", summary="ecs 异常", evidence_ref="detect_anomaly:ecs"
        ),
        RecommendationFinding(kind="idle", summary="i-2 闲置", evidence_ref="idle_detection:i-2"),
        RecommendationFinding(kind="unknown", summary="其它", evidence_ref="x:1"),
    ]
    plan = RecommendationPlanner.plan("2026-11", findings)
    assert plan.period == "2026-11"
    assert [(action.title, action.effort, action.evidence_ref) for action in plan.actions] == [
        ("释放或降配闲置资源", "低", "idle_detection:i-1"),
        ("复核异常成本来源并止损", "中", "detect_anomaly:ecs"),
        ("复核该项并制定整改计划", "中", "x:1"),
    ]


def test_recommendation_impact_hint_overrides_default() -> None:
    findings = [
        RecommendationFinding(
            kind="tag_coverage",
            summary="未分配 30 元",
            evidence_ref="allocate_cost:department",
            impact_hint="覆盖后可回收 30 元",
        )
    ]
    (action,) = RecommendationPlanner.plan("2026-11", findings).actions
    assert action.impact == "覆盖后可回收 30 元"
    assert action.title == "补齐缺失标签并重算分账"
