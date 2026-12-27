"""资源 API 契约（AC-02）。"""

from __future__ import annotations


def test_resource_page_returns_tags(seeded_client) -> None:
    response = seeded_client.get("/api/v1/resources", params={"page": 1, "page_size": 4})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 10
    assert len(body["items"]) == 4
    assert body["page"] == 1
    assert body["page_size"] == 4
    assert all(isinstance(item["tags"], dict) for item in body["items"])


def test_resource_type_filter(seeded_client) -> None:
    body = seeded_client.get("/api/v1/resources", params={"type": "rds"}).json()
    assert body["total"] == 2
    assert all(item["resource_type"] == "rds" for item in body["items"])


def test_idle_endpoint_has_reason_and_evidence(seeded_client) -> None:
    response = seeded_client.get("/api/v1/resources/idle", params={"cpu_threshold": 5})
    assert response.status_code == 200
    body = response.json()
    assert body["rules_applied"] >= 5
    assert body["items"]
    for item in body["items"]:
        assert item["reason"]
        assert item["evidence"]
