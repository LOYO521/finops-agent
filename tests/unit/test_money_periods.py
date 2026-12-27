"""金额与账期工具的单测（AC-01.2 的日期补零逻辑依赖此处）。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from finops.domain.shared.money import money, percent, share_of
from finops.domain.shared.period import iter_days, parse_period, previous_month


def test_money_rounds_half_up_and_pads() -> None:
    assert money("1.005") == "1.01"
    assert money(Decimal("1234.5")) == "1234.50"
    assert money(None) == "0.00"


def test_percent_and_share() -> None:
    assert percent("12.34") == "12.3"
    assert share_of(Decimal("25"), Decimal("200")) == Decimal("12.50")
    assert share_of(Decimal("25"), Decimal("0")) == Decimal("0")


def test_parse_period_returns_left_closed_right_open() -> None:
    assert parse_period("2026-11") == (date(2026, 11, 1), date(2026, 12, 1))
    assert parse_period("2026-12") == (date(2026, 12, 1), date(2027, 1, 1))


def test_invalid_period_raises() -> None:
    for value in ("2026-13", "2026/11", "abc"):
        try:
            parse_period(value)
        except ValueError:
            continue
        raise AssertionError(f"{value} 应当解析失败")


def test_previous_month_cross_year() -> None:
    assert previous_month(date(2027, 1, 15)) == "2026-12"
    assert previous_month(date(2026, 12, 12)) == "2026-11"


def test_iter_days_is_exclusive_of_end() -> None:
    days = list(iter_days(date(2026, 11, 28), date(2026, 12, 1)))
    assert [day.isoformat() for day in days] == ["2026-11-28", "2026-11-29", "2026-11-30"]
