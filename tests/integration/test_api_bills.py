"""账单 API 契约与一致性（AC-01）。"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal

from finops.domain.shared.period import parse_period, previous_month


def test_summary_matches_database_total(seeded_client) -> None:
    from finops.db.sqlite.repositories import bills_repo
    from finops.db.sqlite.session import get_session_factory

    period = previous_month()
    start, end = parse_period(period)
    session = get_session_factory()()
    try:
        expected = bills_repo.total_cost(session, start, end)
    finally:
        session.close()

    response = seeded_client.get("/api/v1/bills/summary", params={"period": period})
    assert response.status_code == 200
    body = response.json()
    assert abs(Decimal(body["total"]) - expected) < Decimal("0.01")
    assert body["by_product"]
    assert all(item["product_name"] for item in body["by_product"])
    assert all(
        item["product_name"] != item["product_code"] for item in body["by_product"]
    )
    assert all(item["product_category"] for item in body["by_product"])
    assert abs(
        sum(Decimal(item["share"]) for item in body["by_product"]) - Decimal("100")
    ) < Decimal("0.05")


def test_trend_fills_missing_days(seeded_client) -> None:
    period = previous_month()
    start, end = parse_period(period)
    response = seeded_client.get(
        "/api/v1/bills/trend",
        params={"start": start.isoformat(), "end": (end - timedelta(days=1)).isoformat()},
    )
    assert response.status_code == 200
    series = response.json()["series"]
    assert len(series) == (end - start).days
    assert all("cost" in point for point in series)


def test_top_instances_sorted_and_limited(seeded_client) -> None:
    period = previous_month()
    body = seeded_client.get(
        "/api/v1/bills/top-instances", params={"period": period, "n": 3, "order": "desc"}
    ).json()
    costs = [Decimal(item["cost"]) for item in body["items"]]
    assert len(costs) <= 3
    assert costs == sorted(costs, reverse=True)
    assert all(item["instance_id"] for item in body["items"])
    assert all(item["product_name"] for item in body["items"])
    assert all(item["product_category"] for item in body["items"])


def test_missing_period_returns_409(seeded_client) -> None:
    response = seeded_client.get("/api/v1/bills/summary", params={"period": "2019-01"})
    assert response.status_code == 409
    assert response.json()["code"] == "BILL_NOT_SYNCED"


def test_invalid_period_returns_validation_error(seeded_client) -> None:
    response = seeded_client.get("/api/v1/bills/summary", params={"period": "2026-13"})
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_requires_api_key(client) -> None:
    response = client.get("/api/v1/bills/summary", headers={"X-API-Key": "wrong"})
    assert response.status_code == 401
    assert response.json()["code"] == "UNAUTHORIZED"
