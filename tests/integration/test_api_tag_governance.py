"""标签治理与分账规则 API 集成测试（specs/009-tag-governance.md）。

覆盖覆盖率/待补标/批量打标（只读原则与写云失败/成功）/存量同步/成本中心树 CRUD/
分账规则 CRUD/分账执行与多维结果/共享资源分摊。外部云调用全部以 monkeypatch 替身隔离。
"""

from __future__ import annotations

import csv
import io
import json
import time
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

import pytest
from sqlalchemy import select, text

from finops.core.config import get_settings
from finops.db.sqlite import session as db_session
from finops.db.sqlite.models import SharedSplitModel, SyncJob
from finops.db.sqlite.session import get_session_factory
from finops.domain.resource.model import ResourceRecord
from finops.domain.shared.period import previous_month
from finops.infrastructure.gateway.aliyun.client import AliyunCloudClient


def _wait_job(client, job_id: str, timeout: float = 15.0) -> dict[str, Any]:
    deadline = time.time() + timeout
    job: dict[str, Any] = {}
    while time.time() < deadline:
        job = client.get(f"/api/v1/jobs/{job_id}").json()
        if job["status"] != "running":
            break
        time.sleep(0.05)
    return job


def _rule_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "name": "规则",
        "cost_center_id": "cc-1",
        "allocation_type": "auto",
        "match_mode": "and",
        "conditions": {"account_ids": ["100001"]},
        "priority": 0,
        "enabled": True,
    }
    payload.update(overrides)
    return payload


# ---------------------------------------------------------------------------
# 标签策略 / 覆盖率 / 待补标
# ---------------------------------------------------------------------------


def test_tag_keys_exposes_policy_spec(seeded_client) -> None:
    body = seeded_client.get("/api/v1/tags/keys").json()
    assert body["required_keys"] == ["AppCode", "AppName", "BU", "CostCenter", "Environment"]
    assert body["coverage_threshold"] == 90
    assert body["resource_group_fallback_products"] == ["slb"]
    assert [item["key"] for item in body["keys"]] == body["required_keys"]
    env = next(item for item in body["keys"] if item["key"] == "Environment")
    assert env["allowed_values"] == ["prod", "staging", "test", "dev"]
    assert env["description"] == "运行环境"
    app_code = next(item for item in body["keys"] if item["key"] == "AppCode")
    assert app_code["allowed_values"] == []
    assert app_code["description"] == "应用编码"


def test_tag_coverage_reports_seed_rates_and_alert(seeded_client) -> None:
    body = seeded_client.get("/api/v1/tags/coverage").json()
    assert body["total"] == 10
    assert body["total_resources"] == 10
    assert body["compliant"] == 5
    assert body["missing"] == 5
    assert body["invalid"] == 0
    assert body["threshold"] == 90
    assert body["alert"] is True
    assert body["below_threshold_keys"] == ["BU", "CostCenter", "Environment"]

    rows = {item["key"]: item for item in body["keys"]}
    assert rows["AppCode"]["tagged"] == 9
    assert rows["AppCode"]["coverage"] == "90.00"
    assert rows["AppCode"]["below_threshold"] is False
    assert rows["AppCode"]["status"] == "ok"
    assert rows["AppName"]["tagged"] == 9
    assert rows["AppName"]["coverage"] == "90.00"
    assert rows["AppName"]["status"] == "ok"

    bu = rows["BU"]
    assert (bu["tagged"], bu["missing"], bu["coverage"], bu["status"]) == (
        7,
        3,
        "70.00",
        "red",
    )
    assert bu["below_threshold"] is True
    cost_center = rows["CostCenter"]
    assert (cost_center["tagged"], cost_center["missing"], cost_center["coverage"]) == (
        8,
        2,
        "80.00",
    )
    assert cost_center["status"] == "red"
    environment = rows["Environment"]
    assert (
        environment["tagged"],
        environment["valid"],
        environment["invalid"],
        environment["missing"],
    ) == (6, 6, 0, 4)
    assert environment["coverage"] == "60.00"
    assert environment["status"] == "red"
    assert all(row["total"] == 10 and row["threshold"] == 90 for row in body["keys"])


