"""看板、Skills 目录、健康检查与错误结构（AC-06）。"""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal


def test_dashboard_overview_shape(seeded_client) -> None:
    body = seeded_client.get("/api/v1/dashboard/overview").json()
    assert body["synced"] is True
    assert len(body["kpis"]) == 8
    assert {kpi["key"] for kpi in body["kpis"]} == {
        "total_cost",
        "mom_pct",
        "budget_usage",
        "forecast_month_end",
        "unallocated_ratio",
        "resources",
        "idle_resources",
        "unallocated_cost",
    }
    assert len(body["trend"]) == 30
    assert body["top_products"]
    assert all(item["product_category"] for item in body["top_products"])


def test_skills_catalog_lists_all_registered_skills(seeded_client) -> None:
    body = seeded_client.get("/api/v1/skills").json()
    names = {item["name"] for item in body["items"]}
    assert names == {
        "query_bill",
        "summarize_cost",
        "list_resources",
        "idle_detection",
        "allocate_cost",
        "search_best_practice",
        "detect_anomaly",
        "recommendations",
        "tag_audit",
    }
    assert all(item["doc"].startswith("docs/skills/") for item in body["items"])


def test_health_endpoints(client) -> None:
    assert client.get("/healthz").json() == {"status": "ok"}
    deps = client.get("/api/v1/health/deps").json()
    assert deps["sqlite"] == "ok"
    assert deps["milvus"] in {"ok", "unavailable"}
    assert deps["llm"] in {"configured", "missing"}


def test_error_envelope_and_validation(seeded_client) -> None:
    response = seeded_client.post("/api/v1/analysis/runs", json={"question": ""})
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"code", "message", "request_id"}
    assert body["code"] == "VALIDATION_ERROR"


def test_static_assets_require_revalidation(client) -> None:
    response = client.get("/src/pages/resources.js")
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-cache"
    assert "同步云上资源" in response.text


def test_dashboard_overview_week_cost_center_and_budget_line(seeded_client) -> None:
    today = date.today()
    first = today.replace(day=1)
    last_day = first - timedelta(days=1)
    period = f"{last_day.year:04d}-{last_day.month:02d}"

    created = seeded_client.post(
        "/api/v1/budgets",
        json={
            "scope_type": "cost_center",
            "scope_value": "3126",
            "period": period,
            "amount": "100000",
        },
    )
    assert created.status_code == 201

    response = seeded_client.get(
        "/api/v1/dashboard/overview",
        params={"period": period, "granularity": "week", "dimension": "cost_center", "n": 3},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["period"] == period
    assert body["granularity"] == "week"
    assert body["dimension"] == "cost_center"
    assert len(body["trend"]) >= 4
    assert all(point["label"] for point in body["trend"])
    assert body["budget_line"] is not None
    assert Decimal(body["budget_line"]) > 0

    structure = {item["charge_type"]: item for item in body["cost_structure"]}
    assert set(structure) == {"postpaid", "prepaid", "spot"}
    assert structure["postpaid"]["label"] == "按量付费"
    assert structure["prepaid"]["label"] == "包年包月"
    assert structure["spot"]["label"] == "抢占式"
    assert Decimal(structure["prepaid"]["cost"]) > 0
    assert Decimal(structure["postpaid"]["cost"]) > 0

    assert len(body["top_items"]) == 3
    assert any(item["key"] == "3126" for item in body["top_items"])

    bad_granularity = seeded_client.get(
        "/api/v1/dashboard/overview",
        params={"granularity": "hour"},
    )
    assert bad_granularity.status_code == 422
    assert bad_granularity.json()["code"] == "VALIDATION_ERROR"
