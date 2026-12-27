"""标签分账 API（AC-03）。"""

from __future__ import annotations

import time
from decimal import Decimal

from finops.domain.shared.period import previous_month


def test_allocation_matches_summary_total(seeded_client) -> None:
    period = previous_month()
    summary = seeded_client.get("/api/v1/bills/summary", params={"period": period}).json()
    allocation = seeded_client.get(
        "/api/v1/tags/allocation", params={"period": period, "tag_key": "department"}
    ).json()

    assert allocation["total"] == summary["total"]
    assert Decimal(allocation["unallocated_cost"]) > 0
    assert abs(
        sum(Decimal(item["cost"]) for item in allocation["items"]) - Decimal(allocation["total"])
    ) < Decimal("0.01")


def test_allocation_exposes_available_keys_and_unallocated_items(seeded_client) -> None:
    period = previous_month()
    data = seeded_client.get(
        "/api/v1/tags/allocation", params={"period": period, "tag_key": "department"}
    ).json()

    keys = {
        item["tag_key"].lower().replace("_", "").replace("-", ""): item
        for item in data["available_keys"]
    }
    assert "department" in keys
    assert Decimal(keys["department"]["coverage"]) > 0
    assert keys["department"]["value_count"] >= 3
    assert all(
        not item["tag_key"].lower().startswith("acs:") for item in data["available_keys"]
    )

    slb = next(
        item for item in data["unallocated_items"] if item["instance_id"] == "lb-2zelb0001"
    )
    assert slb["product_code"] == "slb"
    assert slb["product_name"] == "负载均衡 SLB"
    assert slb["product_category"] == "网络与CDN"
    assert slb["in_snapshot"] is True
    assert Decimal(slb["cost"]) == Decimal(data["unallocated_cost"])


def test_allocation_tag_key_matches_case_and_separator_variants(seeded_client) -> None:
    period = previous_month()
    lower = seeded_client.get(
        "/api/v1/tags/allocation", params={"period": period, "tag_key": "cost_center"}
    ).json()
    upper = seeded_client.get(
        "/api/v1/tags/allocation", params={"period": period, "tag_key": "CostCenter"}
    ).json()

    assert lower["items"] == upper["items"]
    assert lower["unallocated_cost"] == upper["unallocated_cost"]
    assert Decimal(lower["unallocated_cost"]) > 0
    assert any(item["tag_value"] == "3126" for item in lower["items"])


def test_recompute_creates_finished_job(seeded_client) -> None:
    period = previous_month()
    response = seeded_client.post(
        "/api/v1/tags/recompute", json={"period": period, "tag_key": "department"}
    )
    assert response.status_code == 202
    job_id = response.json()["job_id"]

    deadline = time.time() + 15
    status = "running"
    while time.time() < deadline:
        job = seeded_client.get(f"/api/v1/jobs/{job_id}").json()
        status = job["status"]
        if status != "running":
            break
        time.sleep(0.1)
    assert status == "success", job
    assert job["job_type"] == "tag_recompute"


def test_unknown_job_returns_404(seeded_client) -> None:
    response = seeded_client.get("/api/v1/jobs/not-exist")
    assert response.status_code == 404
    assert response.json()["code"] == "JOB_NOT_FOUND"