def test_tag_coverage_filters_by_product_type_and_account(seeded_client) -> None:
    slb = seeded_client.get("/api/v1/tags/coverage", params={"product": "slb"}).json()
    assert slb["total"] == 1
    assert slb["total_resources"] == 10
    assert slb["compliant"] == 0 and slb["missing"] == 1 and slb["invalid"] == 0
    assert slb["alert"] is True
    assert slb["below_threshold_keys"] == [
        "AppCode",
        "AppName",
        "BU",
        "CostCenter",
        "Environment",
    ]
    assert all(
        item["tagged"] == 0
        and item["total"] == 1
        and item["coverage"] == "0.00"
        and item["below_threshold"] is True
        and item["status"] == "red"
        for item in slb["keys"]
    )

    ecs = seeded_client.get("/api/v1/tags/coverage", params={"type": "ecs"}).json()
    assert ecs["total"] == 4
    assert ecs["compliant"] == 2 and ecs["missing"] == 2
    ecs_rows = {item["key"]: item for item in ecs["keys"]}
    assert ecs_rows["AppCode"]["coverage"] == "100.00"
    assert ecs_rows["BU"]["coverage"] == "75.00"
    assert ecs_rows["Environment"]["coverage"] == "50.00"

    by_alias = seeded_client.get(
        "/api/v1/tags/coverage", params={"account_id": "100001"}
    ).json()
    assert by_alias["total"] == 10

    empty = seeded_client.get("/api/v1/tags/coverage", params={"account": "no-such"}).json()
    assert empty["total"] == 0
    assert empty["total_resources"] == 10
    assert empty["alert"] is False
    assert empty["below_threshold_keys"] == []
    assert all(
        item["coverage"] == "0" and item["status"] == "ok" and item["tagged"] == 0
        for item in empty["keys"]
    )


def test_untagged_lists_seed_gaps_with_resource_group_fallback(seeded_client) -> None:
    body = seeded_client.get("/api/v1/tags/untagged").json()
    assert body["total"] == 5
    assert body["page"] == 1
    assert body["page_size"] == 50
    assert body["threshold"] == 90
    assert [item["resource_id"] for item in body["items"]] == [
        "i-2zeecs0001",
        "i-2zeecs0003",
        "oss-archive-demo",
        "rm-2zerds0002",
        "lb-2zelb0001",
    ]
    items = {item["resource_id"]: item for item in body["items"]}
    slb = items["lb-2zelb0001"]
    assert slb["missing"] == ["AppCode", "AppName", "BU", "CostCenter", "Environment"]
    assert slb["invalid"] == {}
    assert slb["source"] == "resource_group"
    assert slb["fallback_value"] == "rg-network"
    assert slb["resource_group_id"] == "rg-network"
    assert slb["account_id"] == "100001"
    assert slb["region_id"] == "cn-hangzhou"
    assert slb["status"] == "Running"

    first = items["i-2zeecs0001"]
    assert first["missing"] == ["BU", "Environment"]
    assert first["source"] == "tag"
    assert first["fallback_value"] is None
    assert items["i-2zeecs0003"]["missing"] == ["Environment"]
    assert items["oss-archive-demo"]["missing"] == ["CostCenter"]
    assert items["rm-2zerds0002"]["missing"] == ["BU", "Environment"]


def test_untagged_filters_pagination_and_csv_export(seeded_client) -> None:
    def ids_of(params: dict[str, Any]) -> list[str]:
        body = seeded_client.get("/api/v1/tags/untagged", params=params).json()
        return [item["resource_id"] for item in body["items"]]

    assert ids_of({"product": "slb"}) == ["lb-2zelb0001"]
    assert ids_of({"type": "ecs"}) == ["i-2zeecs0001", "i-2zeecs0003"]
    assert ids_of({"account": "100001"}) == [
        "i-2zeecs0001",
        "i-2zeecs0003",
        "oss-archive-demo",
        "rm-2zerds0002",
        "lb-2zelb0001",
    ]
    assert ids_of({"account": "no-such"}) == []
    assert ids_of({"key": "CostCenter"}) == ["oss-archive-demo", "lb-2zelb0001"]
    assert ids_of({"page": 2, "page_size": 2}) == ["oss-archive-demo", "rm-2zerds0002"]
    assert ids_of({"page": 3, "page_size": 2}) == ["lb-2zelb0001"]

    response = seeded_client.get(
        "/api/v1/tags/untagged", params={"format": "csv", "product": "slb"}
    )
    assert response.status_code == 200
    assert "text/csv" in response.headers["content-type"]
    assert 'attachment; filename="untagged-' in response.headers["content-disposition"]
    rows = list(csv.reader(io.StringIO(response.text)))
    assert len(rows) == 2
    record = dict(zip(rows[0], rows[1], strict=True))
    assert record["resource_id"] == "lb-2zelb0001"
    assert record["resource_type"] == "slb"
    assert record["source"] == "resource_group"
    assert record["fallback_value"] == "rg-network"
    assert record["missing"] == "AppCode|AppName|BU|CostCenter|Environment"


# ---------------------------------------------------------------------------
# 批量打标（默认只读，不写云）
# ---------------------------------------------------------------------------


