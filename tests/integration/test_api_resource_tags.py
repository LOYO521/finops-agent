"""资源标签新增窗口与修复 API（specs/003-api-contract.md §3）。"""

from __future__ import annotations

from datetime import date, timedelta

import pytest


def test_new_resources_today_uses_cloud_created_at(seeded_client) -> None:
    body = seeded_client.get("/api/v1/resources/new", params={"window": "today"}).json()

    assert body["window"] == "today"
    assert body["end"] == (date.fromisoformat(body["start"]) + timedelta(days=1)).isoformat()
    assert [rule["key"] for rule in body["policy"]] == [
        "AppCode",
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    assert all(
        rule["allowed_values"] == []
        for rule in body["policy"]
        if rule["key"] != "Environment"
    )
    env_rule = next(rule for rule in body["policy"] if rule["key"] == "Environment")
    assert env_rule["allowed_values"] == ["prod", "staging", "test", "dev"]

    # 演示数据：i-2zeecs0001 云端创建于今天，其余资源都更早
    assert body["total"] == 1
    item = body["items"][0]
    assert item["resource_id"] == "i-2zeecs0001"
    assert item["created_at"].startswith(body["start"])
    assert item["tag_health"]["status"] == "missing"
    assert item["tag_health"]["missing"] == ["BU", "Environment"]
    assert body["missing"] == 1 and body["compliant"] == 0 and body["invalid"] == 0


def test_new_resources_last_month_covers_previous_period(seeded_client) -> None:
    body = seeded_client.get(
        "/api/v1/resources/new", params={"window": "last_month"}
    ).json()

    first_of_month = date.fromisoformat(body["end"])
    previous_start = (
        date(first_of_month.year - 1, 12, 1)
        if first_of_month.month == 1
        else date(first_of_month.year, first_of_month.month - 1, 1)
    )
    assert body["start"] == previous_start.isoformat()

    ids = {item["resource_id"] for item in body["items"]}
    assert {"i-2zeecs0004", "rm-2zerds0001"} <= ids
    assert "i-2zeecs0001" not in ids

    ecs_only = seeded_client.get(
        "/api/v1/resources/new", params={"window": "last_month", "type": "ecs"}
    ).json()
    assert ecs_only["items"]
    assert all(item["resource_type"] == "ecs" for item in ecs_only["items"])
    assert "i-2zeecs0004" in {item["resource_id"] for item in ecs_only["items"]}


def test_new_resources_rejects_unknown_window(seeded_client) -> None:
    response = seeded_client.get("/api/v1/resources/new", params={"window": "this_year"})
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_repair_updates_snapshot_and_reports_health(seeded_client) -> None:
    response = seeded_client.post(
        "/api/v1/resources/tags/repair",
        json={
            "resource_ids": ["lb-2zelb0001"],
            "set": {
                "AppCode": " FDE ",
                "AppName": "FDE",
                "BU": "CD",
                "CostCenter": "3126",
            },
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["updated"] == 1 and body["failed"] == 0
    item = body["results"][0]
    assert item["status"] == "updated"
    assert item["tags"] == {
        "AppCode": "FDE",
        "AppName": "FDE",
        "BU": "CD",
        "CostCenter": "3126",
    }
    assert item["tag_health"]["missing"] == ["Environment"]

    page = seeded_client.get("/api/v1/resources", params={"type": "slb"}).json()
    tags = page["items"][0]["tags"]
    assert tags["AppCode"] == "FDE" and tags["BU"] == "CD"


def test_repair_removes_tag_keys(seeded_client) -> None:
    body = seeded_client.post(
        "/api/v1/resources/tags/repair",
        json={"resource_ids": ["i-2zeecs0001"], "remove": ["AppName"]},
    ).json()
    item = body["results"][0]
    assert item["tags"] == {"AppCode": "FDE", "CostCenter": "3126"}
    assert item["tag_health"]["missing"] == ["AppName", "BU", "Environment"]


def test_repair_rejects_empty_value_for_required_key(seeded_client) -> None:
    response = seeded_client.post(
        "/api/v1/resources/tags/repair",
        json={"resource_ids": ["i-2zeecs0001"], "set": {"AppCode": "   "}},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "INVALID_TAG_VALUE"
    assert "AppCode" in body["message"]


def test_repair_requires_an_operation(seeded_client) -> None:
    response = seeded_client.post(
        "/api/v1/resources/tags/repair", json={"resource_ids": ["i-2zeecs0001"]}
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"


def test_repair_reports_unknown_resource(seeded_client) -> None:
    body = seeded_client.post(
        "/api/v1/resources/tags/repair",
        json={"resource_ids": ["i-does-not-exist"], "set": {"owner": "alice"}},
    ).json()
    assert body["updated"] == 0 and body["failed"] == 1
    assert body["results"][0]["status"] == "not_found"


def test_repair_apply_cloud_without_credentials_returns_502(
    seeded_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    from finops.core.config import get_settings

    monkeypatch.setenv("ALIBABA_CLOUD_ACCESS_KEY_ID", "")
    monkeypatch.setenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET", "")
    get_settings.cache_clear()

    response = seeded_client.post(
        "/api/v1/resources/tags/repair",
        json={
            "resource_ids": ["i-2zeecs0001"],
            "set": {"AppCode": "FDE"},
            "apply_cloud": True,
        },
    )
    assert response.status_code == 502
    assert response.json()["code"] == "CLOUD_TAG_FAILED"


def test_sync_resources_compares_cloud_tags(
    seeded_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    from datetime import datetime

    from finops.domain.resource.model import ResourceRecord
    from finops.infrastructure.gateway.aliyun.client import AliyunCloudClient

    now = datetime.now().replace(microsecond=0)
    records = [
        ResourceRecord(
            resource_id="i-cloud001",
            resource_type="ecs",
            region_id="cn-chengdu",
            status="Running",
            tags={
                "AppCode": "FDE",
                "AppName": "FDE",
                "BU": "CD",
                "CostCenter": "3126",
                "Environment": "prod",
            },
            created_at=now,
            first_seen_at=None,
        ),
        ResourceRecord(
            resource_id="i-cloud002",
            resource_type="ecs",
            region_id="cn-chengdu",
            status="Running",
            tags={"AppCode": "FDE"},
            created_at=now,
            first_seen_at=None,
        ),
    ]
    monkeypatch.setattr(
        AliyunCloudClient, "list_ecs_instances", lambda self, region_id=None: records
    )

    response = seeded_client.post("/api/v1/resources/sync")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert body["compliant"] == 1
    assert body["missing"] == 1
    assert body["invalid"] == 0
    assert [rule["key"] for rule in body["policy"]] == [
        "AppCode",
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    items = {item["resource_id"]: item for item in body["items"]}
    assert items["i-cloud001"]["tag_health"] == {
        "status": "ok",
        "missing": [],
        "invalid": {},
    }
    assert items["i-cloud002"]["tag_health"]["missing"] == [
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    assert items["i-cloud001"]["tags"]["Environment"] == "prod"
    assert items["i-cloud001"]["region_id"] == "cn-chengdu"

    job = seeded_client.get(f"/api/v1/jobs/{body['job_id']}").json()
    assert job["status"] == "success"
    assert "resources=2" in job["detail"]

    # 同步落库的 ECS 在本月新增窗口可见
    new_page = seeded_client.get(
        "/api/v1/resources/new", params={"window": "this_month"}
    ).json()
    assert {"i-cloud001", "i-cloud002"} <= {
        item["resource_id"] for item in new_page["items"]
    }
    page = seeded_client.get("/api/v1/resources", params={"region": "cn-chengdu"}).json()
    assert {item["resource_id"] for item in page["items"]} == {"i-cloud001", "i-cloud002"}


def test_sync_resources_without_credentials_returns_502(
    seeded_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    from finops.core.config import get_settings

    monkeypatch.setenv("ALIBABA_CLOUD_ACCESS_KEY_ID", "")
    monkeypatch.setenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET", "")
    get_settings.cache_clear()

    response = seeded_client.post("/api/v1/resources/sync")
    assert response.status_code == 502
    assert response.json()["code"] == "RESOURCE_SYNC_FAILED"
