"""标签治理与分账规则领域单测（纯计算）：覆盖率、成本中心树、规则优先级与共享分摊。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from finops.domain.billing.model import BillRecord
from finops.domain.resource.model import ResourceRecord
from finops.domain.resource.tags import (
    TagPolicy,
    compute_tag_coverage,
    is_valid_tag_value,
    validate_tag_assignment,
)
from finops.domain.shared.errors import DomainError
from finops.domain.shared.period import Period
from finops.domain.tagging.governance import (
    AllocationContext,
    AllocationRule,
    AllocationRuleEvaluator,
    CostCenter,
    RuleConditions,
    SharedCostSplitter,
    SharedSplitTarget,
    compute_cost_center_level,
    ensure_deletable,
    is_shared_product,
)
from finops.domain.tagging.services import CostAllocator

_PERIOD = Period.parse("2026-11")


def _five_key_policy(threshold: int = 90) -> TagPolicy:
    return TagPolicy.parse(
        {
            "coverage_threshold": threshold,
            "required": {
                "AppCode": {},
                "AppName": {},
                "BU": {},
                "CostCenter": {},
                "Environment": {"allowed_values": ["prod", "staging", "test", "dev"]},
            },
        }
    )


def _resource(resource_id: str, tags: dict[str, str]) -> ResourceRecord:
    return ResourceRecord(
        resource_id=resource_id,
        resource_type="ecs",
        region_id="cn-hangzhou",
        status="Running",
        tags=tags,
    )


def _bill(cost: str, instance_id: str, tags: dict[str, str] | None = None) -> BillRecord:
    return BillRecord(
        bill_date=date(2026, 11, 10),
        product_code="ecs",
        instance_id=instance_id,
        cost=Decimal(cost),
        tags=dict(tags or {}),
    )


def _rule(
    rule_id: str,
    allocation_type: str,
    *,
    cost_center_id: str = "cc-1",
    conditions: RuleConditions | None = None,
    priority: int = 0,
    enabled: bool = True,
    match_mode: str = "and",
) -> AllocationRule:
    return AllocationRule(
        rule_id=rule_id,
        name=rule_id,
        cost_center_id=cost_center_id,
        allocation_type=allocation_type,
        match_mode=match_mode,
        conditions=conditions or RuleConditions(account_ids=("100001",)),
        priority=priority,
        enabled=enabled,
    )


# ---------------------------------------------------------------------------
# 标签策略与覆盖率
# ---------------------------------------------------------------------------


def test_policy_parse_threshold_fallback_and_list_form() -> None:
    policy = TagPolicy.parse(
        {
            "coverage_threshold": 85,
            "required": [
                "AppCode",
                {"key": "Environment", "allowed_values": ["prod", "dev"]},
            ],
            "resource_group_fallback_products": [" SLB ", "waf", ""],
        }
    )
    assert policy.required_keys == ("AppCode", "Environment")
    assert policy.coverage_threshold == 85
    assert policy.resource_group_fallback_products == ("slb", "waf")
    assert policy.uses_resource_group_fallback("SLB") is True
    assert policy.uses_resource_group_fallback("ecs") is False
    env_rule = policy.rule_of("Environment")
    assert env_rule is not None and env_rule.allowed_values == ("prod", "dev")

    for bad in ("abc", -1, 150):
        fallback = TagPolicy.parse({"required": ["AppCode"], "coverage_threshold": bad})
        assert fallback.coverage_threshold == 90


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("prod", True),
        ("FDE", True),
        ("3126", True),
        ("team-a_1", True),
        ("a.b:c", True),
        ("", False),
        ("  ", False),
        (" prod", False),
        ("prod ", False),
        ("pr od", False),
        ("生产", False),
        ("prod中文", False),
        ("a\tb", False),
        ("a\nb", False),
    ],
)
def test_is_valid_tag_value(value: str, expected: bool) -> None:
    assert is_valid_tag_value(value) is expected


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("Environment", "PROD"),
        ("Environment", "prd"),
        ("Environment", "生产"),
        ("AppCode", "bad value"),
        ("AppCode", "中文"),
        ("AppCode", ""),
        ("AppCode", "   "),
        ("BU", "a b"),
        ("custom", "   "),
        ("custom", "bad value"),
        ("custom", "中文"),
    ],
)
def test_validate_tag_assignment_rejects_invalid_values(key: str, value: str) -> None:
    policy = _five_key_policy()
    with pytest.raises(DomainError) as excinfo:
        validate_tag_assignment(policy, key, value)
    assert excinfo.value.code == "INVALID_TAG_VALUE"


def test_validate_tag_assignment_accepts_valid_and_custom_values() -> None:
    policy = _five_key_policy()
    validate_tag_assignment(policy, "Environment", "staging")
    validate_tag_assignment(policy, "AppCode", " FDE ")
    validate_tag_assignment(policy, "owner", "alice")


def test_compute_tag_coverage_counts_tagged_valid_invalid_and_missing() -> None:
    policy = _five_key_policy()
    records = [
        _resource(
            "r-ok",
            {
                "AppCode": "FDE",
                "AppName": "FDE",
                "BU": "CD",
                "CostCenter": "3126",
                "Environment": "prod",
            },
        ),
        _resource(
            "r-bad-env",
            {
                "AppCode": "FDE",
                "AppName": "FDE",
                "BU": "CD",
                "CostCenter": "3126",
                "Environment": "prd",
            },
        ),
    ]
    records.extend(_resource(f"r-part-{index}", {"AppCode": "FDE"}) for index in range(8))

    rows = {row.key: row for row in compute_tag_coverage(records, policy)}

    app_code = rows["AppCode"]
    assert (app_code.tagged, app_code.valid, app_code.invalid, app_code.missing) == (
        10,
        10,
        0,
        0,
    )
    assert app_code.coverage.render() == "100.00"
    assert app_code.below_threshold is False
    assert app_code.status == "ok"

    env = rows["Environment"]
    assert (env.tagged, env.valid, env.invalid, env.missing) == (2, 1, 1, 8)
    assert env.coverage.render() == "20.00"
    assert env.below_threshold is True
    assert env.status == "red"
    assert env.alert is True

    bu = rows["BU"]
    assert (bu.tagged, bu.valid, bu.invalid, bu.missing) == (2, 2, 0, 8)
    assert bu.coverage.render() == "20.00"
    assert bu.below_threshold is True


def test_compute_tag_coverage_threshold_boundary_and_empty() -> None:
    policy = _five_key_policy()

    nine_of_ten = [_resource(f"r-{index}", {"AppCode": "FDE"}) for index in range(9)]
    nine_of_ten.append(_resource("r-missing", {}))
    at_threshold = {row.key: row for row in compute_tag_coverage(nine_of_ten, policy)}["AppCode"]
    assert at_threshold.coverage.render() == "90.00"
    assert at_threshold.below_threshold is False
    assert at_threshold.status == "ok"

    eight_of_nine = nine_of_ten[:8] + [_resource("r-missing-2", {})]
    below = {row.key: row for row in compute_tag_coverage(eight_of_nine, policy)}["AppCode"]
    assert below.tagged == 8 and below.total == 9
    assert below.coverage.render() == "88.89"
    assert below.below_threshold is True
    assert below.status == "red"

    empty = compute_tag_coverage([], policy)
    assert len(empty) == 5
    assert all(row.coverage.render() == "0" for row in empty)
    assert all(row.below_threshold is False and row.status == "ok" for row in empty)


# ---------------------------------------------------------------------------
# 成本中心树
# ---------------------------------------------------------------------------


def test_compute_cost_center_level_chain_and_errors() -> None:
    items = [
        CostCenter("root", "Root", level=1),
        CostCenter("l2", "L2", parent_id="root", level=2),
        CostCenter("l3", "L3", parent_id="l2", level=3),
        CostCenter("l4", "L4", parent_id="l3", level=4),
    ]
    assert compute_cost_center_level(items, item_id="new", parent_id=None) == 1
    assert compute_cost_center_level(items, item_id="new", parent_id="") == 1
    assert compute_cost_center_level(items, item_id="new", parent_id="root") == 2
    assert compute_cost_center_level(items, item_id="new", parent_id="l3") == 4

    with pytest.raises(DomainError) as excinfo:
        compute_cost_center_level(items, item_id="new", parent_id="l4")
    assert excinfo.value.code == "INVALID_RANGE"

    with pytest.raises(DomainError) as excinfo:
        compute_cost_center_level(items, item_id="new", parent_id="new")
    assert excinfo.value.code == "INVALID_ORDER"

    with pytest.raises(DomainError) as excinfo:
        compute_cost_center_level(items, item_id="new", parent_id="missing")
    assert excinfo.value.code == "INVALID_ORDER"

    cyclic = [
        CostCenter("a", "A", parent_id="b"),
        CostCenter("b", "B", parent_id="a"),
    ]
    with pytest.raises(DomainError) as excinfo:
        compute_cost_center_level(cyclic, item_id="a", parent_id="b")
    assert excinfo.value.code == "INVALID_ORDER"


def test_cost_center_validate_and_deletable() -> None:
    CostCenter("cc-1", "中心").validate()
    with pytest.raises(DomainError) as excinfo:
        CostCenter(" ", "中心").validate()
    assert excinfo.value.code == "INVALID_TAG_VALUE"
    with pytest.raises(DomainError) as excinfo:
        CostCenter("cc-1", "   ").validate()
    assert excinfo.value.code == "INVALID_TAG_VALUE"
    for level in (0, 5):
        with pytest.raises(DomainError) as excinfo:
            CostCenter("cc-1", "中心", level=level).validate()
        assert excinfo.value.code == "INVALID_RANGE"

    items = [
        CostCenter("root", "Root", level=1),
        CostCenter("child", "Child", parent_id="root", level=2),
    ]
    ensure_deletable(items, "child")
    ensure_deletable(items, "unknown")
    with pytest.raises(DomainError) as excinfo:
        ensure_deletable(items, "root")
    assert excinfo.value.code == "INVALID_ORDER"


# ---------------------------------------------------------------------------
# 分账规则：优先级与 AND/OR 匹配
# ---------------------------------------------------------------------------


def test_rule_priority_manual_over_associated_over_auto() -> None:
    auto = _rule("r-auto", "auto", cost_center_id="cc-a", priority=100)
    associated = _rule("r-assoc", "associated", cost_center_id="cc-b", priority=50)
    manual = _rule("r-manual", "manual", cost_center_id="cc-c", priority=0)

    ordered = AllocationRuleEvaluator.sort_rules([auto, associated, manual])
    assert [rule.rule_id for rule in ordered] == ["r-manual", "r-assoc", "r-auto"]

    context = AllocationContext(account_id="100001")
    selected = AllocationRuleEvaluator.select([auto, associated, manual], context)
    assert selected is not None and selected.rule_id == "r-manual"

    disabled_manual = _rule(
        "r-manual-disabled",
        "manual",
        cost_center_id="cc-c",
        priority=999,
        enabled=False,
    )
    selected = AllocationRuleEvaluator.select([auto, associated, disabled_manual], context)
    assert selected is not None and selected.rule_id == "r-assoc"

    # 同类型按 priority 降序，再按 rule_id 升序（确定性）
    same_type = [
        _rule("b", "manual", priority=1),
        _rule("a", "manual", priority=5),
        _rule("0", "manual", priority=5),
    ]
    assert [rule.rule_id for rule in AllocationRuleEvaluator.sort_rules(same_type)] == [
        "0",
        "a",
        "b",
    ]
    assert AllocationRuleEvaluator.sort_rules([]) == ()
    assert AllocationRuleEvaluator.select([], context) is None
    assert (
        AllocationRuleEvaluator.select([auto], AllocationContext(account_id="999999")) is None
    )


def test_allocation_rule_matches_and_or_and_tag_normalization() -> None:
    and_conditions = RuleConditions.parse(
        {
            "account_ids": ["100001"],
            "region_ids": ["cn-hangzhou"],
            "tags": {"CostCenter": "3126"},
        }
    )
    and_rule = _rule("r-and", "auto", conditions=and_conditions, match_mode="and")

    hit = AllocationContext(
        account_id="100001",
        region_id="cn-hangzhou",
        tags={"cost_center": "3126"},
    )
    assert hit.matches(and_rule.conditions, and_rule.match_mode) is True
    missing_region = AllocationContext(
        account_id="100001", region_id=None, tags={"cost_center": "3126"}
    )
    assert missing_region.matches(and_conditions, "and") is False
    wrong_tag = AllocationContext(
        account_id="100001", region_id="cn-hangzhou", tags={"cost_center": "9999"}
    )
    assert wrong_tag.matches(and_conditions, "and") is False

    or_conditions = RuleConditions.parse(
        {"account_ids": ["100001"], "resource_group_ids": ["rg-data"]}
    )
    assert (
        AllocationContext(account_id="100001").matches(or_conditions, "or") is True
    )
    assert (
        AllocationContext(account_id="999999", resource_group_id="rg-data").matches(
            or_conditions, "or"
        )
        is True
    )
    assert (
        AllocationContext(account_id="999999", resource_group_id="rg-other").matches(
            or_conditions, "or"
        )
        is False
    )
    assert AllocationContext(account_id="100001").matches(RuleConditions(), "or") is False


def test_rule_conditions_parse_and_rule_validate() -> None:
    parsed = RuleConditions.parse(
        {
            "account_ids": [" 100001 ", "100001", ""],
            "resource_group_ids": "rg-a",
            "region_ids": ["cn-hangzhou"],
            "tags": {" Environment ": " prod "},
        }
    )
    assert parsed.to_dict() == {
        "account_ids": ["100001"],
        "resource_group_ids": ["rg-a"],
        "region_ids": ["cn-hangzhou"],
        "tags": {"Environment": "prod"},
    }
    assert parsed.is_empty is False
    assert RuleConditions.parse(None).is_empty is True
    assert RuleConditions.parse({}).to_dict() == {
        "account_ids": [],
        "resource_group_ids": [],
        "region_ids": [],
        "tags": {},
    }

    for bad_tags in (
        {"Environment": "生产"},
        {"Environment": "a b"},
        {"Environment": "pro d"},
        {"Environment": ""},
        ["Environment=prod"],
    ):
        with pytest.raises(DomainError) as excinfo:
            RuleConditions.parse({"tags": bad_tags})
        assert excinfo.value.code == "INVALID_TAG_VALUE"

    valid = _rule("r-ok", "auto")
    valid.validate()

    with pytest.raises(DomainError) as excinfo:
        _rule("r-bad-type", "invalid").validate()
    assert excinfo.value.code == "INVALID_TAG_VALUE"
    with pytest.raises(DomainError) as excinfo:
        _rule("r-bad-mode", "auto", match_mode="xor").validate()
    assert excinfo.value.code == "INVALID_TAG_VALUE"
    with pytest.raises(DomainError) as excinfo:
        _rule("r-bad-priority", "auto", priority=-1).validate()
    assert excinfo.value.code == "INVALID_RANGE"
    with pytest.raises(DomainError) as excinfo:
        _rule("r-empty-conditions", "auto", conditions=RuleConditions()).validate()
    assert excinfo.value.code == "INVALID_TAG_VALUE"
    with pytest.raises(DomainError) as excinfo:
        AllocationRule(
            rule_id="r-blank",
            name=" ",
            cost_center_id="cc-1",
            allocation_type="auto",
            match_mode="and",
            conditions=RuleConditions(account_ids=("100001",)),
        ).validate()
    assert excinfo.value.code == "INVALID_TAG_VALUE"


def test_cost_allocator_applies_rule_priority_before_tag_bucket() -> None:
    manual = _rule(
        "r-manual",
        "manual",
        cost_center_id="cc-manual",
        conditions=RuleConditions(tags=(("CostCenter", "3126"),)),
        priority=0,
    )
    auto = _rule(
        "r-auto",
        "auto",
        cost_center_id="cc-auto",
        conditions=RuleConditions(account_ids=("100001",)),
        priority=100,
    )
    records = [
        _bill("100", "i-1", {"CostCenter": "3126", "department": "platform"}),
        _bill("50", "i-2", {"department": "data"}),
        _bill("30", "i-3", {"cost_center": "legacy"}),
    ]
    contexts = {
        "i-1": AllocationContext(
            account_id="100001", resource_group_id="rg-a", region_id="cn-hangzhou"
        ),
        "i-2": AllocationContext(
            account_id="100001", resource_group_id="rg-b", region_id="cn-hangzhou"
        ),
    }

    allocation = CostAllocator.allocate(
        _PERIOD,
        "cost_center",
        records,
        rules=(auto, manual),
        contexts=contexts,
        labels={"cc-manual": "手动中心"},
    )

    assert allocation.total.render() == "180.00"
    assert allocation.unallocated.render() == "0.00"
    assert allocation.unallocated_items == ()
    assert [
        (item.tag_value, item.business_unit, item.cost.render(), item.share.render())
        for item in allocation.items
    ] == [
        ("cc-manual", "手动中心", "100.00", "55.56"),
        ("cc-auto", "cc-auto", "50.00", "27.78"),
        ("legacy", "legacy", "30.00", "16.67"),
    ]


# ---------------------------------------------------------------------------
# 共享资源分摊
# ---------------------------------------------------------------------------


def _targets(count: int) -> list[SharedSplitTarget]:
    names = ["A", "cc-b", "cc-c"]
    return [
        SharedSplitTarget(f"cc-{chr(ord('a') + index)}", names[index])
        for index in range(count)
    ]


def _split_error(code: str, *args, **kwargs) -> None:
    with pytest.raises(DomainError) as excinfo:
        SharedCostSplitter.split(*args, **kwargs)
    assert excinfo.value.code == code


def test_shared_split_equal_conserves_cents() -> None:
    result = SharedCostSplitter.split("10.00", "equal", _targets(3))
    assert [item.cost_center_id for item in result.items] == ["cc-a", "cc-b", "cc-c"]
    assert [item.cost.render() for item in result.items] == ["3.34", "3.33", "3.33"]
    assert [item.name for item in result.items] == ["A", "cc-b", "cc-c"]
    assert [item.ratio_pct for item in result.items] == [Decimal("33.33")] * 3
    assert result.total.render() == "10.00"
    assert result.ratio_map == {"cc-a": "33.33", "cc-b": "33.33", "cc-c": "33.33"}
    assert sum(Decimal(item.cost.render()) for item in result.items) == Decimal("10.00")

    tiny = SharedCostSplitter.split("0.01", "equal", _targets(3))
    assert [item.cost.render() for item in tiny.items] == ["0.01", "0.00", "0.00"]

    single = SharedCostSplitter.split("5.00", "equal", [SharedSplitTarget("cc-x")])
    assert single.items[0].name == "cc-x"
    assert single.items[0].cost.render() == "5.00"
    assert single.ratio_map == {"cc-x": "100.00"}

    zero = SharedCostSplitter.split("0.00", "equal", _targets(2))
    assert [item.cost.render() for item in zero.items] == ["0.00", "0.00"]
    assert zero.ratio_map == {"cc-a": "50.00", "cc-b": "50.00"}


def test_shared_split_usage_proportional_and_validation() -> None:
    result = SharedCostSplitter.split(
        "100.00",
        "usage",
        [
            SharedSplitTarget("cc-a", usage=Decimal("1")),
            SharedSplitTarget("cc-b", usage=Decimal("3")),
        ],
    )
    assert [item.cost.render() for item in result.items] == ["25.00", "75.00"]
    assert result.ratio_map == {"cc-a": "25.00", "cc-b": "75.00"}
    assert [item.usage for item in result.items] == [Decimal("1"), Decimal("3")]

    _split_error(
        "INVALID_RANGE",
        "10.00",
        "usage",
        [SharedSplitTarget("cc-a", usage=Decimal("1")), SharedSplitTarget("cc-b")],
    )
    _split_error(
        "INVALID_RANGE",
        "10.00",
        "usage",
        [SharedSplitTarget("cc-a", usage=Decimal("-1"))],
    )
    zero_usage = [
        SharedSplitTarget("cc-a", usage=Decimal("0")),
        SharedSplitTarget("cc-b", usage=Decimal("0")),
    ]
    _split_error("INVALID_RANGE", "10.00", "usage", zero_usage)


def test_shared_split_custom_ratios_map_decimal_and_target_ratio() -> None:
    pct = SharedCostSplitter.split(
        "50.00",
        "custom",
        [SharedSplitTarget("cc-a"), SharedSplitTarget("cc-b")],
        ratios={"cc-a": "30", "cc-b": "70"},
    )
    assert [item.cost.render() for item in pct.items] == ["15.00", "35.00"]
    assert pct.ratio_map == {"cc-a": "30.00", "cc-b": "70.00"}

    frac = SharedCostSplitter.split(
        "80.00",
        "custom",
        [SharedSplitTarget("cc-a"), SharedSplitTarget("cc-b")],
        ratios={"cc-a": "0.25", "cc-b": "0.75"},
    )
    assert [item.cost.render() for item in frac.items] == ["20.00", "60.00"]
    assert frac.ratio_map == {"cc-a": "25.00", "cc-b": "75.00"}

    target_ratio = SharedCostSplitter.split(
        "80.00",
        "custom",
        [
            SharedSplitTarget("cc-a", ratio=Decimal("0.25")),
            SharedSplitTarget("cc-b", ratio=Decimal("0.75")),
        ],
    )
    assert [item.cost.render() for item in target_ratio.items] == ["20.00", "60.00"]
    assert target_ratio.ratio_map == {"cc-a": "25.00", "cc-b": "75.00"}

    two = [SharedSplitTarget("cc-a"), SharedSplitTarget("cc-b")]
    _split_error("INVALID_RANGE", "10.00", "custom", two, ratios={"cc-a": "40", "cc-b": "50"})
    _split_error("INVALID_RANGE", "10.00", "custom", two, ratios={"cc-a": "-10", "cc-b": "110"})
    _split_error("INVALID_RANGE", "10.00", "custom", two, ratios={"cc-a": "100"})
    _split_error(
        "INVALID_RANGE",
        "10.00",
        "custom",
        two,
        ratios={"cc-a": "30", "cc-b": "70", "cc-c": "0"},
    )
    _split_error("INVALID_RANGE", "10.00", "custom", two)


def test_shared_split_rejects_invalid_method_targets_and_cost() -> None:
    two = _targets(2)
    _split_error("INVALID_TAG_VALUE", "10.00", "random", two)
    _split_error("INVALID_RANGE", "10.00", "equal", [])
    _split_error(
        "INVALID_RANGE",
        "10.00",
        "equal",
        [SharedSplitTarget("cc-a"), SharedSplitTarget("cc-a")],
    )
    _split_error("INVALID_RANGE", "10.00", "equal", [SharedSplitTarget("  ")])
    _split_error("INVALID_RANGE", "-1.00", "equal", two)


@pytest.mark.parametrize(
    ("product_code", "expected"),
    [
        ("cen", True),
        ("SLS", True),
        ("waf", True),
        ("eip", True),
        ("cbwp", True),
        ("natgw", True),
        (" CEN ", True),
        ("ecs", False),
        ("rds", False),
        ("slb", False),
        ("", False),
    ],
)
def test_is_shared_product(product_code: str, expected: bool) -> None:
    assert is_shared_product(product_code) is expected
