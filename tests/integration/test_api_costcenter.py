"""成本中心 → AppCode → 产品 聚合 API（AC-03 标签维度拆分）。"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal


def _today_period() -> str:
    today = date.today()
    return f"{today.year:04d}-{today.month:02d}"


def _previous_period() -> tuple[str, date]:
    first = date.today().replace(day=1)
    last_day = first - timedelta(days=1)
    return f"{last_day.year:04d}-{last_day.month:02d}", last_day


def test_cost_center_hierarchy_matches_demo_tags(seeded_client) -> None:
    today = date.today()
    period = _today_period()
    response = seeded_client.get(
        "/api/v1/tags/cost-centers",
        params={"period": period, "day": today.isoformat()},
    )
    assert response.status_code == 200
    data = response.json()

    summary = seeded_client.get("/api/v1/bills/summary", params={"period": period}).json()
    assert data["period"] == period
    assert data["date"] == today.isoformat()
    assert data["total_month"] == summary["total"]

    center = next(item for item in data["cost_centers"] if item["cost_center"] == "3126")
    assert center["app_code_count"] >= 2
    apps = {item["app_code"]: item for item in center["app_codes"]}
    assert {"FDE", "CRM"} <= set(apps)
    fde_products = {item["product_code"] for item in apps["FDE"]["products"]}
    assert {"ecs", "bailian"} <= fde_products
    fde_names = {item["product_code"]: item["product_name"] for item in apps["FDE"]["products"]}
    assert fde_names["ecs"] == "云服务器 ECS"
    assert fde_names["bailian"] == "大模型服务平台百炼"
    fde_categories = {
        item["product_code"]: item["product_category"] for item in apps["FDE"]["products"]
    }
    assert fde_categories["ecs"] == "计算"
    assert fde_categories["bailian"] == "人工智能与机器学习"
    assert set(center["products"]) >= {"ecs", "bailian"}
    assert len(center["product_names"]) == len(center["products"])
    assert all(center["product_names"])
    assert len(center["product_categories"]) == len(center["products"])
    assert all(center["product_categories"])
    assert Decimal(center["day_cost"]) <= Decimal(center["month_cost"])

    # slb 系列故意不打成本中心标签，必须进入未分配桶而不是被丢弃
    assert Decimal(data["unallocated_month"]) > 0
    assert any(item["cost_center"] == "__UNALLOCATED__" for item in data["cost_centers"])


def test_cost_center_unallocated_items_and_snapshot_flag(seeded_client) -> None:
    period, _ = _previous_period()
    data = seeded_client.get("/api/v1/tags/cost-centers", params={"period": period}).json()

    assert Decimal(data["unallocated_month"]) > 0
    items = data["unallocated_items"]
    assert [item["instance_id"] for item in items] == ["lb-2zelb0001"]
    slb = items[0]
    assert slb["product_code"] == "slb"
    assert slb["product_name"] == "负载均衡 SLB"
    assert slb["product_category"] == "网络与CDN"
    assert slb["in_snapshot"] is True
    assert Decimal(slb["month_cost"]) == Decimal(data["unallocated_month"])
    assert Decimal(slb["day_cost"]) <= Decimal(slb["month_cost"])
    assert Decimal(slb["share"]) > 0


def test_cost_center_tag_keys_match_case_and_separator_variants(seeded_client) -> None:
    period, _ = _previous_period()
    lower = seeded_client.get(
        "/api/v1/tags/cost-centers",
        params={
            "period": period,
            "cost_center_key": "cost_center",
            "app_code_key": "app_code",
        },
    ).json()
    upper = seeded_client.get(
        "/api/v1/tags/cost-centers",
        params={
            "period": period,
            "cost_center_key": "CostCenter",
            "app_code_key": "AppCode",
        },
    ).json()

    assert lower["cost_centers"] == upper["cost_centers"]
    assert lower["unallocated_month"] == upper["unallocated_month"]


def test_cost_center_defaults_to_current_month_and_today(seeded_client) -> None:
    response = seeded_client.get("/api/v1/tags/cost-centers")
    assert response.status_code == 200
    data = response.json()
    assert data["period"] == _today_period()
    assert data["date"] == date.today().isoformat()


def test_cost_center_rejects_date_outside_period(seeded_client) -> None:
    response = seeded_client.get(
        "/api/v1/tags/cost-centers",
        params={"period": "2020-01", "day": "2020-02-15"},
    )
    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_DATE"


def test_cost_center_historical_period_defaults_to_last_day(seeded_client) -> None:
    """历史账期不传 day 时退到账期最后一天，而不是报 INVALID_DATE。"""
    period, last_day = _previous_period()
    response = seeded_client.get("/api/v1/tags/cost-centers", params={"period": period})
    assert response.status_code == 200
    data = response.json()
    assert data["period"] == period
    assert data["date"] == last_day.isoformat()
    assert Decimal(data["total_month"]) > 0
    assert Decimal(data["total_day"]) > 0


def test_cost_center_tree_five_levels_and_budget_progress(seeded_client) -> None:
    period, _ = _previous_period()
    response = seeded_client.get("/api/v1/tags/cost-centers", params={"period": period})
    assert response.status_code == 200
    data = response.json()
    legacy = {item["cost_center"]: item for item in data["cost_centers"]}
    tree = data["tree"]

    assert tree
    assert all(node["level"] == "cost_center" for node in tree)
    roots = {node["key"]: node for node in tree}
    assert {"3126", "4001", "5001", "__UNALLOCATED__"} <= set(roots)
    assert sum((Decimal(node["month_cost"]) for node in tree), Decimal("0")) == Decimal(
        data["total_month"]
    )
    for key, node in roots.items():
        assert node["month_cost"] == legacy[key]["month_cost"]

    cc = roots["3126"]
    assert cc["resource_count"] >= 2
    assert Decimal(cc["utilization_pct"]) == Decimal("22.8")
    assert cc["budget_amount"] is None
    assert cc["budget_usage_pct"] is None

    project = next(node for node in cc["children"] if node["key"] == "__UNALLOCATED__")
    assert project["level"] == "project"
    apps = {node["key"]: node for node in project["children"]}
    assert {"FDE", "CRM"} <= set(apps)
    assert all(node["level"] == "app" for node in project["children"])

    fde = apps["FDE"]
    assert fde["utilization_pct"] is not None
    env = next(node for node in fde["children"] if node["key"] == "prod")
    assert env["level"] == "env"
    instance = next(node for node in env["children"] if node["key"] == "i-2zeecs0001")
    assert instance["level"] == "instance"
    assert instance["instance_id"] == "i-2zeecs0001"
    assert instance["product_code"] == "ecs"
    assert instance["product_name"] == "云服务器 ECS"
    assert instance["charge_type"] == "postpaid"
    assert instance["resource_count"] == 1
    assert Decimal(instance["month_cost"]) > 0
    assert Decimal(instance["day_cost"]) > 0

    created = seeded_client.post(
        "/api/v1/budgets",
        json={
            "scope_type": "cost_center",
            "scope_value": "3126",
            "period": period,
            "amount": "100000",
            "owner": "alice",
        },
    )
    assert created.status_code == 201

    after = seeded_client.get("/api/v1/tags/cost-centers", params={"period": period})
    assert after.status_code == 200
    by_key = {node["key"]: node for node in after.json()["tree"]}
    funded = by_key["3126"]
    assert funded["budget_amount"] == "100000.00"
    assert funded["budget_usage_pct"] is not None
    assert Decimal(funded["budget_usage_pct"]) > 0
    assert by_key["4001"]["budget_amount"] is None
    assert by_key["4001"]["budget_usage_pct"] is None
