"""资源新增窗口单测：今天/本周/本月/上月的边界与非法值。"""

from __future__ import annotations

from datetime import date

import pytest

from finops.domain.resource.windows import named_window


def test_today_window() -> None:
    span = named_window("today", date(2026, 12, 16))
    assert span.start == date(2026, 12, 16)
    assert span.end == date(2026, 12, 17)


def test_this_week_starts_on_monday() -> None:
    # 2026-12-16 为周三，本周一 = 12-14；右端截至明天（未来不产生资源）
    span = named_window("this_week", date(2026, 12, 16))
    assert span.start == date(2026, 12, 14)
    assert span.end == date(2026, 12, 17)


def test_this_month_window() -> None:
    span = named_window("this_month", date(2026, 12, 16))
    assert span.start == date(2026, 12, 1)
    assert span.end == date(2026, 12, 17)


def test_last_month_window() -> None:
    span = named_window("last_month", date(2026, 12, 16))
    assert span.start == date(2026, 11, 1)
    assert span.end == date(2026, 12, 1)


def test_last_month_across_year_boundary() -> None:
    span = named_window("last_month", date(2026, 1, 15))
    assert span.start == date(2025, 12, 1)
    assert span.end == date(2026, 1, 1)


def test_unknown_window_rejected() -> None:
    with pytest.raises(ValueError):
        named_window("this_year", date(2026, 12, 16))
