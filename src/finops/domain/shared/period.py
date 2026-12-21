"""账期与日期区间值对象：全项目唯一的时间区间语义（左闭右开 [start, end)）。"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date, timedelta


def _period_error(text: str) -> ValueError:
    return ValueError(f"非法账期 {text!r}，应为 YYYY-MM")


@dataclass(frozen=True, order=True)
class DateRange:
    """左闭右开区间 [start, end)。闭区间语义只在 API 边界通过 closed() 转换。"""

    start: date
    end: date

    def __post_init__(self) -> None:
        if self.start > self.end:
            raise ValueError("start 不能晚于 end")

    @classmethod
    def closed(cls, start: date, end_inclusive: date) -> DateRange:
        """由 API 契约的"含首含尾"语义构造右开区间。"""
        return cls(start, end_inclusive + timedelta(days=1))

    def contains(self, day: date) -> bool:
        return self.start <= day < self.end

    def iter_days(self) -> Iterator[date]:
        cursor = self.start
        while cursor < self.end:
            yield cursor
            cursor += timedelta(days=1)

    def days(self) -> int:
        return (self.end - self.start).days

    def extend_days(self, days: int) -> DateRange:
        return DateRange(self.start, self.end + timedelta(days=days))


@dataclass(frozen=True, order=True)
class Period:
    """账期（年月）值对象。对外表现为 "YYYY-MM"，对内提供唯一区间表示。"""

    year: int
    month: int

    def __post_init__(self) -> None:
        if not 1 <= self.month <= 12:
            raise _period_error(f"{self.year:04d}-{self.month}")

    @classmethod
    def parse(cls, text: str) -> Period:
        try:
            year_str, month_str = text.strip().split("-")
            year, month = int(year_str), int(month_str)
        except (AttributeError, ValueError) as exc:
            raise _period_error(text) from exc
        if not 1 <= month <= 12:
            raise _period_error(text)
        return cls(year, month)

    @property
    def label(self) -> str:
        return f"{self.year:04d}-{self.month:02d}"

    def bounds(self) -> DateRange:
        start = date(self.year, self.month, 1)
        end = date(self.year + 1, 1, 1) if self.month == 12 else date(self.year, self.month + 1, 1)
        return DateRange(start, end)

    def previous(self) -> Period:
        if self.month == 1:
            return Period(self.year - 1, 12)
        return Period(self.year, self.month - 1)


# ---- 兼容旧自由函数（core/periods 的既有调用方在 step 2 迁移后仅保留值对象） ----


def parse_period(period: str) -> tuple[date, date]:
    """将 "YYYY-MM" 解析为右开区间 [start, end)。"""
    window = Period.parse(period).bounds()
    return window.start, window.end


def previous_month(today: date | None = None) -> str:
    anchor = today or date.today()
    return Period(anchor.year, anchor.month).previous().label


def iter_days(start: date, end: date) -> Iterator[date]:
    return DateRange(start, end).iter_days()
