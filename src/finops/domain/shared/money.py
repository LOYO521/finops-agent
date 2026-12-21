"""金额与占比值对象：内部一律 Decimal，边界处渲染为字符串（口径见 core/money 原约定）。"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
TENTH = Decimal("0.1")
ZERO = Decimal("0")


def as_decimal(value: object) -> Decimal:
    """宽松地把外部输入收敛为 Decimal；非法值回退为 0。"""
    if value is None:
        return ZERO
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return ZERO


def quantize_cent(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Money:
    """金额值对象。

    不变式：内部始终为 Decimal；渲染出口固定两位小数（ROUND_HALF_UP），
    全项目禁止在业务层出现 float 金额。
    """

    amount: Decimal

    @classmethod
    def of(cls, value: object) -> Money:
        return cls(as_decimal(value))

    @classmethod
    def zero(cls) -> Money:
        return cls(ZERO)

    def __add__(self, other: Money) -> Money:
        return Money(self.amount + other.amount)

    def __sub__(self, other: Money) -> Money:
        return Money(self.amount - other.amount)

    def __neg__(self) -> Money:
        return Money(-self.amount)

    def render(self) -> str:
        """两位小数字符串，用于 API / skill 输出。"""
        return str(quantize_cent(self.amount))


@dataclass(frozen=True)
class Share:
    """占比值对象：单位为 0–100 的百分比（不带 % 号），避免小数/百分数语义漂移。"""

    pct: Decimal

    @classmethod
    def of(cls, part: Decimal, total: Decimal) -> Share:
        if total == ZERO:
            return cls(ZERO)
        return cls(quantize_cent(part / total * Decimal("100")))

    def render(self) -> str:
        return str(self.pct)


# ---- 兼容旧自由函数（core/money 的既有调用方在 step 2 迁移后仅保留值对象） ----


def money(value: object) -> str:
    return Money.of(value).render()


def percent(value: object) -> str:
    return str(as_decimal(value).quantize(TENTH, rounding=ROUND_HALF_UP))


def share_of(part: Decimal, total: Decimal) -> Decimal:
    return Share.of(part, total).pct
