"""预算与预算告警 API：CRUD、三级评估、通知跳过与错误路径。"""

from __future__ import annotations

from decimal import Decimal

from finops.domain.shared.period import previous_month


def _create_budget(
    client,
    period: str,
    *,
    scope_type: str = "cost_center",
    scope_value: str = "3126",
    amount: str = "1",
    owner: str = "alice",
):
    return client.post(
        "/api/v1/budgets",
        json={
            "scope_type": scope_type,
            "scope_value": scope_value,
            "period": period,
            "amount": amount,
            "owner": owner,
        },
    )


def test_budget_crud_and_evaluate_skips_unconfigured_channels(seeded_client) -> None:
    period = previous_month()

    created = _create_budget(seeded_client, period)
    assert created.status_code == 201
    budget = created.json()
    assert budget["scope_type"] == "cost_center"
    assert budget["scope_value"] == "3126"
    assert budget["period"] == period
    assert budget["amount"] == "1.00"
    assert budget["currency"] == "CNY"
    assert budget["owner"] == "alice"
    assert budget["thresholds"] == [50, 80, 100]
    assert budget["budget_id"]

    # 同范围同账期重复创建复用 budget_id
    duplicate = _create_budget(seeded_client, period)
    assert duplicate.status_code == 201
    assert duplicate.json()["budget_id"] == budget["budget_id"]
    assert duplicate.json()["amount"] == "1.00"

    evaluated = seeded_client.post(
        "/api/v1/budgets/evaluate", json={"period": period}
    )
    assert evaluated.status_code == 200
    result = evaluated.json()
    assert result["period"] == period
    assert result["total_budgets"] == 1
    assert result["triggered"] == 1
    assert len(result["alerts"]) == 1
    alert = result["alerts"][0]
    assert alert["budget_id"] == budget["budget_id"]
    assert alert["scope_type"] == "cost_center"
    assert alert["scope_value"] == "3126"
    assert alert["period"] == period
    assert alert["threshold_pct"] == 100
    assert alert["level"] == "exceeded"
    assert alert["level_label"] == "已超支"
    assert alert["amount"] == "1.00"
    assert Decimal(alert["spent"]) > 0
    assert Decimal(alert["usage_pct"]) > 100
    assert "（已超支）" in alert["message"]
    assert "@alice" in alert["message"]
    assert alert["owner"] == "alice"
    assert alert["notified_at"] is not None

    channels = {item["channel"]: item for item in alert["channels"]}
    assert set(channels) == {"dingtalk", "webhook", "email"}
    assert all(item["skipped"] is True and item["ok"] is False for item in channels.values())
    assert channels["dingtalk"]["detail"] == "未配置钉钉 Webhook"
    assert channels["webhook"]["detail"] == "未配置 Webhook"
    assert channels["email"]["detail"] == "未配置 SMTP 或收件人"

    # 重复评估不重复触发也不重复通知
    again = seeded_client.post("/api/v1/budgets/evaluate", json={"period": period})
    assert again.status_code == 200
    again_body = again.json()
    assert again_body["triggered"] == 0
    assert len(again_body["alerts"]) == 1
    assert again_body["alerts"][0]["alert_id"] == alert["alert_id"]

    budgets = seeded_client.get("/api/v1/budgets", params={"period": period})
    assert budgets.status_code == 200
    assert budgets.json()["period"] == period
    assert budgets.json()["total"] == 1
    assert budgets.json()["items"][0]["budget_id"] == budget["budget_id"]

    alerts = seeded_client.get("/api/v1/budgets/alerts", params={"period": period})
    assert alerts.status_code == 200
    assert alerts.json()["period"] == period
    assert alerts.json()["total"] == 1
    assert alerts.json()["items"][0]["alert_id"] == alert["alert_id"]

    updated = seeded_client.put(
        f"/api/v1/budgets/{budget['budget_id']}",
        json={"amount": "1000000", "owner": "bob", "thresholds": [50, 80]},
    )
    assert updated.status_code == 200
    updated_body = updated.json()
    assert updated_body["amount"] == "1000000.00"
    assert updated_body["owner"] == "bob"
    assert updated_body["thresholds"] == [50, 80]
    # SQLite 回读为 naive 时间，仅比较到秒级即可
    assert updated_body["created_at"].startswith(budget["created_at"][:19])
    assert updated_body["updated_at"] is not None

    deleted = seeded_client.delete(f"/api/v1/budgets/{budget['budget_id']}")
    assert deleted.status_code == 200
    assert deleted.json() == {"budget_id": budget["budget_id"], "deleted": True}

    empty = seeded_client.get("/api/v1/budgets", params={"period": period})
    assert empty.json()["total"] == 0

    missing_delete = seeded_client.delete(f"/api/v1/budgets/{budget['budget_id']}")
    assert missing_delete.status_code == 404
    assert missing_delete.json()["code"] == "NOT_FOUND"
    assert missing_delete.json()["message"] == f"预算不存在: {budget['budget_id']}"


