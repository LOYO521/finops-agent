"""优化规则与优化任务 API：扫描、幂等任务、状态机与错误路径。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from finops.domain.shared.period import previous_month

RULE_CODES = {
    "IDLE_INSTANCE",
    "RIGHTSIZING",
    "UNMOUNTED_DISK",
    "IDLE_EIP",
    "PRICING_CONVERT",
    "SPOT_REPLACE",
    "SNAPSHOT_REDUNDANT",
    "TEMP_EXPIRED",
}


def _find_finding(findings: list[dict], rule_code: str, resource_id: str) -> dict:
    return next(
        item
        for item in findings
        if item["rule_code"] == rule_code and item["resource_id"] == resource_id
    )


def _find_task(tasks: list[dict], rule_code: str, resource_id: str) -> dict:
    return next(
        item
        for item in tasks
        if item["rule_code"] == rule_code and item["resource_id"] == resource_id
    )


def test_optimization_rules_lists_eight_rules(seeded_client) -> None:
    response = seeded_client.get("/api/v1/optimization/rules")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 8
    assert {item["code"] for item in body["items"]} == RULE_CODES

    by_code = {item["code"]: item for item in body["items"]}
    idle = by_code["IDLE_INSTANCE"]
    assert idle["risk_level"] == "mid"
    assert idle["window_days"] == 14
    assert idle["saving_ratio"] == "0.8"
    assert idle["doc_id"] == "bd456d8fc556855d"
    assert "停机" in idle["action"]
    assert idle["resource_types"] == ["ecs", "rds"]
    assert len(idle["conditions"]) == 2
    assert {condition["field"] for condition in idle["conditions"]} == {
        "cpu_avg_pct",
        "cpu_low_days",
    }

    temp = by_code["TEMP_EXPIRED"]
    assert temp["window_days"] == 0
    assert temp["resource_types"] == []
    assert any(
        condition["field"] == "expire_at" and condition["op"] == "<"
        for condition in temp["conditions"]
    )
    for item in body["items"]:
        assert isinstance(item["saving_ratio"], str)
        assert item["risk_level"] in ("high", "mid", "low")
        assert item["doc_id"]


def test_optimization_scan_creates_then_updates_tasks(seeded_client) -> None:
    period = previous_month()
    response = seeded_client.post("/api/v1/optimization/scan", json={"period": period})
    assert response.status_code == 200
    body = response.json()

    assert body["period"] == period
    assert body["rules_applied"] == 8
    assert body["scanned_resources"] == 10
    assert body["batches"] == 1
    assert isinstance(body["duration_ms"], int) and body["duration_ms"] >= 0
    assert body["matched_findings"] == 9
    assert body["tasks_created"] == 9
    assert body["tasks_updated"] == 0

    findings = body["findings"]
    assert {(item["rule_code"], item["resource_id"]) for item in findings} == {
        ("PRICING_CONVERT", "i-2zeecs0001"),
        ("IDLE_INSTANCE", "i-2zeecs0002"),
        ("RIGHTSIZING", "i-2zeecs0002"),
        ("IDLE_INSTANCE", "i-2zeecs0003"),
        ("IDLE_INSTANCE", "i-2zeecs0004"),
        ("SPOT_REPLACE", "i-2zeecs0004"),
        ("RIGHTSIZING", "rm-2zerds0001"),
        ("TEMP_EXPIRED", "oss-archive-demo"),
        ("IDLE_EIP", "eip-2zeeip0001"),
    }

    # 无账单明细时使用资源月成本兜底，金额精确可复算
    assert _find_finding(findings, "IDLE_INSTANCE", "i-2zeecs0003")["impact_amount"] == "144.00"
    assert _find_finding(findings, "IDLE_INSTANCE", "i-2zeecs0004")["impact_amount"] == "76.00"
    assert _find_finding(findings, "SPOT_REPLACE", "i-2zeecs0004")["impact_amount"] == "71.25"
    assert _find_finding(findings, "TEMP_EXPIRED", "oss-archive-demo")["impact_amount"] == "30.00"
    assert Decimal(_find_finding(findings, "IDLE_EIP", "eip-2zeeip0001")["impact_amount"]) > 0

    today_text = date.today().isoformat()
    for finding in findings:
        assert finding["problem"]
        assert finding["action"]
        assert finding["risk_level"] in ("high", "mid", "low")
        assert finding["doc_id"]
        assert finding["currency"] == "CNY"
        evidence = finding["evidence"]
        assert evidence["rule_code"] == finding["rule_code"]
        assert evidence["as_of"] == today_text
        assert evidence["conditions"]

    tasks = body["tasks"]
    assert len(tasks) == 9
    assert all(task["status"] == "pending" for task in tasks)
    assert all(task["status_label"] == "待处理" for task in tasks)
    assert all(task["period"] == period for task in tasks)
    assert all(task["ignore_reason"] is None for task in tasks)
    assert all(task["created_at"] and task["updated_at"] for task in tasks)
    temp_task = _find_task(tasks, "TEMP_EXPIRED", "oss-archive-demo")
    assert temp_task["impact_amount"] == "30.00"
    assert temp_task["recommendation"] == "通知 owner 清理"

    # 再次扫描：待处理任务刷新为 updated，不重复创建
    again = seeded_client.post("/api/v1/optimization/scan", json={"period": period})
    assert again.status_code == 200
    again_body = again.json()
    assert again_body["tasks_created"] == 0
    assert again_body["tasks_updated"] == 9
    assert again_body["matched_findings"] == 9
    assert len(again_body["tasks"]) == 9

    # 终态任务不再被重开或刷新
    done_id = _find_task(tasks, "IDLE_EIP", "eip-2zeeip0001")["task_id"]
    ignored_id = temp_task["task_id"]
    patched_done = seeded_client.patch(
        f"/api/v1/optimization/tasks/{done_id}", json={"status": "done"}
    )
    assert patched_done.status_code == 200
    assert patched_done.json()["status"] == "done"
    patched_ignored = seeded_client.patch(
        f"/api/v1/optimization/tasks/{ignored_id}",
        json={"status": "ignored", "ignore_reason": "临时资源已下线"},
    )
    assert patched_ignored.status_code == 200

    third = seeded_client.post("/api/v1/optimization/scan", json={"period": period})
    assert third.status_code == 200
    third_body = third.json()
    assert third_body["tasks_created"] == 0
    assert third_body["tasks_updated"] == 7
    assert _find_task(third_body["tasks"], "IDLE_EIP", "eip-2zeeip0001")["status"] == "done"
    assert _find_task(third_body["tasks"], "TEMP_EXPIRED", "oss-archive-demo")["status"] == (
        "ignored"
    )
    assert _find_task(third_body["tasks"], "TEMP_EXPIRED", "oss-archive-demo")[
        "ignore_reason"
    ] == "临时资源已下线"


def test_optimization_task_list_filters_and_update(seeded_client) -> None:
    period = previous_month()
    seeded_client.post("/api/v1/optimization/scan", json={"period": period})

    listing = seeded_client.get(
        "/api/v1/optimization/tasks", params={"status": "pending", "period": period}
    )
    assert listing.status_code == 200
    body = listing.json()
    assert body["total"] == 9
    assert len(body["items"]) == 9
    assert all(item["status"] == "pending" for item in body["items"])

    by_rule = seeded_client.get(
        "/api/v1/optimization/tasks", params={"rule_code": "idle_instance"}
    )
    assert by_rule.status_code == 200
    rule_body = by_rule.json()
    assert rule_body["total"] == 3
    assert {item["resource_id"] for item in rule_body["items"]} == {
        "i-2zeecs0002",
        "i-2zeecs0003",
        "i-2zeecs0004",
    }
    assert all(item["rule_code"] == "IDLE_INSTANCE" for item in rule_body["items"])

    target = next(
        item for item in body["items"] if item["resource_id"] == "oss-archive-demo"
    )
    task_id = target["task_id"]

    single = seeded_client.get(f"/api/v1/optimization/tasks/{task_id}")
    assert single.status_code == 200
    assert single.json()["task_id"] == task_id

    assigned = seeded_client.patch(
        f"/api/v1/optimization/tasks/{task_id}", json={"owner": "alice"}
    )
    assert assigned.status_code == 200
    assert assigned.json()["owner"] == "alice"
    assert assigned.json()["status"] == "pending"
    assert assigned.json()["updated_at"] >= target["updated_at"]

    by_owner = seeded_client.get(
        "/api/v1/optimization/tasks", params={"owner": " alice "}
    )
    assert by_owner.status_code == 200
    assert by_owner.json()["total"] == 1
    assert by_owner.json()["items"][0]["task_id"] == task_id

    # 忽略必须带理由
    rejected = seeded_client.patch(
        f"/api/v1/optimization/tasks/{task_id}", json={"status": "ignored"}
    )
    assert rejected.status_code == 422
    rejected_body = rejected.json()
    assert rejected_body["code"] == "VALIDATION_ERROR"
    assert "ignore_reason" in rejected_body["message"]

    ignored = seeded_client.patch(
        f"/api/v1/optimization/tasks/{task_id}",
        json={"status": "ignored", "ignore_reason": "  已下线  "},
    )
    assert ignored.status_code == 200
    ignored_body = ignored.json()
    assert ignored_body["status"] == "ignored"
    assert ignored_body["status_label"] == "已忽略"
    assert ignored_body["ignore_reason"] == "已下线"

    # 终态不可再流转
    terminal = seeded_client.patch(
        f"/api/v1/optimization/tasks/{task_id}", json={"status": "done"}
    )
    assert terminal.status_code == 422
    assert terminal.json()["code"] == "VALIDATION_ERROR"
    assert "任务状态不能从 ignored 变更为 done" in terminal.json()["message"]

    cleared = seeded_client.patch(
        f"/api/v1/optimization/tasks/{task_id}", json={"owner": ""}
    )
    assert cleared.status_code == 200
    assert cleared.json()["owner"] is None


def test_optimization_error_paths(seeded_client) -> None:
    missing = seeded_client.get("/api/v1/optimization/tasks/not-exist")
    assert missing.status_code == 404
    assert missing.json()["code"] == "NOT_FOUND"
    assert missing.json()["message"] == "优化任务不存在: not-exist"

    patch_missing = seeded_client.patch(
        "/api/v1/optimization/tasks/not-exist", json={"status": "done"}
    )
    assert patch_missing.status_code == 404
    assert patch_missing.json()["code"] == "NOT_FOUND"

    bad_status = seeded_client.get(
        "/api/v1/optimization/tasks", params={"status": "archived"}
    )
    assert bad_status.status_code == 422
    assert bad_status.json()["code"] == "VALIDATION_ERROR"
    assert "未知任务状态: archived" in bad_status.json()["message"]

    bad_limit = seeded_client.get("/api/v1/optimization/tasks", params={"limit": 0})
    assert bad_limit.status_code == 422
    assert bad_limit.json()["code"] == "VALIDATION_ERROR"

    bad_period_list = seeded_client.get(
        "/api/v1/optimization/tasks", params={"period": "2026-13"}
    )
    assert bad_period_list.status_code == 422
    assert bad_period_list.json()["code"] == "INVALID_PERIOD"

    bad_scan = seeded_client.post("/api/v1/optimization/scan", json={"period": "2026-13"})
    assert bad_scan.status_code == 422
    assert bad_scan.json()["code"] == "INVALID_PERIOD"


def test_optimization_endpoints_require_api_key(client) -> None:
    anonymous = client.get("/api/v1/optimization/rules", headers={"X-API-Key": ""})
    assert anonymous.status_code == 401
    assert anonymous.json()["code"] == "UNAUTHORIZED"
