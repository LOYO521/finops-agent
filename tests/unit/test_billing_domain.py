"""domain/billing 纯内存单测：值对象语义、领域服务、聚合不变式（零 IO）。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from finops.domain.billing.model import CostSummary, ProductShare
from finops.domain.billing.product_names import product_display_name
from finops.domain.billing.services import CostSummaryCalculator, TrendBuilder
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money, Share, money, share_of
from finops.domain.shared.period import DateRange, Period, iter_days


class TestMoney:
    def test_render_half_up(self) -> None:
        assert Money.of("1.005").render() == "1.01"
        assert money("2") == "2.00"
        assert money(None) == "0.00"

    def test_arithmetic(self) -> None:
        assert (Money.of("1.10") + Money.of("2.20")).amount == Decimal("3.30")
        assert (Money.of("5") - Money.of("1.5")).render() == "3.50"
        assert (-Money.of("2")).render() == "-2.00"

    def test_share_zero_total(self) -> None:
        assert Share.of(Decimal("5"), Decimal("0")).pct == Decimal("0")
        assert share_of(Decimal("25"), Decimal("200")) == Decimal("12.50")


class TestPeriod:
    def test_parse_label_bounds(self) -> None:
        period = Period.parse("2026-11")
        assert period.label == "2026-11"
        window = period.bounds()
        assert (window.start, window.end) == (date(2026, 11, 1), date(2026, 12, 1))

    def test_december_cross_year(self) -> None:
        assert Period.parse("2026-12").bounds().end == date(2027, 1, 1)
        assert Period.parse("2026-01").previous().label == "2025-12"
        assert Period.parse("2026-12").previous().label == "2026-11"

    @pytest.mark.parametrize("bad", ["2026-13", "2026/11", "202611", "", None])
    def test_parse_invalid(self, bad: object) -> None:
        with pytest.raises(ValueError, match="应为 YYYY-MM"):
            Period.parse(bad)  # type: ignore[arg-type]


class TestDateRange:
    def test_closed_converts_to_half_open(self) -> None:
        window = DateRange.closed(date(2026, 11, 1), date(2026, 11, 30))
        assert window.end == date(2026, 12, 1)
        assert window.contains(date(2026, 11, 30))
        assert not window.contains(date(2026, 12, 1))

    def test_iter_days_right_open(self) -> None:
        window = DateRange(date(2026, 11, 29), date(2026, 12, 1))
        assert list(iter_days(window.start, window.end)) == [
            date(2026, 11, 29),
            date(2026, 11, 30),
        ]
        assert window.days() == 2

    def test_reversed_range_rejected(self) -> None:
        with pytest.raises(ValueError, match="start 不能晚于 end"):
            DateRange(date(2026, 12, 1), date(2026, 11, 1))


class TestProductDisplayName:
    def test_prefers_cloud_name(self) -> None:
        assert product_display_name("ecs", "云端自定义名") == "云端自定义名"

    def test_falls_back_to_catalog(self) -> None:
        assert product_display_name("agentteams") == "智能体构建和治理平台 AgentCore"
        assert product_display_name("bailian") == "大模型服务平台百炼"
        assert product_display_name("ecs", "  ") == "云服务器 ECS"

    def test_unknown_code_returns_code(self) -> None:
        assert product_display_name("brand-new-product") == "brand-new-product"
        assert product_display_name("") == "未知产品"


class TestCostSummaryCalculator:
    def test_calculate_with_shares(self) -> None:
        summary = CostSummaryCalculator.calculate(
            Period.parse("2026-11"),
            [
                ("oss", "", Money.of("30")),
                ("ecs", "云端自定义名", Money.of("70")),
            ],
        )
        assert summary.total.render() == "100.00"
        assert [item.share.pct for item in summary.by_product] == [
            Decimal("30.00"),
            Decimal("70.00"),
        ]
        assert [item.product_name for item in summary.by_product] == [
            "对象存储",
            "云端自定义名",
        ]
        assert [item.product_category for item in summary.by_product] == ["存储", "计算"]
        assert summary.top_product() is not None
        assert summary.top_product().product_code == "oss"

    def test_empty_raises_not_synced(self) -> None:
        with pytest.raises(DomainError) as excinfo:
            CostSummaryCalculator.calculate(Period.parse("2026-11"), [])
        assert excinfo.value.code == "BILL_NOT_SYNCED"

    def test_invariant_rejects_mismatch(self) -> None:
        with pytest.raises(DomainError) as excinfo:
            CostSummary(
                period=Period.parse("2026-11"),
                total=Money.of("10"),
                by_product=(
                    ProductShare(
                        product_code="ecs",
                        cost=Money.of("9"),
                        share=Share.of(Decimal("9"), Decimal("10")),
                    ),
                ),
            )
        assert excinfo.value.code == "SUMMARY_INVARIANT"


class TestTrendBuilder:
    def test_zero_fill(self) -> None:
        window = DateRange.closed(date(2026, 11, 28), date(2026, 11, 30))
        series = TrendBuilder.build(window, {date(2026, 11, 29): Money.of("8")})
        assert [point.date for point in series.points] == [
            date(2026, 11, 28),
            date(2026, 11, 29),
            date(2026, 11, 30),
        ]
        assert [point.cost.render() for point in series.points] == ["0.00", "8.00", "0.00"]

    def test_empty_raises_not_synced(self) -> None:
        window = DateRange.closed(date(2026, 11, 29), date(2026, 11, 30))
        with pytest.raises(DomainError) as excinfo:
            TrendBuilder.build(window, {})
        assert excinfo.value.code == "BILL_NOT_SYNCED"
