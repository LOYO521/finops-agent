"""预算领域服务：参数校验、消耗率与告警级别判定，纯计算、零 IO。"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal

from finops.domain.budget.model import (
    BUDGET_SCOPE_TYPES,
    LEVEL_LABELS,
    SCOPE_TYPE_LABELS,
    BudgetRecord,
)
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money, quantize_cent

_HUNDRED = Decimal("100")
_ZERO = Decimal("0")


class BudgetRules:
    """预算参数校验与阈值计算（应用层与领域层共用）。"""

    @staticmethod
    def validate_scope_type(scope_type: str) -> str:
        normalized = (scope_type or "").strip().lower()
        if normalized not in BUDGET_SCOPE_TYPES:
            raise DomainError(
                "VALIDATION_ERROR",
                f"不支持的预算范围类型: {scope_type}，"
                f"可选：{'/'.join(BUDGET_SCOPE_TYPES)}",
            )
        return normalized

    @staticmethod
    def validate_scope_value(scope_value: str) -> str:
        cleaned = (scope_value or "").strip()
        if not cleaned:
            raise DomainError("VALIDATION_ERROR", "预算范围值不能为空")
        return cleaned

    @staticmethod
    def validate_amount(amount: Money) -> Money:
        if amount.amount <= _ZERO:
            raise DomainError("INVALID_RANGE", "预算金额必须大于 0")
        return amount

    @staticmethod
    def validate_thresholds(thresholds: Sequence[int]) -> tuple[int, ...]:
        if not thresholds:
            raise DomainError("INVALID_RANGE", "预算阈值不能为空")
        cleaned: list[int] = []
        previous: int | None = None
        for item in thresholds:
            if isinstance(item, bool) or not isinstance(item, int):
                raise DomainError("INVALID_RANGE", "预算阈值必须为 1..100 的整数")
            if item < 1 or item > 100:
                raise DomainError("INVALID_RANGE", "预算阈值必须为 1..100 的整数")
            if previous is not None and item <= previous:
                raise DomainError("INVALID_RANGE", "预算阈值必须严格升序")
            cleaned.append(item)
            previous = item
        return tuple(cleaned)

    @staticmethod
    def usage_pct(spent: Money, amount: Money) -> Decimal:
        if amount.amount <= _ZERO:
            return quantize_cent(_ZERO)
        return quantize_cent(spent.amount / amount.amount * _HUNDRED)

    @staticmethod
    def highest_threshold(usage_pct: Decimal, thresholds: Sequence[int]) -> int | None:
        reached = [int(item) for item in thresholds if usage_pct >= Decimal(int(item))]
        return max(reached) if reached else None

    @staticmethod
    def level_for(threshold_pct: int) -> str:
        if threshold_pct >= 100:
            return "exceeded"
        if threshold_pct >= 80:
            return "critical"
        return "warning"

    @staticmethod
    def alert_message(
        budget: BudgetRecord, spent: Money, usage_pct: Decimal, level: str
    ) -> str:
        scope_label = SCOPE_TYPE_LABELS.get(budget.scope_type, budget.scope_type)
        level_label = LEVEL_LABELS.get(level, level)
        owner = budget.owner.strip()
        owner_part = f" @{owner}" if owner else ""
        return (
            f"【预算告警】{scope_label} {budget.scope_value} {budget.period} "
            f"预算使用率 {quantize_cent(usage_pct)}%（{level_label}），"
            f"已支出 {spent.render()} 元 / 预算 {budget.amount.render()} 元{owner_part}"
        )


__all__ = ["BudgetRules"]
