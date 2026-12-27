"""CostCenterBuilder 领域单测：排序、当日/当月口径、未分配桶与错误兜底。"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest

from finops.domain.billing.model import BillRecord
from finops.domain.costcenter.services import CostCenterBuilder
from finops.domain.enums import UNALLOCATED
from finops.domain.shared.errors import DomainError
from finops.domain.shared.period import Period

_PERIOD = Period.parse("2026-11")
_DAY = date(2026, 11, 5)


def _record(
    day: date,
    product: str,
    cost: str,
    product_name: str | None = None,
    instance_id: str | None = None,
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


def _records() -> list[BillRecord]:
    return [
        _record(date(2026, 11, 5), "ecs", "50", cost_center="cc1", app_code="app1"),
        _record(date(2026, 11, 5), "ecs", "20", cost_center="cc1", app_code="app2"),
        _record(date(2026, 11, 3), "oss", "10", cost_center="cc1", app_code="app1"),
        _record(date(2026, 11, 5), "rds", "30", cost_center="cc2", app_code="app3"),
        _record(date(2026, 11, 5), "ecs", "5"),
    ]


def test_builds_ordered_tree_with_day_and_month_costs() -> None:
    overview = CostCenterBuilder.build(_PERIOD, _DAY, _records())
    assert [center.cost_center for center in overview.cost_centers] == [
        "cc1",
        "cc2",
        UNALLOCATED,
    ]
    cc1 = overview.cost_centers[0]
    assert cc1.month.render() == "80.00"
    assert cc1.day.render() == "70.00"
    assert list(cc1.products) == ["ecs", "oss"]
    assert cc1.product_names == ("云服务器 ECS", "对象存储")
    assert cc1.product_categories == ("计算", "存储")
    assert [app.app_code for app in cc1.app_codes] == ["app1", "app2"]
    app1 = cc1.app_codes[0]
    assert app1.month.render() == "60.00"
    assert app1.day.render() == "50.00"
    assert [product.product_code for product in app1.products] == ["ecs", "oss"]
    assert [product.product_name for product in app1.products] == ["云服务器 ECS", "对象存储"]
    assert [product.product_category for product in app1.products] == ["计算", "存储"]
    assert [product.share.render() for product in app1.products] == ["83.33", "16.67"]


def test_totals_and_unallocated_buckets() -> None:
    overview = CostCenterBuilder.build(_PERIOD, _DAY, _records())
    assert overview.total_month.render() == "115.00"
    assert overview.total_day.render() == "105.00"
    assert overview.unallocated_month.render() == "5.00"
    assert overview.unallocated_day.render() == "5.00"
    tail = overview.cost_centers[-1]
    assert tail.app_codes[0].app_code == UNALLOCATED
    assert tail.month.render() == "5.00"


def test_cloud_product_name_takes_priority() -> None:
    overview = CostCenterBuilder.build(
        _PERIOD,
        _DAY,
        [
            _record(
                _DAY,
                "agentteams",
                "10",
                product_name="智能体构建和治理平台 AgentCore",
                cost_center="cc1",
                app_code="app1",
            )
        ],
    )
    center = overview.cost_centers[0]
    assert center.product_names == ("智能体构建和治理平台 AgentCore",)
    assert center.app_codes[0].products[0].product_name == "智能体构建和治理平台 AgentCore"


def test_empty_records_raise_bill_not_synced() -> None:
    with pytest.raises(DomainError) as excinfo:
        CostCenterBuilder.build(_PERIOD, _DAY, [])
    assert excinfo.value.code == "BILL_NOT_SYNCED"
    assert excinfo.value.message == "该账期尚未同步账单，请先执行 make sync"


def test_custom_tag_keys() -> None:
    overview = CostCenterBuilder.build(
        _PERIOD,
        _DAY,
        [_record(_DAY, "ecs", "10", department="d1", team="t1")],
        cost_center_key="department",
        app_code_key="team",
    )
    assert overview.cost_center_key == "department"
    assert overview.app_code_key == "team"
    assert overview.cost_centers[0].cost_center == "d1"
    assert overview.cost_centers[0].app_codes[0].app_code == "t1"


def test_default_keys_match_pascal_case_resource_tags() -> None:
    overview = CostCenterBuilder.build(
        _PERIOD,
        _DAY,
        [_record(_DAY, "ecs", "10", instance_id="i-1", CostCenter="3126", AppCode="FDE")],
    )
    (center,) = overview.cost_centers
    assert center.cost_center == "3126"
    assert center.app_codes[0].app_code == "FDE"
    assert overview.unallocated_month.render() == "0.00"
    assert overview.unallocated_items == ()


def test_unallocated_items_breakdown_by_product_and_instance() -> None:
    records = [
        _record(_DAY, "ecs", "30", instance_id="i-1", cost_center="cc1", app_code="app1"),
        _record(
            _DAY - timedelta(days=1),
            "ecs",
            "10",
            instance_id="i-1",
            cost_center="cc1",
            app_code="app1",
        ),
        _record(_DAY, "slb", "30", instance_id="lb-1"),
        _record(_DAY, "ecs", "15", instance_id="i-2"),
        _record(_DAY, "oss", "5", product_name="对象存储"),
        _record(_DAY, "rds", "0.00", instance_id="r-zero"),
        _record(_DAY, "rds", "0.004", instance_id="r-tiny"),
    ]
    overview = CostCenterBuilder.build(_PERIOD, _DAY, records)

    assert overview.total_month.render() == "90.00"
    assert overview.total_day.render() == "80.00"
    assert overview.unallocated_month.render() == "50.00"
    assert overview.unallocated_day.render() == "50.00"
    assert [
        (
            item.product_code,
            item.product_name,
            item.product_category,
            item.instance_id,
            item.day.render(),
            item.month.render(),
            item.share.render(),
        )
        for item in overview.unallocated_items
    ] == [
        ("slb", "负载均衡 SLB", "网络与CDN", "lb-1", "30.00", "30.00", "33.33"),
        ("ecs", "云服务器 ECS", "计算", "i-2", "15.00", "15.00", "16.67"),
        ("oss", "对象存储", "存储", None, "5.00", "5.00", "5.56"),
    ]

