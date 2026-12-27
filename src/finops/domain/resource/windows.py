"""资源新增时间窗口与回看窗口。

命名窗口统一为 DateRange（左闭右开）：
- today      [今天, 明天)
- this_week  [本周一, 明天) —— 截至今天，未来的日期不产生资源
- this_month [本月 1 日, 明天)
- last_month 上一个自然月整月

lookback_window(days, as_of) 为优化规则阈值判定提供「最近 N 天（含扫描日）」
的确定性窗口，日期计算不依赖运行日星期几。
"""

from __future__ import annotations

from datetime import date, timedelta

from finops.domain.shared.period import DateRange, Period

WINDOW_KINDS = ("today", "this_week", "this_month", "last_month")


def named_window(kind: str, today: date | None = None) -> DateRange:
    """把命名窗口解析为日期区间；未知窗口抛 ValueError（应用层翻译为 422）。"""
    anchor = today or date.today()
    if kind == "today":
        return DateRange(anchor, anchor + timedelta(days=1))
    if kind == "this_week":
        monday = anchor - timedelta(days=anchor.weekday())
        return DateRange(monday, anchor + timedelta(days=1))
    if kind == "this_month":
        return DateRange(date(anchor.year, anchor.month, 1), anchor + timedelta(days=1))
    if kind == "last_month":
        return Period(anchor.year, anchor.month).previous().bounds()
    raise ValueError(f"不支持的窗口 {kind!r}，可选：{', '.join(WINDOW_KINDS)}")


def lookback_window(days: int, as_of: date | None = None) -> DateRange:
    """最近 N 天判定窗口 [as_of-(N-1), as_of+1)（含扫描日，左闭右开）。

    days <= 0 表示即时规则，返回空区间 [as_of+1, as_of+1)。
    """
    anchor = as_of or date.today()
    if days <= 0:
        empty_at = anchor + timedelta(days=1)
        return DateRange(empty_at, empty_at)
    return DateRange(anchor - timedelta(days=days - 1), anchor + timedelta(days=1))


__all__ = ["WINDOW_KINDS", "lookback_window", "named_window"]