def test_budget_validation_error_paths(seeded_client) -> None:
    period = previous_month()

    zero = _create_budget(seeded_client, period, amount="0")
    assert zero.status_code == 422
    assert zero.json()["code"] == "INVALID_RANGE"
    assert zero.json()["message"] == "预算金额必须大于 0"

    bad_thresholds = seeded_client.post(
        "/api/v1/budgets",
        json={
            "scope_type": "cost_center",
            "scope_value": "3126",
            "period": period,
            "amount": "100",
            "thresholds": [80, 50],
        },
    )
    assert bad_thresholds.status_code == 422
    assert bad_thresholds.json()["code"] == "INVALID_RANGE"
    assert bad_thresholds.json()["message"] == "预算阈值必须严格升序"

    bad_scope_type = _create_budget(seeded_client, period, scope_type="team")
    assert bad_scope_type.status_code == 422
    assert bad_scope_type.json()["code"] == "VALIDATION_ERROR"
    assert "不支持的预算范围类型: team" in bad_scope_type.json()["message"]

    bad_scope_value = _create_budget(seeded_client, period, scope_value="   ")
    assert bad_scope_value.status_code == 422
    assert bad_scope_value.json()["code"] == "VALIDATION_ERROR"
    assert bad_scope_value.json()["message"] == "预算范围值不能为空"

    bad_period = _create_budget(seeded_client, "2026-13")
    assert bad_period.status_code == 422
    assert bad_period.json()["code"] == "INVALID_PERIOD"

    bad_list_period = seeded_client.get(
        "/api/v1/budgets", params={"period": "2026-13"}
    )
    assert bad_list_period.status_code == 422
    assert bad_list_period.json()["code"] == "INVALID_PERIOD"

    missing_update = seeded_client.put(
        "/api/v1/budgets/not-exist", json={"owner": "alice"}
    )
    assert missing_update.status_code == 404
    assert missing_update.json()["code"] == "NOT_FOUND"
    assert missing_update.json()["message"] == "预算不存在: not-exist"


def test_budget_evaluate_requires_synced_bill_and_rejects_bad_period(seeded_client) -> None:
    unsynced = seeded_client.post(
        "/api/v1/budgets/evaluate", json={"period": "2020-01"}
    )
    assert unsynced.status_code == 409
    body = unsynced.json()
    assert body["code"] == "BILL_NOT_SYNCED"
    assert body["message"] == (
        "账期 2020-01 尚未同步账单，请先执行 make sync 或 make seed"
    )
    assert body["request_id"]

    bad_period = seeded_client.post(
        "/api/v1/budgets/evaluate", json={"period": "2026-13"}
    )
    assert bad_period.status_code == 422
    assert bad_period.json()["code"] == "INVALID_PERIOD"


def test_budgets_require_api_key(client) -> None:
    anonymous = client.get("/api/v1/budgets", headers={"X-API-Key": ""})
    assert anonymous.status_code == 401
    assert anonymous.json()["code"] == "UNAUTHORIZED"
