"""预算领域规则单测：参数校验、阈值级别与告警文案。"""

from __future__ import annotations

from decimal import Decimal

import pytest

from finops.domain.budget.model import BudgetRecord
from finops.domain.budget.services import BudgetRules
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money


def _budget(**overrides: object) -> BudgetRecord:
    base: dict[str, object] = {
        "budget_id": "b-1",
        "scope_type": "cost_center",
        "scope_value": "3126",
        "period": "2026-11",
        "amount": Money.of("1000.00"),
        "owner": "alice",
    }
    base.update(overrides)
    return BudgetRecord(**base)


def test_validate_scope_type_normalizes_and_rejects_unknown() -> None:
    assert BudgetRules.validate_scope_type(" Cost_Center ") == "cost_center"
    assert BudgetRules.validate_scope_type("PROJECT") == "project"
    with pytest.raises(DomainError) as excinfo:
        BudgetRules.validate_scope_type("team")
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.message == "不支持的预算范围类型: team，可选：cost_center/project"


def test_validate_scope_value_and_amount() -> None:
    assert BudgetRules.validate_scope_value(" 3126 ") == "3126"
    with pytest.raises(DomainError) as excinfo:
        BudgetRules.validate_scope_value("   ")
    assert excinfo.value.code == "VALIDATION_ERROR"
    assert excinfo.value.message == "预算范围值不能为空"

    wrapped = DomainError("x", "y")
    assert wrapped.code == "x"
    for value in ("0", "-5"):
        with pytest.raises(DomainError) as excinfo:
            BudgetRules.validate_amount(Money.of(value))
        assert excinfo.value.code == "INVALID_RANGE"
        assert excinfo.value.message == "预算金额必须大于 0"


def test_validate_thresholds_accepts_and_rejects() -> None:
    assert BudgetRules.validate_thresholds([50, 80, 100]) == (50, 80, 100)
    assert BudgetRules.validate_thresholds((10, 20)) == (10, 20)

    cases = [
        ([], "预算阈值不能为空"),
        ([0], "预算阈值必须为 1..100 的整数"),
        ([101], "预算阈值必须为 1..100 的整数"),
        ([50.5], "预算阈值必须为 1..100 的整数"),  # type: ignore[list-item]
        ([True], "预算阈值必须为 1..100 的整数"),
        ([80, 50], "预算阈值必须严格升序"),
        ([50, 50], "预算阈值必须严格升序"),
    ]
    for thresholds, message in cases:
        with pytest.raises(DomainError) as excinfo:
            BudgetRules.validate_thresholds(thresholds)
        assert excinfo.value.code == "INVALID_RANGE"
        assert excinfo.value.message == message


def test_usage_pct_rounding_and_zero_amount() -> None:
    assert BudgetRules.usage_pct(Money.of("1"), Money.of("3")) == Decimal("33.33")
    assert BudgetRules.usage_pct(Money.of("2"), Money.of("3")) == Decimal("66.67")
    assert BudgetRules.usage_pct(Money.of("50"), Money.of("0")) == Decimal("0.00")


def test_highest_threshold_boundaries() -> None:
    thresholds = (50, 80, 100)
    assert BudgetRules.highest_threshold(Decimal("49.99"), thresholds) is None
    assert BudgetRules.highest_threshold(Decimal("50"), thresholds) == 50
    assert BudgetRules.highest_threshold(Decimal("79.99"), thresholds) == 50
    assert BudgetRules.highest_threshold(Decimal("80"), thresholds) == 80
    assert BudgetRules.highest_threshold(Decimal("99.99"), thresholds) == 80
    assert BudgetRules.highest_threshold(Decimal("100"), thresholds) == 100
    assert BudgetRules.highest_threshold(Decimal("120"), thresholds) == 100
    assert BudgetRules.highest_threshold(Decimal("95"), (50, 90)) == 90


def test_level_for_boundaries() -> None:
    assert BudgetRules.level_for(50) == "warning"
    assert BudgetRules.level_for(79) == "warning"
    assert BudgetRules.level_for(80) == "critical"
    assert BudgetRules.level_for(99) == "critical"
    assert BudgetRules.level_for(100) == "exceeded"
    assert BudgetRules.level_for(120) == "exceeded"


def test_alert_message_with_and_without_owner() -> None:
    budget = _budget()
    message = BudgetRules.alert_message(
        budget, Money.of("600"), Decimal("60"), "warning"
    )
    assert message == (
        "【预算告警】成本中心 3126 2026-11 预算使用率 60.00%（预警），"
        "已支出 600.00 元 / 预算 1000.00 元 @alice"
    )

    no_owner = BudgetRules.alert_message(
        _budget(owner="  ", scope_type="project", scope_value="p1"),
        Money.of("1200"),
        Decimal("120"),
        "exceeded",
    )
    assert no_owner == (
        "【预算告警】项目 p1 2026-11 预算使用率 120.00%（已超支），"
        "已支出 1200.00 元 / 预算 1000.00 元"
    )
    assert not no_owner.endswith(" ")
