"""账期与日期区间值对象：左闭右开 [start, end)。"""

from datetime import date

import pytest

from finops.domain.shared.period import DateRange, Period, parse_period, previous_month


class TestPeriod:
    def test_parse_and_label_roundtrip(self):
        p = Period.parse("2026-12")
        assert (p.year, p.month) == (2026, 12)
        assert p.label == "2026-12"

    def test_parse_zero_pads_input(self):
        assert Period.parse("2026-1").label == "2026-01"

    def test_bounds_are_half_open(self):
        window = Period.parse("2026-02").bounds()
        assert window.start == date(2026, 2, 1)
        assert window.end == date(2026, 3, 1)
        assert window.days() == 28

    def test_december_rolls_into_next_year(self):
        window = Period.parse("2026-12").bounds()
        assert window.end == date(2027, 1, 1)

    def test_previous_crosses_year_boundary(self):
        assert Period.parse("2026-01").previous().label == "2025-12"
        assert Period.parse("2026-03").previous().label == "2026-02"

    @pytest.mark.parametrize("text", ["2026-13", "2026-00", "bad", "2026"])
    def test_invalid_period_raises(self, text):
        with pytest.raises(ValueError):
            Period.parse(text)

    def test_rejects_month_out_of_range(self):
        with pytest.raises(ValueError):
            Period(2026, 13)


class TestDateRange:
    def test_closed_boundary_converted_to_half_open(self):
        r = DateRange.closed(date(2026, 12, 1), date(2026, 12, 31))
        assert r.end == date(2027, 1, 1)

    def test_contains_excludes_end(self):
        r = DateRange(date(2026, 12, 1), date(2026, 12, 2))
        assert r.contains(date(2026, 12, 1))
        assert not r.contains(date(2026, 12, 2))

    def test_start_after_end_raises(self):
        with pytest.raises(ValueError):
            DateRange(date(2026, 12, 5), date(2026, 12, 1))

    def test_iter_days(self):
        r = DateRange(date(2026, 12, 1), date(2026, 12, 4))
        assert list(r.iter_days()) == [date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)]


def test_parse_period_returns_open_window():
    start, end = parse_period("2026-12")
    assert (start, end) == (date(2026, 12, 1), date(2027, 1, 1))


def test_previous_month_uses_anchor():
    assert previous_month(date(2026, 1, 15)) == "2025-12"
