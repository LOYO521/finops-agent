"""AnalysisService 假端口单测：基线窗口、错误码与文案口径。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal

import pytest

from finops.application.analysis_service import AnalysisService
from finops.core.errors import AppError
from finops.domain.analysis.model import RecommendationFinding
from finops.domain.billing.model import BillRecord
from finops.domain.enums import AnomalyDimension
from finops.domain.shared.money import Money
from finops.domain.shared.period import DateRange, Period


class InMemoryBillingRepository:
    """BillingRepositoryPort 的内存实现（记录查询窗口便于断言基线换算）。"""

    def __init__(self, records: Sequence[BillRecord] = ()) -> None:
        self.records = list(records)
        self.windows: list[DateRange] = []

    def fetch_range(
        self, window: DateRange, product_code: str | None = None
    ) -> Sequence[BillRecord]:
        self.windows.append(window)
        return [
            row
            for row in self.records
            if window.contains(row.bill_date)
            and (product_code is None or row.product_code == product_code)
        ]

    def has_data(self, period: Period) -> bool:  # pragma: no cover - 本文件不使用
        raise AssertionError("has_data 不应被分析用例调用")

    def total(self, period: Period) -> Money:  # pragma: no cover
        raise AssertionError("total 不应被分析用例调用")

    def sum_by_product(
        self, period: Period
    ) -> Sequence[tuple[str, str, Money]]:  # pragma: no cover
        raise AssertionError("sum_by_product 不应被分析用例调用")

    def daily_trend(self, window: DateRange) -> Mapping[date, Money]:  # pragma: no cover
        raise AssertionError("daily_trend 不应被分析用例调用")

    def top_instances(
        self, period: Period, limit: int, descending: bool
    ) -> Sequence[tuple[str, str, str, Money]]:  # pragma: no cover
        raise AssertionError("top_instances 不应被分析用例调用")

    def upsert_many(self, records: Sequence[BillRecord]) -> int:  # pragma: no cover
        raise AssertionError("upsert_many 不应被分析用例调用")


def _bill(day: date, product: str, cost: str) -> BillRecord:
    return BillRecord(bill_date=day, product_code=product, cost=Decimal(cost))


def _repository() -> InMemoryBillingRepository:
    return InMemoryBillingRepository(
        [
            _bill(date(2026, 10, 10), "ecs", "8"),
            _bill(date(2026, 10, 11), "ecs", "10"),
            _bill(date(2026, 10, 12), "ecs", "12"),
            _bill(date(2026, 11, 5), "ecs", "20"),
            _bill(date(2026, 11, 6), "ecs", "20"),
        ]
    )


def test_fetch_window_covers_30_day_baseline() -> None:
    repository = _repository()
    AnalysisService(repository).detect_anomalies("2026-11")
    assert repository.windows == [DateRange(date(2026, 10, 2), date(2026, 12, 1))]


def test_detect_returns_findings_and_keeps_dimension_default() -> None:
    report = AnalysisService(_repository()).detect_anomalies("2026-11")
    assert report.dimension == AnomalyDimension.PRODUCT.value
    (finding,) = report.findings
    assert finding.key == "ecs"
    assert finding.expected.render() == "10.00"
    assert finding.actual.render() == "20.00"


def test_invalid_period_raises_422_with_legacy_message() -> None:
    with pytest.raises(AppError) as excinfo:
        AnalysisService(_repository()).detect_anomalies("2026-13")
    assert excinfo.value.code == "INVALID_PERIOD"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "非法账期 '2026-13'，应为 YYYY-MM"


def test_missing_bills_raise_409() -> None:
    with pytest.raises(AppError) as excinfo:
        AnalysisService(InMemoryBillingRepository()).detect_anomalies("2026-11")
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.http_status == 409
    assert excinfo.value.message == "该账期尚未同步账单，请先执行 make sync"


def test_invalid_dimension_raises_422() -> None:
    with pytest.raises(AppError) as excinfo:
        AnalysisService(_repository()).detect_anomalies("2026-11", dimension="owner")
    assert excinfo.value.code == "INVALID_DIMENSION"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "不支持的维度: owner"


def test_recommend_passthrough_keeps_period_text() -> None:
    plan = AnalysisService(InMemoryBillingRepository()).recommend(
        "2026-11",
        [RecommendationFinding(kind="idle", summary="i-1 闲置", evidence_ref="idle:i-1")],
    )
    assert plan.period == "2026-11"
    assert [action.title for action in plan.actions] == ["释放或降配闲置资源"]


def test_detect_daily_anomalies_uses_30_day_baseline_window() -> None:
    repository = _repository()
    report = AnalysisService(repository).detect_daily_anomalies("2026-11")

    assert repository.windows == [DateRange(date(2026, 10, 2), date(2026, 12, 1))]
    assert report.period.label == "2026-11"
    assert report.dimension == "product"
    assert report.mom_threshold_pct == Decimal("30")
    assert report.sigma_threshold == Decimal("3")
    (finding,) = report.findings
    assert finding.date == date(2026, 11, 5)
    assert finding.key == "ecs"
    assert finding.product_code == "ecs"
    assert finding.product_name == "云服务器 ECS"
    assert finding.instance_id is None
    assert finding.expected.render() == "10.00"
    assert finding.actual.render() == "20.00"
    assert finding.baseline_avg.render() == "10.00"
    assert finding.prev_day_cost.render() == "0.00"
    assert finding.delta_pct is None
    assert finding.triggers == ("sigma",)
    assert finding.sigma > Decimal("3")
    assert "30 天基线" in finding.reason


def test_detect_daily_anomalies_passes_custom_thresholds() -> None:
    report = AnalysisService(_repository()).detect_daily_anomalies(
        "2026-11", "product", Decimal("15"), Decimal("2.0")
    )
    assert report.mom_threshold_pct == Decimal("15")
    assert report.sigma_threshold == Decimal("2.0")
    (finding,) = report.findings
    assert finding.date == date(2026, 11, 5)
    assert finding.triggers == ("sigma",)


def test_detect_daily_anomalies_error_paths() -> None:
    with pytest.raises(AppError) as excinfo:
        AnalysisService(_repository()).detect_daily_anomalies("2026-13")
    assert excinfo.value.code == "INVALID_PERIOD"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "非法账期 '2026-13'，应为 YYYY-MM"

    with pytest.raises(AppError) as excinfo:
        AnalysisService(InMemoryBillingRepository()).detect_daily_anomalies("2026-11")
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.http_status == 409
    assert excinfo.value.message == "该账期尚未同步账单，请先执行 make sync"

    with pytest.raises(AppError) as excinfo:
        AnalysisService(_repository()).detect_daily_anomalies("2026-11", dimension="tag")
    assert excinfo.value.code == "INVALID_DIMENSION"
    assert excinfo.value.http_status == 422
    assert excinfo.value.message == "不支持的维度: tag"