def test_batch_bind_defaults_to_local_only_and_never_calls_cloud(
    seeded_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    cloud_calls: list[str] = []

    def deny_tag(self, *args: Any, **kwargs: Any) -> None:
        cloud_calls.append("tag")

    def deny_untag(self, *args: Any, **kwargs: Any) -> None:
        cloud_calls.append("untag")

    monkeypatch.setattr(AliyunCloudClient, "tag_resources", deny_tag)
    monkeypatch.setattr(AliyunCloudClient, "untag_resources", deny_untag)

    response = seeded_client.post(
        "/api/v1/tags/batch-bind",
        json={
            "resource_ids": ["lb-2zelb0001"],
            "set": {
                "AppCode": "FDE",
                "AppName": "FDE",
                "BU": "CD",
                "CostCenter": "3126",
                "Environment": "prod",
            },
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["updated"] == 1 and body["failed"] == 0
    assert body["apply_cloud"] is False
    assert body["job_id"] is None
    item = body["results"][0]
    assert item["resource_id"] == "lb-2zelb0001"
    assert item["status"] == "updated"
    assert item["tags"]["Environment"] == "prod"
    assert item["tag_health"] == {"status": "ok", "missing": [], "invalid": {}}
    assert cloud_calls == []

    coverage = seeded_client.get("/api/v1/tags/coverage").json()
    assert coverage["compliant"] == 6 and coverage["missing"] == 4
    assert coverage["below_threshold_keys"] == ["BU", "Environment"]
    rows = {row["key"]: row for row in coverage["keys"]}
    assert rows["BU"]["tagged"] == 8 and rows["BU"]["coverage"] == "80.00"
    assert rows["CostCenter"]["tagged"] == 9
    assert rows["CostCenter"]["coverage"] == "90.00"
    assert rows["CostCenter"]["status"] == "ok"
    assert rows["Environment"]["tagged"] == 7
    assert rows["Environment"]["coverage"] == "70.00"

    removed = seeded_client.post(
        "/api/v1/tags/batch-bind",
        json={"resource_ids": ["i-2zeecs0001"], "remove": ["AppCode"]},
    )
    assert removed.status_code == 200
    removed_body = removed.json()
    assert removed_body["updated"] == 1 and removed_body["apply_cloud"] is False
    removed_item = removed_body["results"][0]
    assert removed_item["tags"] == {"AppName": "FDE", "CostCenter": "3126"}
    assert removed_item["tag_health"]["missing"] == ["AppCode", "BU", "Environment"]
    assert cloud_calls == []


@pytest.mark.parametrize(
    "bad_tags",
    [
        {"Environment": "PROD"},
        {"Environment": "生产"},
        {"AppCode": "bad value"},
        {"AppCode": "   "},
    ],
)
def test_batch_bind_rejects_invalid_tag_values(
    seeded_client,
    monkeypatch: pytest.MonkeyPatch,
    bad_tags: dict[str, str],
) -> None:
    cloud_calls: list[str] = []

    def deny_tag(self, *args: Any, **kwargs: Any) -> None:
        cloud_calls.append("tag")

    def deny_untag(self, *args: Any, **kwargs: Any) -> None:
        cloud_calls.append("untag")

    monkeypatch.setattr(AliyunCloudClient, "tag_resources", deny_tag)
    monkeypatch.setattr(AliyunCloudClient, "untag_resources", deny_untag)

    response = seeded_client.post(
        "/api/v1/tags/batch-bind",
        json={
            "resource_ids": ["lb-2zelb0001"],
            "set": bad_tags,
            "apply_cloud": True,
        },
    )
    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_TAG_VALUE"
    assert cloud_calls == []
    slb = seeded_client.get("/api/v1/resources", params={"type": "slb"}).json()
    assert slb["items"][0]["tags"] == {}


def test_batch_bind_apply_cloud_without_credentials_marks_failed_job(
    seeded_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ALIBABA_CLOUD_ACCESS_KEY_ID", "")
    monkeypatch.setenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET", "")
    get_settings.cache_clear()
    db_session.reset_state()

    response = seeded_client.post(
        "/api/v1/tags/batch-bind",
        json={
            "resource_ids": ["i-2zeecs0001"],
            "set": {"BU": "CD", "Environment": "prod"},
            "apply_cloud": True,
        },
    )
    assert response.status_code == 502
    assert response.json()["code"] == "CLOUD_TAG_FAILED"

    page = seeded_client.get("/api/v1/resources", params={"type": "ecs"}).json()
    tags = next(
        item["tags"] for item in page["items"] if item["resource_id"] == "i-2zeecs0001"
    )
    assert "BU" not in tags and "Environment" not in tags

    session = get_session_factory()()
    try:
        jobs = list(
            session.scalars(select(SyncJob).where(SyncJob.job_type == "tag_bind")).all()
        )
    finally:
        session.close()
    assert len(jobs) == 1
    assert jobs[0].status == "failed"
    assert jobs[0].detail is not None and "CLOUD_TAG_FAILED" in jobs[0].detail


def test_batch_bind_apply_cloud_success_writes_cloud_and_closes_job(
    seeded_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[Any, ...]] = []

    def fake_tag_resources(
        self, region_id: str, resource_type: str, resource_ids: list[str], tags: dict[str, str]
    ) -> None:
        calls.append(("tag", region_id, resource_type, list(resource_ids), dict(tags)))

    def fake_untag_resources(
        self, region_id: str, resource_type: str, resource_ids: list[str], tag_keys: list[str]
    ) -> None:
        calls.append(("untag", region_id, resource_type, list(resource_ids), list(tag_keys)))

    monkeypatch.setattr(AliyunCloudClient, "tag_resources", fake_tag_resources)
    monkeypatch.setattr(AliyunCloudClient, "untag_resources", fake_untag_resources)

    response = seeded_client.post(
        "/api/v1/tags/batch-bind",
        json={
            "resource_ids": ["i-2zeecs0001", "i-2zeecs0002"],
            "set": {"BU": "CD"},
            "remove": ["owner"],
            "apply_cloud": True,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["updated"] == 2 and body["failed"] == 0
    assert body["apply_cloud"] is True
    assert body["job_id"] is not None
    assert calls == [
        ("tag", "cn-hangzhou", "ecs", ["i-2zeecs0001", "i-2zeecs0002"], {"BU": "CD"}),
        ("untag", "cn-hangzhou", "ecs", ["i-2zeecs0001", "i-2zeecs0002"], ["owner"]),
    ]

    job = _wait_job(seeded_client, body["job_id"])
    assert job["status"] == "success"
    assert job["job_type"] == "tag_bind"
    assert job["detail"] == "updated=2 failed=0 resources=2"

    page = seeded_client.get("/api/v1/resources", params={"type": "ecs"}).json()
    tags = next(
        item["tags"] for item in page["items"] if item["resource_id"] == "i-2zeecs0001"
    )
    assert tags["BU"] == "CD"


# ---------------------------------------------------------------------------
# 存量标签同步（tag_sync 异步作业）
# ---------------------------------------------------------------------------


def test_tag_sync_pulls_cloud_tags_and_stores_job(
    seeded_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    received: list[str | None] = []
    now = datetime.now(UTC)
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

    def fake_list(self, region_id: str | None = None) -> list[ResourceRecord]:
        received.append(region_id)
        return records

    monkeypatch.setattr(AliyunCloudClient, "list_ecs_instances", fake_list)

    response = seeded_client.post("/api/v1/tags/sync", json={"region_id": "cn-chengdu"})
    assert response.status_code == 202
    job = _wait_job(seeded_client, response.json()["job_id"])
    assert job["status"] == "success", job
    assert job["job_type"] == "tag_sync"
    assert job["detail"] == "resources=2 regions=cn-chengdu"
    assert received == ["cn-chengdu"]

    page = seeded_client.get("/api/v1/resources", params={"region": "cn-chengdu"}).json()
    items = {item["resource_id"]: item for item in page["items"]}
    assert set(items) == {"i-cloud001", "i-cloud002"}
    assert items["i-cloud001"]["tags"]["Environment"] == "prod"
    assert items["i-cloud002"]["tags"] == {"AppCode": "FDE"}


def test_tag_sync_without_credentials_reports_failed_job(
    seeded_client, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ALIBABA_CLOUD_ACCESS_KEY_ID", "")
    monkeypatch.setenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET", "")
    get_settings.cache_clear()
    db_session.reset_state()

    response = seeded_client.post("/api/v1/tags/sync", json={"region_id": "cn-hangzhou"})
    assert response.status_code == 202
    job = _wait_job(seeded_client, response.json()["job_id"])
    assert job["status"] == "failed", job
    assert job["job_type"] == "tag_sync"
    assert job["detail"] is not None and "未配置" in job["detail"]


# ---------------------------------------------------------------------------
# 成本中心树 CRUD
# ---------------------------------------------------------------------------


def test_cost_center_tree_crud_and_validation(seeded_client) -> None:
    initial = seeded_client.get("/api/v1/cost-centers").json()
    assert initial["total"] == 0 and initial["items"] == [] and initial["tree"] == []

    root = seeded_client.post("/api/v1/cost-centers", json={"id": "cc-root", "name": "根中心"})
    assert root.status_code == 201
    assert root.json()["level"] == 1 and root.json()["parent_id"] is None

    assert (
        seeded_client.post(
            "/api/v1/cost-centers",
            json={"id": "cc-a", "name": "二级中心", "parent_id": "cc-root"},
        ).json()["level"]
        == 2
    )
    assert (
        seeded_client.post(
            "/api/v1/cost-centers",
            json={"id": "cc-b", "name": "三级中心", "parent_id": "cc-a"},
        ).json()["level"]
        == 3
    )
    assert (
        seeded_client.post(
            "/api/v1/cost-centers",
            json={"id": "cc-c", "name": "四级中心", "parent_id": "cc-b"},
        ).json()["level"]
        == 4
    )

    too_deep = seeded_client.post(
        "/api/v1/cost-centers", json={"id": "cc-d", "name": "五级中心", "parent_id": "cc-c"}
    )
    assert too_deep.status_code == 422
    assert too_deep.json()["code"] == "INVALID_RANGE"

    orphan = seeded_client.post(
        "/api/v1/cost-centers", json={"id": "cc-x", "name": "孤儿", "parent_id": "missing"}
    )
    assert orphan.status_code == 422
    assert orphan.json()["code"] == "INVALID_ORDER"

    duplicate = seeded_client.post(
        "/api/v1/cost-centers", json={"id": "cc-root", "name": "重复"}
    )
    assert duplicate.status_code == 422
    assert duplicate.json()["code"] == "INVALID_TAG_VALUE"

    listed = seeded_client.get("/api/v1/cost-centers").json()
    assert listed["total"] == 4
    assert [item["id"] for item in listed["items"]] == ["cc-root", "cc-a", "cc-b", "cc-c"]
    assert len(listed["tree"]) == 1
    node = listed["tree"][0]
    chain: list[str] = []
    while node is not None:
        chain.append(node["id"])
        node = node["children"][0] if node["children"] else None
    assert chain == ["cc-root", "cc-a", "cc-b", "cc-c"]

    assert seeded_client.get("/api/v1/cost-centers/cc-b").json()["level"] == 3
    missing = seeded_client.get("/api/v1/cost-centers/missing")
    assert missing.status_code == 404
    assert missing.json()["code"] == "NOT_FOUND"

    cyclic = seeded_client.put(
        "/api/v1/cost-centers/cc-b", json={"name": "三级中心", "parent_id": "cc-c"}
    )
    assert cyclic.status_code == 422 and cyclic.json()["code"] == "INVALID_ORDER"
    self_parent = seeded_client.put(
        "/api/v1/cost-centers/cc-b", json={"name": "三级中心", "parent_id": "cc-b"}
    )
    assert self_parent.status_code == 422 and self_parent.json()["code"] == "INVALID_ORDER"

    moved = seeded_client.put(
        "/api/v1/cost-centers/cc-b",
        json={
            "name": "三级中心改名",
            "parent_id": None,
            "project": "p1",
            "department": "d1",
        },
    )
    assert moved.status_code == 200
    assert moved.json()["level"] == 1 and moved.json()["parent_id"] is None
    assert moved.json()["project"] == "p1" and moved.json()["department"] == "d1"
    assert seeded_client.get("/api/v1/cost-centers/cc-c").json()["level"] == 2
    assert seeded_client.get("/api/v1/cost-centers/cc-a").json()["level"] == 2

    blank_name = seeded_client.put(
        "/api/v1/cost-centers/cc-a", json={"name": " ", "parent_id": "cc-root"}
    )
    assert blank_name.status_code == 422
    assert blank_name.json()["code"] == "INVALID_TAG_VALUE"

    has_child = seeded_client.delete("/api/v1/cost-centers/cc-root")
    assert has_child.status_code == 422
    assert has_child.json()["code"] == "INVALID_ORDER"

    deleted = seeded_client.delete("/api/v1/cost-centers/cc-c")
    assert deleted.status_code == 200
    assert deleted.json() == {"id": "cc-c", "deleted": True}
    assert seeded_client.get("/api/v1/cost-centers/cc-c").status_code == 404
    again = seeded_client.delete("/api/v1/cost-centers/cc-c")
    assert again.status_code == 404 and again.json()["code"] == "NOT_FOUND"


# ---------------------------------------------------------------------------
# 分账规则 CRUD
# ---------------------------------------------------------------------------


def test_allocation_rules_crud_priority_and_filters(seeded_client) -> None:
    for cc_id, name in (("cc-1", "中心一"), ("cc-2", "中心二")):
        created = seeded_client.post("/api/v1/cost-centers", json={"id": cc_id, "name": name})
        assert created.status_code == 201

    manual = seeded_client.post(
        "/api/v1/allocation-rules",
        json={
            "name": "手工规则",
            "cost_center_id": "cc-1",
            "allocation_type": "manual",
            "match_mode": "and",
            "conditions": {
                "account_ids": [],
                "resource_group_ids": ["rg-data"],
                "region_ids": ["cn-hangzhou"],
                "tags": {},
            },
            "priority": 0,
            "enabled": True,
        },
    )
    assert manual.status_code == 201
    manual_id = manual.json()["rule_id"]

    associated = seeded_client.post(
        "/api/v1/allocation-rules",
        json={
            "name": "关联规则",
            "cost_center_id": "cc-2",
            "allocation_type": "associated",
            "conditions": {"account_ids": ["100001"]},
            "priority": 5,
        },
    )
    assert associated.status_code == 201
    associated_id = associated.json()["rule_id"]

    auto = seeded_client.post(
        "/api/v1/allocation-rules",
        json={
            "name": "自动规则",
            "cost_center_id": "cc-1",
            "allocation_type": "auto",
            "match_mode": "or",
            "conditions": {"tags": {"Environment": "prod"}},
            "priority": 99,
        },
    )
    assert auto.status_code == 201
    auto_id = auto.json()["rule_id"]

    listed = seeded_client.get("/api/v1/allocation-rules").json()
    assert listed["total"] == 3
    assert [item["rule_id"] for item in listed["items"]] == [
        manual_id,
        associated_id,
        auto_id,
    ]
    assert [item["name"] for item in listed["items"]] == ["手工规则", "关联规则", "自动规则"]

    by_center = seeded_client.get(
        "/api/v1/allocation-rules", params={"cost_center_id": "cc-2"}
    ).json()
    assert by_center["total"] == 1
    assert by_center["items"][0]["rule_id"] == associated_id

    updated = seeded_client.put(
        f"/api/v1/allocation-rules/{associated_id}",
        json={
            "name": "关联规则v2",
            "cost_center_id": "cc-2",
            "allocation_type": "associated",
            "match_mode": "or",
            "conditions": {"account_ids": ["100001"], "tags": {"CostCenter": "3126"}},
            "priority": 50,
            "enabled": True,
        },
    )
    assert updated.status_code == 200
    updated_body = updated.json()
    assert updated_body["rule_id"] == associated_id
    assert updated_body["name"] == "关联规则v2"
    assert updated_body["priority"] == 50
    assert updated_body["match_mode"] == "or"
    assert updated_body["conditions"] == {
        "account_ids": ["100001"],
        "resource_group_ids": [],
        "region_ids": [],
        "tags": {"CostCenter": "3126"},
    }

    disabled = seeded_client.put(
        f"/api/v1/allocation-rules/{auto_id}",
        json={
            "name": "自动规则",
            "cost_center_id": "cc-1",
            "allocation_type": "auto",
            "match_mode": "or",
            "conditions": {"tags": {"Environment": "prod"}},
            "priority": 99,
            "enabled": False,
        },
    )
    assert disabled.status_code == 200 and disabled.json()["enabled"] is False

    enabled_only = seeded_client.get(
        "/api/v1/allocation-rules", params={"enabled": "true"}
    ).json()
    assert {item["rule_id"] for item in enabled_only["items"]} == {
        manual_id,
        associated_id,
    }
    disabled_only = seeded_client.get(
        "/api/v1/allocation-rules", params={"enabled": "false"}
    ).json()
    assert [item["rule_id"] for item in disabled_only["items"]] == [auto_id]

    missing = seeded_client.get("/api/v1/allocation-rules/not-exist")
    assert missing.status_code == 404 and missing.json()["code"] == "NOT_FOUND"

    deleted = seeded_client.delete(f"/api/v1/allocation-rules/{associated_id}")
    assert deleted.status_code == 200
    assert deleted.json() == {"rule_id": associated_id, "deleted": True}
    assert (
        seeded_client.get(f"/api/v1/allocation-rules/{associated_id}").status_code == 404
    )
    again = seeded_client.delete(f"/api/v1/allocation-rules/{associated_id}")
    assert again.status_code == 404 and again.json()["code"] == "NOT_FOUND"


def test_allocation_rules_reject_invalid_payloads(seeded_client) -> None:
    created = seeded_client.post("/api/v1/cost-centers", json={"id": "cc-1", "name": "中心一"})
    assert created.status_code == 201

    cases = [
        ({"allocation_type": "invalid"}, 422, "INVALID_TAG_VALUE"),
        ({"match_mode": "xor"}, 422, "INVALID_TAG_VALUE"),
        ({"conditions": {}}, 422, "INVALID_TAG_VALUE"),
        ({"priority": -1}, 422, "INVALID_RANGE"),
        ({"conditions": {"tags": {"Environment": "生产"}}}, 422, "INVALID_TAG_VALUE"),
        ({"name": " "}, 422, "INVALID_TAG_VALUE"),
        ({"cost_center_id": "missing"}, 404, "NOT_FOUND"),
    ]
    for overrides, status_code, code in cases:
        response = seeded_client.post(
            "/api/v1/allocation-rules", json=_rule_payload(**overrides)
        )
        assert response.status_code == status_code, overrides
        assert response.json()["code"] == code, overrides

    listed = seeded_client.get("/api/v1/allocation-rules").json()
    assert listed["total"] == 0


# ---------------------------------------------------------------------------
# 分账执行与多维结果
# ---------------------------------------------------------------------------


def test_allocation_execute_and_multidim_results(seeded_client) -> None:
    period = previous_month()
    summary = seeded_client.get("/api/v1/bills/summary", params={"period": period}).json()
    total = Decimal(summary["total"])
    assert total > 0

    for payload in (
        {
            "id": "cc-manual",
            "name": "手工中心",
            "project": "core",
            "department": "平台部",
        },
        {
            "id": "cc-auto",
            "name": "自动中心",
            "project": "infra",
            "department": "数据部",
        },
    ):
        created = seeded_client.post("/api/v1/cost-centers", json=payload)
        assert created.status_code == 201

    manual = seeded_client.post(
        "/api/v1/allocation-rules",
        json={
            "name": "手工指定 3126",
            "cost_center_id": "cc-manual",
            "allocation_type": "manual",
            "conditions": {"tags": {"CostCenter": "3126"}},
            "priority": 0,
        },
    ).json()
    auto = seeded_client.post(
        "/api/v1/allocation-rules",
        json={
            "name": "杭州账号自动归集",
            "cost_center_id": "cc-auto",
            "allocation_type": "auto",
            "match_mode": "and",
            "conditions": {"account_ids": ["100001"], "region_ids": ["cn-hangzhou"]},
            "priority": 99,
        },
    ).json()

    executed = seeded_client.post("/api/v1/allocation/execute", json={"period": period})
    assert executed.status_code == 200
    body = executed.json()
    assert body["period"] == period
    assert body["executed"] is True
    assert body["total"] == summary["total"]
    assert body["allocated"] == summary["total"]
    assert body["unallocated"] == "0.00"
    items = {item["cost_center_id"]: item for item in body["items"]}
    assert set(items) == {"cc-manual", "cc-auto"}
    assert items["cc-manual"]["allocation_type"] == "manual"
    assert items["cc-manual"]["rule_id"] == manual["rule_id"]
    assert items["cc-manual"]["matched"] is True
    assert items["cc-auto"]["allocation_type"] == "auto"
    assert items["cc-auto"]["rule_id"] == auto["rule_id"]
    assert items["cc-auto"]["matched"] is True
    assert sum(Decimal(item["cost"]) for item in body["items"]) == total

    cost_center = seeded_client.get(
        "/api/v1/allocation/result", params={"period": period}
    ).json()
    assert cost_center["executed"] is True
    assert cost_center["dimension"] == "cost_center"
    assert cost_center["total"] == summary["total"]
    labels = {item["key"]: item["label"] for item in cost_center["items"]}
    assert labels == {"cc-manual": "手工中心", "cc-auto": "自动中心"}
    assert sum(Decimal(item["cost"]) for item in cost_center["items"]) == total

    project = seeded_client.get(
        "/api/v1/allocation/result", params={"period": period, "dimension": "project"}
    ).json()
    assert {item["key"] for item in project["items"]} == {"core", "infra"}

    department = seeded_client.get(
        "/api/v1/allocation/result", params={"period": period, "dimension": "department"}
    ).json()
    assert {item["key"] for item in department["items"]} == {"平台部", "数据部"}

    environment = seeded_client.get(
        "/api/v1/allocation/result", params={"period": period, "dimension": "environment"}
    ).json()
    assert {item["key"] for item in environment["items"]} == {"prod", "staging", "未分配"}

    alias = seeded_client.get(
        "/api/v1/allocation/result", params={"period": period, "group_by": "environment"}
    ).json()
    assert alias["dimension"] == "environment"
    assert alias["items"] == environment["items"]

    bad_dim = seeded_client.get(
        "/api/v1/allocation/result", params={"period": period, "dimension": "region"}
    )
    assert bad_dim.status_code == 422
    assert bad_dim.json()["code"] == "INVALID_TAG_VALUE"

    empty_result = seeded_client.get(
        "/api/v1/allocation/result", params={"period": "2020-01"}
    ).json()
    assert empty_result["executed"] is False
    assert empty_result["items"] == []
    assert empty_result["total"] == "0.00"

    no_bills = seeded_client.post("/api/v1/allocation/execute", json={"period": "2020-01"})
    assert no_bills.status_code == 409
    assert no_bills.json()["code"] == "BILL_NOT_SYNCED"

    bad_period = seeded_client.post(
        "/api/v1/allocation/execute", json={"period": "2026-13"}
    )
    assert bad_period.status_code == 422
    assert bad_period.json()["code"] == "VALIDATION_ERROR"


# ---------------------------------------------------------------------------
# 共享资源分摊
# ---------------------------------------------------------------------------


def test_shared_split_equal_distributes_and_conserves_cents(seeded_client) -> None:
    response = seeded_client.post(
        "/api/v1/allocation/shared-split",
        json={
            "period": "2026-11",
            "resource_id": "cen-001",
            "product_code": "cen",
            "cost": "10.00",
            "method": "equal",
            "targets": [
                {"cost_center_id": "cc-a", "name": "A"},
                {"cost_center_id": "cc-b"},
                {"cost_center_id": "cc-c"},
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["split_id"]
    assert body["period"] == "2026-11"
    assert body["resource_id"] == "cen-001"
    assert body["product_code"] == "cen"
    assert body["method"] == "equal"
    assert body["total"] == "10.00" and body["cost"] == "10.00"
    assert body["ratios"] == {"cc-a": "33.33", "cc-b": "33.33", "cc-c": "33.33"}
    items = body["items"]
    assert [item["cost_center_id"] for item in items] == ["cc-a", "cc-b", "cc-c"]
    assert [item["name"] for item in items] == ["A", "cc-b", "cc-c"]
    assert [item["cost"] for item in items] == ["3.34", "3.33", "3.33"]
    assert [item["share"] for item in items] == ["33.40", "33.30", "33.30"]
    assert [item["ratio"] for item in items] == ["33.33", "33.33", "33.33"]
    assert all(item["usage"] is None for item in items)


def test_shared_split_usage_proportional(seeded_client) -> None:
    response = seeded_client.post(
        "/api/v1/allocation/shared-split",
        json={
            "period": "2026-11",
            "resource_id": "sls-001",
            "product_code": "sls",
            "cost": "100.00",
            "method": "usage",
            "targets": [
                {"cost_center_id": "cc-a", "name": "A", "usage": "1"},
                {"cost_center_id": "cc-b", "name": "B", "usage": "3"},
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["method"] == "usage"
    assert body["ratios"] == {"cc-a": "25.00", "cc-b": "75.00"}
    assert [item["cost"] for item in body["items"]] == ["25.00", "75.00"]
    assert [item["share"] for item in body["items"]] == ["25.00", "75.00"]
    assert [item["ratio"] for item in body["items"]] == ["25.00", "75.00"]
    assert [item["usage"] for item in body["items"]] == ["1", "3"]


def test_shared_split_custom_ratios_persist_json(seeded_client) -> None:
    for cc_id, name in (("cc-a", "中心A"), ("cc-b", "中心B")):
        created = seeded_client.post(
            "/api/v1/cost-centers", json={"id": cc_id, "name": name}
        )
        assert created.status_code == 201

    response = seeded_client.post(
        "/api/v1/allocation/shared-split",
        json={
            "period": "2026-11",
            "resource_id": "sls-001",
            "product_code": "sls",
            "cost": "50.00",
            "method": "custom",
            "ratios": {"cc-a": "30", "cc-b": "70"},
            "targets": [{"cost_center_id": "cc-a"}, {"cost_center_id": "cc-b"}],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["method"] == "custom"
    assert body["ratios"] == {"cc-a": "30.00", "cc-b": "70.00"}
    assert [item["name"] for item in body["items"]] == ["中心A", "中心B"]
    assert [item["cost"] for item in body["items"]] == ["15.00", "35.00"]
    assert [item["ratio"] for item in body["items"]] == ["30.00", "70.00"]

    session = get_session_factory()()
    try:
        row = session.get(SharedSplitModel, body["split_id"])
        assert row is not None
        assert row.method == "custom"
        assert row.period == "2026-11"
        assert row.ratios == {"cc-a": "30.00", "cc-b": "70.00"}
        raw = session.execute(
            text("SELECT ratios FROM shared_splits WHERE split_id = :sid"),
            {"sid": body["split_id"]},
        ).scalar_one()
    finally:
        session.close()
    assert json.loads(raw) == {"cc-a": "30.00", "cc-b": "70.00"}


def test_shared_split_custom_ratio_from_targets(seeded_client) -> None:
    response = seeded_client.post(
        "/api/v1/allocation/shared-split",
        json={
            "cost": "80.00",
            "method": "custom",
            "targets": [
                {"cost_center_id": "cc-a", "name": "A", "ratio": "0.25"},
                {"cost_center_id": "cc-b", "name": "B", "ratio": "0.75"},
            ],
        },
    )
    assert response.status_code == 200
    body = response.json()
    today = date.today()
    assert body["period"] == f"{today.year:04d}-{today.month:02d}"
    assert body["ratios"] == {"cc-a": "25.00", "cc-b": "75.00"}
    assert [item["cost"] for item in body["items"]] == ["20.00", "60.00"]
    assert [item["share"] for item in body["items"]] == ["25.00", "75.00"]
    assert [item["ratio"] for item in body["items"]] == ["25.00", "75.00"]


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        (
            {
                "cost": "10.00",
                "method": "random",
                "targets": [{"cost_center_id": "cc-a"}],
            },
            "INVALID_TAG_VALUE",
        ),
        (
            {
                "cost": "10.00",
                "method": "custom",
                "ratios": {"cc-a": "30", "cc-b": "60"},
                "targets": [{"cost_center_id": "cc-a"}, {"cost_center_id": "cc-b"}],
            },
            "INVALID_RANGE",
        ),
        (
            {
                "cost": "-1.00",
                "method": "equal",
                "targets": [{"cost_center_id": "cc-a"}],
            },
            "INVALID_RANGE",
        ),
        (
            {
                "cost": "10.00",
                "method": "usage",
                "targets": [
                    {"cost_center_id": "cc-a", "usage": "0"},
                    {"cost_center_id": "cc-b", "usage": "0"},
                ],
            },
            "INVALID_RANGE",
        ),
        (
            {
                "cost": "10.00",
                "method": "usage",
                "targets": [{"cost_center_id": "cc-a"}],
            },
            "INVALID_RANGE",
        ),
    ],
)
def test_shared_split_rejects_invalid_payloads(
    seeded_client, payload: dict[str, Any], code: str
) -> None:
    response = seeded_client.post("/api/v1/allocation/shared-split", json=payload)
    assert response.status_code == 422
    assert response.json()["code"] == code


def test_shared_split_validates_schema(seeded_client) -> None:
    bad_period = seeded_client.post(
        "/api/v1/allocation/shared-split",
        json={
            "period": "2026-13",
            "cost": "10.00",
            "method": "equal",
            "targets": [{"cost_center_id": "cc-a"}],
        },
    )
    assert bad_period.status_code == 422
    assert bad_period.json()["code"] == "VALIDATION_ERROR"

    empty_targets = seeded_client.post(
        "/api/v1/allocation/shared-split",
        json={"cost": "10.00", "method": "equal", "targets": []},
    )
    assert empty_targets.status_code == 422
    assert empty_targets.json()["code"] == "VALIDATION_ERROR"
