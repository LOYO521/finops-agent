"""日粒度成本异常检测单测：日环比与 3σ 边界、定位与排序、错误路径。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from finops.domain.analysis.daily_anomaly import DailyAnomalyDetector
from finops.domain.billing.model import BillRecord
from finops.domain.shared.errors import DomainError
from finops.domain.shared.period import Period

NOV = Period(2026, 11)


def _bill(
    day: date,
    cost: str,
    *,
    product: str = "ecs",
    instance: str | None = "i-1",
    product_name: str | None = None,
) -> BillRecord:
    return BillRecord(
        bill_date=day,
        product_code=product,
        cost=Decimal(cost),
        instance_id=instance,
        product_name=product_name,
    )


def test_mom_and_sigma_both_trigger_with_evidence_text() -> None:
    records = [
        _bill(date(2026, 11, 1), "10"),
        _bill(date(2026, 11, 2), "10"),
        _bill(date(2026, 11, 3), "10"),
        _bill(date(2026, 11, 4), "20"),
        _bill(date(2026, 11, 5), "10"),
    ]
    report = DailyAnomalyDetector.detect(NOV, records)

    assert report.period == NOV
    assert report.dimension == "product"
    assert report.mom_threshold_pct == Decimal("30")
    assert report.sigma_threshold == Decimal("3")
    (finding,) = report.findings
    assert finding.date == date(2026, 11, 4)
    assert finding.key == "ecs"
    assert finding.product_code == "ecs"
    assert finding.product_name == "云服务器 ECS"
    assert finding.instance_id == "i-1"
    assert finding.expected.render() == "10.00"
    assert finding.actual.render() == "20.00"
    assert finding.baseline_avg.render() == "10.00"
    assert finding.prev_day_cost.render() == "10.00"
    assert finding.delta_pct == Decimal("100")
    assert finding.sigma > Decimal("100")
    assert finding.triggers == ("mom", "sigma")
    assert "日环比上涨 100.0%（阈值 30%）" in finding.reason
    assert "超出近 30 天基线 999.00σ（阈值 3σ，基线均值 10.00）" in finding.reason


def test_mom_only_boundary_is_strict_greater_than_threshold() -> None:
    at_limit = [
        _bill(date(2026, 11, 1), "10"),
        _bill(date(2026, 11, 2), "13"),
    ]
    report = DailyAnomalyDetector.detect(
        NOV, at_limit, mom_threshold_pct=Decimal("30"), sigma_threshold=Decimal("1000")
    )
    assert report.findings == ()

    above = [
        _bill(date(2026, 11, 1), "10"),
        _bill(date(2026, 11, 2), "13.01"),
    ]
    report = DailyAnomalyDetector.detect(
        NOV, above, mom_threshold_pct=Decimal("30"), sigma_threshold=Decimal("1000")
    )
    (finding,) = report.findings
    assert finding.triggers == ("mom",)
    assert finding.delta_pct == Decimal("30.1")
    assert finding.reason == "日环比上涨 30.1%（阈值 30%）"
    assert "σ" not in finding.reason


def test_sigma_only_boundary_uses_population_stdev() -> None:
    # 11-01:20 / 11-02:10 → 11-03 基线 [20,10] 均值 15，总体标准差 5
    base = [
        _bill(date(2026, 11, 1), "20"),
        _bill(date(2026, 11, 2), "10"),
    ]
    at_limit = [*base, _bill(date(2026, 11, 3), "30")]
    report = DailyAnomalyDetector.detect(
        NOV, at_limit, mom_threshold_pct=Decimal("500"), sigma_threshold=Decimal("3")
    )
    assert report.findings == ()

    above = [*base, _bill(date(2026, 11, 3), "30.5")]
    report = DailyAnomalyDetector.detect(
        NOV, above, mom_threshold_pct=Decimal("500"), sigma_threshold=Decimal("3")
    )
    (finding,) = report.findings
    assert finding.triggers == ("sigma",)
    assert finding.sigma == Decimal("3.1")
    assert finding.delta_pct == Decimal("205.0")
    assert finding.expected.render() == "15.00"
    assert finding.prev_day_cost.render() == "10.00"
    assert finding.reason == "超出近 30 天基线 3.10σ（阈值 3σ，基线均值 15.00）"


def test_missing_previous_day_yields_none_delta_pct() -> None:
    records = [
        _bill(date(2026, 11, 1), "10"),
        _bill(date(2026, 11, 2), "20"),
        _bill(date(2026, 11, 4), "20"),
    ]
    report = DailyAnomalyDetector.detect(
        NOV, records, mom_threshold_pct=Decimal("999"), sigma_threshold=Decimal("0.5")
    )
    target = next(item for item in report.findings if item.date == date(2026, 11, 4))
    assert target.delta_pct is None
    assert target.prev_day_cost.render() == "0.00"
    assert "sigma" in target.triggers
    assert "mom" not in target.triggers
    assert "日环比" not in target.reason


def test_cloud_product_name_takes_priority() -> None:
    records = [
        _bill(
            date(2026, 11, 1),
            "10",
            product="agentteams",
            instance="inst-1",
            product_name="智能体构建和治理平台 AgentCore",
        ),
        _bill(
            date(2026, 11, 2),
            "20",
            product="agentteams",
            instance="inst-1",
            product_name="智能体构建和治理平台 AgentCore",
        ),
    ]
    report = DailyAnomalyDetector.detect(NOV, records)
    (finding,) = report.findings
    assert finding.product_code == "agentteams"
    assert finding.product_name == "智能体构建和治理平台 AgentCore"


def test_product_dimension_locates_dominant_instance() -> None:
    records = [
        _bill(date(2026, 11, 1), "10", instance="i-1"),
        _bill(date(2026, 11, 1), "5", product="rds", instance="rm-1"),
        _bill(date(2026, 11, 2), "10", instance="i-1"),
        _bill(date(2026, 11, 2), "5", instance="i-2"),
        _bill(date(2026, 11, 2), "5", product="rds", instance="rm-1"),
        _bill(date(2026, 11, 3), "15", instance="i-1"),
        _bill(date(2026, 11, 3), "10", instance="i-2"),
        _bill(date(2026, 11, 3), "5", product="rds", instance="rm-1"),
    ]
    report = DailyAnomalyDetector.detect(NOV, records, dimension="product")
    target = next(
        item
        for item in report.findings
        if item.date == date(2026, 11, 3) and item.key == "ecs"
    )
    assert target.product_code == "ecs"
    assert target.instance_id == "i-1"
    assert all(item.key != "rds" for item in report.findings)


def test_instance_dimension_and_account_level_key() -> None:
    records = [
        _bill(date(2026, 11, 1), "10", instance="i-1"),
        _bill(date(2026, 11, 1), "10", instance=None),
        _bill(date(2026, 11, 2), "20", instance="i-1"),
        _bill(date(2026, 11, 2), "20", instance=None),
    ]
    report = DailyAnomalyDetector.detect(NOV, records, dimension="instance")
    assert report.dimension == "instance"
    by_key = {finding.key: finding for finding in report.findings}
    assert set(by_key) == {"i-1", "(account)"}
    assert by_key["i-1"].instance_id == "i-1"
    assert by_key["i-1"].product_code == "ecs"
    assert by_key["(account)"].instance_id is None


def test_same_day_findings_sorted_by_sigma_desc_then_key() -> None:
    records = [
        _bill(date(2026, 11, 1), "10", product="rds", instance="rm-1"),
        _bill(date(2026, 11, 1), "10", product="ecs", instance="i-1"),
        _bill(date(2026, 11, 2), "20", product="rds", instance="rm-1"),
        _bill(date(2026, 11, 2), "20", product="ecs", instance="i-1"),
    ]
    report = DailyAnomalyDetector.detect(NOV, records)
    assert [(item.date, item.key) for item in report.findings] == [
        (date(2026, 11, 2), "ecs"),
        (date(2026, 11, 2), "rds"),
    ]


def test_missing_period_bills_raise_bill_not_synced() -> None:
    with pytest.raises(DomainError) as excinfo:
        DailyAnomalyDetector.detect(NOV, [_bill(date(2026, 10, 31), "10")])
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.message == "该账期尚未同步账单，请先执行 make sync"


def test_unsupported_dimension_raises_invalid_dimension() -> None:
    records = [_bill(date(2026, 11, 1), "10")]
    with pytest.raises(DomainError) as excinfo:
        DailyAnomalyDetector.detect(NOV, records, dimension="tag")
    assert excinfo.value.code == "INVALID_DIMENSION"
    assert excinfo.value.message == "不支持的维度: tag"
