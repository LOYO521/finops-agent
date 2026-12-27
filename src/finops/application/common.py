"""应用层公共辅助：参数校验与标准错误翻译（口径与旧 services 逐字一致）。"""

from __future__ import annotations

from datetime import date

from finops.core.errors import AppError
from finops.domain.shared.period import Period


def parse_period_or_422(period: str) -> Period:
    """解析账期，非法格式转换为 422 INVALID_PERIOD。"""
    try:
        return Period.parse(period)
    except ValueError as exc:
        raise AppError("INVALID_PERIOD", f"账期格式应为 YYYY-MM，收到 {period!r}", 422) from exc


def current_period() -> Period:
    """当前自然月账期。"""
    anchor = date.today()
    return Period(anchor.year, anchor.month)


def parse_current_period_or_422(period: str | None) -> Period:
    """缺省（None/空白）取当月，否则解析并校验 YYYY-MM。"""
    if period is None or not period.strip():
        return current_period()
    return parse_period_or_422(period)


def not_synced_409(period_text: str) -> AppError:
    """账期无数据的标准 HTTP 错误（409，文案与旧实现一致）。"""
    return AppError(
        "BILL_NOT_SYNCED",
        f"账期 {period_text} 尚未同步账单，请先执行 make sync 或 make seed",
        409,
    )
