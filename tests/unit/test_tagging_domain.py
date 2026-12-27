"""CostAllocator 领域单测：桶排序、业务单元映射、未分配桶与不变式。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest

from finops.domain.billing.model import BillRecord
from finops.domain.billing.tags import apply_resource_tags
from finops.domain.enums import UNALLOCATED
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money, Share
from finops.domain.shared.period import Period
from finops.domain.shared.tags import lookup_tag, normalize_tag_key
from finops.domain.tagging.model import Allocation, TagBucket
from finops.domain.tagging.services import CostAllocator, discover_tag_keys

_PERIOD = Period.parse("2026-11")


def _record(cost: str, **tags: str) -> BillRecord:
    return BillRecord(
        bill_date=date(2026, 11, 10), product_code="ecs", cost=Decimal(cost), tags=tags
    )


def _bill(
    cost: str,
    *,
    product: str = "ecs",
    instance_id: str | None = None,
    product_name: str | None = None,
    day: date = date(2026, 11, 10),
    **tags: str,
) -> BillRecord:
    return BillRecord(
        bill_date=day,
        product_code=product,
        product_name=product_name,
        instance_id=instance_id,
        cost=Decimal(cost),
        tags=tags,
    )


def test_empty_records_raise_bill_not_synced() -> None:
    with pytest.raises(DomainError) as excinfo:
        CostAllocator.allocate(_PERIOD, "team", [])
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.message == "该账期尚未同步账单，请先执行 make sync"


def test_buckets_sorted_by_cost_descending() -> None:
    allocation = CostAllocator.allocate(
        _PERIOD,
        "team",
        [_record("30", team="core"), _record("10", team="data"), _record("60", team="core")],
    )
    assert [
        (item.tag_value, item.cost.render(), item.share.render())
        for item in allocation.items
    ] == [("core", "90.00", "90.00"), ("data", "10.00", "10.00")]
    assert allocation.total.render() == "100.00"
    assert allocation.unallocated.render() == "0.00"


def test_untagged_costs_fall_into_unallocated_bucket() -> None:
    allocation = CostAllocator.allocate(
        _PERIOD, "team", [_record("75", team="core"), _record("25")]
    )
    unallocated = [item for item in allocation.items if item.tag_value == UNALLOCATED]
    assert len(unallocated) == 1
    assert unallocated[0].business_unit == "未分配"
    assert unallocated[0].cost.render() == "25.00"
    assert allocation.unallocated.render() == "25.00"


def test_mapping_translates_business_unit() -> None:
    allocation = CostAllocator.allocate(
        _PERIOD,
        "team",
        [_record("90", team="core"), _record("10", team="data")],
        {"core": "平台部"},
    )
    assert [item.business_unit for item in allocation.items] == ["平台部", "data"]


def test_custom_tag_key_and_period_passthrough() -> None:
    allocation = CostAllocator.allocate(
        _PERIOD, "department", [_record("5", department="arch")]
    )
    assert allocation.tag_key == "department"
    assert allocation.period.label == "2026-11"
    assert allocation.items[0].tag_value == "arch"


def test_allocation_invariant_rejects_mismatched_total() -> None:
    bucket = TagBucket(
        tag_value="a",
        business_unit="a",
        cost=Money.of(1),
        share=Share.of(Decimal("1"), Decimal("1")),
    )
    with pytest.raises(DomainError) as excinfo:
        Allocation(
            period=_PERIOD,
            tag_key="team",
            items=(bucket,),
            unallocated=Money.zero(),
            total=Money.of(2),
        )
    assert excinfo.value.code == "ALLOCATION_INVARIANT"


def test_cost_by_tag_returns_persistence_view() -> None:
    allocation = CostAllocator.allocate(
        _PERIOD, "team", [_record("60", team="core"), _record("40", team="data")]
    )
    assert allocation.cost_by_tag() == {"core": Decimal("60"), "data": Decimal("40")}


def test_normalize_tag_key_ignores_case_and_separators() -> None:
    assert normalize_tag_key("CostCenter") == "costcenter"
    assert normalize_tag_key("cost_center") == "costcenter"
    assert normalize_tag_key("cost-center") == "costcenter"
    assert normalize_tag_key("部门") == "部门"


def test_lookup_tag_matches_case_and_separator_variants() -> None:
    tags = {"CostCenter": "3126", "AppCode": "FDE"}
    assert lookup_tag(tags, "cost_center") == "3126"
    assert lookup_tag(tags, "costcenter") == "3126"
    assert lookup_tag(tags, "app_code") == "FDE"
    assert lookup_tag(tags, "missing") is None
    assert lookup_tag({"cost_center": "   "}, "cost_center") is None
    assert lookup_tag(None, "cost_center") is None


def test_lookup_tag_prefers_exact_key() -> None:
    tags = {"CostCenter": "upper", "cost_center": "lower"}
    assert lookup_tag(tags, "CostCenter") == "upper"
    assert lookup_tag(tags, "cost_center") == "lower"


def test_apply_resource_tags_fills_missing_and_keeps_bill_priority() -> None:
    bill = _bill("10", instance_id="i-1", cost_center="bill-cc")
    resources = {"i-1": {"CostCenter": "snap-cc", "AppCode": "FDE"}}
    (merged,) = apply_resource_tags([bill], resources)

    assert bill.tags == {"cost_center": "bill-cc"}  # 原记录不被修改
    assert merged.tags == {"AppCode": "FDE", "cost_center": "bill-cc"}  # 账单写法覆盖同维度
    assert lookup_tag(merged.tags, "CostCenter") == "bill-cc"
    assert lookup_tag(merged.tags, "AppCode") == "FDE"


def test_apply_resource_tags_skips_account_level_and_unknown_instance() -> None:
    account_bill = _bill("5")
    unknown_bill = _bill("6", instance_id="i-unknown")
    resources = {"i-1": {"CostCenter": "3126"}}
    result = apply_resource_tags([account_bill, unknown_bill], resources)
    assert [record.tags for record in result] == [{}, {}]
    assert apply_resource_tags([unknown_bill], {})[0].tags == {}


def test_allocate_matches_resource_style_tag_keys() -> None:
    allocation = CostAllocator.allocate(
        _PERIOD,
        "cost_center",
        [
            _bill("90", instance_id="i-1", CostCenter="3126", AppCode="FDE"),
            _bill("10", instance_id="lb-1", env="prod"),
        ],
    )
    assert [(item.tag_value, item.cost.render()) for item in allocation.items] == [
        ("3126", "90.00"),
        (UNALLOCATED, "10.00"),
    ]


def test_unallocated_items_breakdown_by_product_and_instance() -> None:
    allocation = CostAllocator.allocate(
        _PERIOD,
        "team",
        [
            _bill("60", instance_id="i-1", team="core"),
            _bill("30", product="slb", instance_id="lb-1"),
            _bill("10", product="slb", instance_id="lb-1", day=date(2026, 11, 9)),
            _bill("15", instance_id="i-2"),
            _bill("5", product="oss"),
            _bill("0.00", product="rds", instance_id="r-zero"),
            _bill("0.004", product="rds", instance_id="r-tiny"),
        ],
    )
    assert allocation.unallocated.render() == "60.00"
    assert [
        (
            item.product_code,
            item.product_name,
            item.product_category,
            item.instance_id,
            item.cost.render(),
            item.share.render(),
        )
        for item in allocation.unallocated_items
    ] == [
        ("slb", "负载均衡 SLB", "网络与CDN", "lb-1", "40.00", "33.33"),
        ("ecs", "云服务器 ECS", "计算", "i-2", "15.00", "12.50"),
        ("oss", "对象存储", "存储", None, "5.00", "4.17"),
    ]


def test_discover_tag_keys_filters_system_tags_and_merges_spellings() -> None:
    records = [
        _bill("60", team="core", CostCenter="3126", **{"acs:tag:createdby": "x"}),
        _bill("30", team="data", cost_center="3126"),
        _bill("10", team=""),
    ]
    stats = {normalize_tag_key(item.tag_key): item for item in discover_tag_keys(records)}

    assert set(stats) == {"team", "costcenter"}
    team = stats["team"]
    assert team.tag_key == "team"
    assert team.covered_cost.render() == "90.00"
    assert team.coverage.render() == "90.00"
    assert team.value_count == 2

    cost_center = stats["costcenter"]
    assert cost_center.covered_cost.render() == "90.00"
    assert cost_center.coverage.render() == "90.00"
    assert cost_center.value_count == 1
    # 覆盖金额相等时按归一化键字典序
    assert [normalize_tag_key(item.tag_key) for item in discover_tag_keys(records)] == [
        "costcenter",
        "team",
    ]
    assert discover_tag_keys([]) == ()


def test_discover_tag_keys_prefers_most_common_spelling() -> None:
    records = [
        _bill("10", CostCenter="1"),
        _bill("10", cost_center="1"),
        _bill("10", cost_center="1"),
    ]
    (stat,) = discover_tag_keys(records)
    assert stat.tag_key == "cost_center"
    assert stat.covered_cost.render() == "30.00"
    assert stat.coverage.render() == "100.00"


