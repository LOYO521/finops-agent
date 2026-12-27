"""Agent 分析 API 与 SSE 回放（AC-05）。"""

from __future__ import annotations

import time
from datetime import date, timedelta
from decimal import Decimal

from finops.domain.shared.period import previous_month


def _wait_finished(client, run_id: str, timeout: float = 30.0) -> dict:
    deadline = time.time() + timeout
    body: dict = {}
    while time.time() < deadline:
        body = client.get(f"/api/v1/analysis/runs/{run_id}").json()
        if body["status"] != "running":
            return body
        time.sleep(0.2)
    raise AssertionError(f"分析任务未在 {timeout}s 内结束: {body}")


def test_run_persists_events_and_result(seeded_client) -> None:
    period = previous_month()
    created = seeded_client.post(
        "/api/v1/analysis/runs",
        json={"question": f"{period} 哪些部门成本超支，有优化建议吗？"},
    )
    assert created.status_code == 202
    run_id = created.json()["run_id"]

    body = _wait_finished(seeded_client, run_id)
    assert body["status"] == "done"
    names = [event["event"] for event in body["events"]]
    assert names[0] == "plan"
    assert "tool" in names and "delta" in names and "done" in names
    assert [event["seq"] for event in body["events"]] == list(range(len(body["events"])))

    result = body["result"]
    assert result["tool_calls"] >= 2
    assert result["evidence"]
    assert "总成本" in result["answer_markdown"]


def test_stream_emits_sse_frames(seeded_client) -> None:
    created = seeded_client.post("/api/v1/analysis/runs", json={"question": "最近的成本构成与异常"})
    run_id = created.json()["run_id"]

    with seeded_client.stream("GET", f"/api/v1/analysis/runs/{run_id}/stream") as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        text = "".join(response.iter_text())

    assert "event: plan" in text
    assert "event: done" in text


def test_unknown_run_returns_404(seeded_client) -> None:
    response = seeded_client.get("/api/v1/analysis/runs/not-exist")
    assert response.status_code == 404
    assert response.json()["code"] == "RUN_NOT_FOUND"


def test_daily_anomalies_endpoint_locates_spike_days(seeded_client) -> None:
    today = date.today()
    spike_day = today - timedelta(days=7)
    period = f"{spike_day.year:04d}-{spike_day.month:02d}"

    response = seeded_client.get(
        "/api/v1/analysis/anomalies/daily",
        params={"period": period, "dimension": "product"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["period"] == period
    assert body["dimension"] == "product"
    assert body["mom_threshold_pct"] == "30"
    assert body["sigma_threshold"] == "3"

    anomalies = body["anomalies"]
    assert anomalies
    spike = next(
        item
        for item in anomalies
        if item["date"] == spike_day.isoformat() and item["key"] == "ecs"
    )
    assert spike["product_code"] == "ecs"
    assert spike["product_name"] == "云服务器 ECS"
    assert spike["instance_id"] == "i-2zeecs0001"
    assert {"mom", "sigma"} <= set(spike["triggers"])
    assert "日环比" in spike["reason"]
    assert "基线" in spike["reason"]
    assert Decimal(spike["delta_pct"]) > Decimal("30")
    assert Decimal(spike["actual"]) > Decimal(spike["baseline_avg"]) * Decimal("2")
    assert Decimal(spike["sigma"]) > Decimal("3")

    inst_response = seeded_client.get(
        "/api/v1/analysis/anomalies/daily",
        params={"period": period, "dimension": "instance"},
    )
    assert inst_response.status_code == 200
    inst_body = inst_response.json()
    assert inst_body["dimension"] == "instance"
    spike_inst = next(
        item
        for item in inst_body["anomalies"]
        if item["date"] == spike_day.isoformat() and item["key"] == "i-2zeecs0001"
    )
    assert spike_inst["instance_id"] == "i-2zeecs0001"
    assert spike_inst["product_code"] == "ecs"

    quiet = seeded_client.get(
        "/api/v1/analysis/anomalies/daily",
        params={
            "period": period,
            "mom_threshold_pct": "9999",
            "sigma_threshold": "9999",
        },
    )
    assert quiet.status_code == 200
    quiet_body = quiet.json()
    assert quiet_body["anomalies"] == []
    assert quiet_body["mom_threshold_pct"] == "9999"
    assert quiet_body["sigma_threshold"] == "9999"


def test_daily_anomalies_error_paths(seeded_client) -> None:
    today = date.today()
    current = f"{today.year:04d}-{today.month:02d}"

    bad_dim = seeded_client.get(
        "/api/v1/analysis/anomalies/daily",
        params={"period": current, "dimension": "tag"},
    )
    assert bad_dim.status_code == 422
    assert bad_dim.json()["code"] == "INVALID_DIMENSION"

    missing = seeded_client.get(
        "/api/v1/analysis/anomalies/daily",
        params={"period": "2020-01"},
    )
    assert missing.status_code == 409
    body = missing.json()
    assert body["code"] == "BILL_NOT_SYNCED"
    assert body["message"] == "该账期尚未同步账单，请先执行 make sync"
    assert body["request_id"]

    bad_period = seeded_client.get(
        "/api/v1/analysis/anomalies/daily",
        params={"period": "2026-13"},
    )
    assert bad_period.status_code == 422
    assert bad_period.json()["code"] == "VALIDATION_ERROR"

    zero_threshold = seeded_client.get(
        "/api/v1/analysis/anomalies/daily",
        params={"period": current, "sigma_threshold": "0"},
    )
    assert zero_threshold.status_code == 422
    assert zero_threshold.json()["code"] == "VALIDATION_ERROR"
