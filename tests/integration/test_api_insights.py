"""技术透视 API 集成测试（overview / rag-trace / plan-preview / runs）。"""

from __future__ import annotations

import time
from typing import Any

from finops.db.milvus.client import MilvusUnavailable
from finops.domain.shared.period import previous_month


def _fake_trace(query: str, top_k: int = 5) -> dict[str, Any]:
    selected = [
        {
            "recall_rank": 1,
            "rerank_rank": 1,
            "chunk_id": "c-1",
            "score": 0.91,
            "source": "finops-basics.md",
            "title": "闲置资源治理",
            "url": "",
            "chunk_index": 0,
            "text_length": 12,
            "excerpt": "关闭空转实例",
            "text": "关闭长期空转的 ECS 实例。",
        }
    ]
    dropped = [
        {
            "recall_rank": 2,
            "chunk_id": "c-2",
            "score": 0.4,
            "source": "finops-basics.md",
            "title": "标签规范",
            "url": "",
            "chunk_index": 1,
            "text_length": 8,
            "excerpt": "标签规范",
            "drop_reason": "Top-K 已满",
        }
    ]
    recall_hits = [
        {key: value for key, value in selected[0].items() if key not in {"rerank_rank", "text"}},
        dict(dropped[0]),
    ]
    return {
        "query": query,
        "top_k": top_k,
        "embedding": {
            "provider": "hash",
            "model": "hash-embedder",
            "dim": 1024,
            "degraded": True,
        },
        "recall": {
            "method": "vector_search",
            "index": "IVF_FLAT",
            "metric": "COSINE",
            "nprobe": 16,
            "limit": top_k * 2,
            "total": len(recall_hits),
            "hits": recall_hits,
        },
        "rerank": {
            "method": "rule_diversity",
            "rule": f"按召回分数降序，同一来源最多保留 2 条，截取 Top-{top_k}",
            "max_per_source": 2,
            "top_k": top_k,
            "selected": selected,
            "dropped": dropped,
        },
    }


def _patch_trace(monkeypatch, *, fail: Exception | None = None) -> list[tuple[str, int]]:
    calls: list[tuple[str, int]] = []

    async def fake_trace(query: str, top_k: int = 5) -> dict[str, Any]:
        calls.append((query, top_k))
        if fail is not None:
            raise fail
        return _fake_trace(query, top_k)

    monkeypatch.setattr("finops.rag.retriever.trace", fake_trace)
    return calls


def _wait_finished(client, run_id: str, timeout: float = 30.0) -> dict:
    deadline = time.time() + timeout
    body: dict = {}
    while time.time() < deadline:
        body = client.get(f"/api/v1/analysis/runs/{run_id}").json()
        if body["status"] != "running":
            return body
        time.sleep(0.2)
    raise AssertionError(f"分析任务未在 {timeout}s 内结束: {body}")


def test_overview_returns_real_metadata(client) -> None:
    response = client.get("/api/v1/insights/overview")
    assert response.status_code == 200

    body = response.json()
    assert body["project"]["agentscope_used"] is True
    assert "agentscope" in body["project"]["agentscope_note"].lower()
    assert [stage["order"] for stage in body["stages"]] == list(range(1, 10))
    assert len(body["tech_stack"]) == 11
    statuses = {item["key"]: item["status"] for item in body["tech_stack"]}
    assert statuses["agentscope"] == "used"
    assert statuses["llm"] == "conditional"
    assert statuses["rag_generation"] == "conditional"

    triggers = body["triggers"]
    assert len(triggers) == 9
    kinds = {item["name"]: item["kind"] for item in triggers}
    assert kinds["recommendations"] == "reflect"
    assert kinds["list_resources"] == "llm_only"

    used_prompts = [item["name"] for item in body["prompts"] if item["used"]]
    assert used_prompts == ["system/agent_system", "tasks/plan", "rag/answer_grounded"]
    assert body["llm"]["key_name"] == "DASHSCOPE_API_KEY"
    assert "key_masked" not in body["llm"] and "api_key" not in body["llm"]
    assert body["openapi"]["used"] is True
    assert body["openapi"]["items"][0]["actions"] == ["DescribeInstanceBill"]
    assert body["rag"]["max_per_source"] == 2
    assert body["rag"]["recall_multiplier"] == 2
    assert body["runtime"]["default_budget"] == 8
    assert len(body["agentscope_mapping"]) == 8


def test_plan_preview_returns_pinned_steps_and_reflect_candidates(client) -> None:
    response = client.post(
        "/api/v1/insights/plan-preview",
        json={"question": "2026-11 哪些部门成本超支，有优化建议吗？"},
    )
    assert response.status_code == 200

    body = response.json()
    assert body["extracted"] == {
        "period": "2026-11",
        "tag_key": "department",
        "window": "this_week",
    }
    skills = [step["skill"] for step in body["heuristic_steps"]]
    assert skills == ["summarize_cost", "allocate_cost", "detect_anomaly", "search_best_practice"]
    assert "recommendations" not in skills
    allocate = next(step for step in body["heuristic_steps"] if step["skill"] == "allocate_cost")
    assert allocate["input"] == {"period": "2026-11", "tag_key": "department"}
    assert body["llm"]["configured"] is False
    assert body["llm"]["will_try"] is False
    assert "未配置" in body["llm"]["note"]
    candidates = {item["skill"]: item for item in body["reflect_candidates"]}
    assert candidates["detect_anomaly"]["matched"] is True
    assert candidates["recommendations"]["matched"] is True
    assert len(body["notes"]) == 3


def test_plan_preview_rejects_short_question(client) -> None:
    response = client.post("/api/v1/insights/plan-preview", json={"question": "a"})
    assert response.status_code == 422


def test_rag_trace_without_generation(client, monkeypatch) -> None:
    calls = _patch_trace(monkeypatch)

    response = client.post(
        "/api/v1/insights/rag-trace",
        json={"query": "闲置 ECS 如何治理？", "top_k": 3, "generate": False},
    )
    assert response.status_code == 200
    assert calls == [("闲置 ECS 如何治理？", 3)]

    body = response.json()
    assert body["embedding"]["provider"] == "hash"
    assert body["embedding"]["degraded"] is True
    assert body["recall"]["limit"] == 6
    assert body["recall"]["total"] == 2
    assert "text" not in body["recall"]["hits"][0]
    assert "text" not in body["rerank"]["selected"][0]
    assert body["rerank"]["selected"][0]["rerank_rank"] == 1
    assert body["rerank"]["dropped"][0]["drop_reason"] == "Top-K 已满"
    assert body["prompt"]["name"] == "rag/answer_grounded"
    assert "[1]" in body["prompt"]["user"]
    assert "关闭长期空转的 ECS 实例。" in body["prompt"]["user"]
    assert body["generation"]["mode"] == "not_requested"
    assert body["generation"]["llm_configured"] is False
    assert body["generation"]["citations"] == []


def test_rag_trace_generation_without_key_keeps_citations(client, monkeypatch) -> None:
    _patch_trace(monkeypatch)

    response = client.post(
        "/api/v1/insights/rag-trace",
        json={"query": "闲置 ECS 如何治理？", "top_k": 3, "generate": True},
    )
    assert response.status_code == 200

    generation = response.json()["generation"]
    assert generation["mode"] == "no_key"
    assert "未配置 DASHSCOPE_API_KEY" in generation["answer"]
    assert generation["provider"] == "dashscope"
    assert len(generation["citations"]) == 1
    assert generation["citations"][0]["chunk_id"] == "c-1"
    assert generation["citations"][0]["source"] == "finops-basics.md"


def test_rag_trace_returns_503_when_milvus_unavailable(client, monkeypatch) -> None:
    _patch_trace(monkeypatch, fail=MilvusUnavailable("connection refused"))

    response = client.post(
        "/api/v1/insights/rag-trace",
        json={"query": "标签规范", "top_k": 5},
    )
    assert response.status_code == 503
    assert response.json()["code"] == "MILVUS_UNAVAILABLE"


def test_recent_runs_empty_then_after_analysis(seeded_client, monkeypatch) -> None:
    empty = seeded_client.get("/api/v1/insights/runs")
    assert empty.status_code == 200
    assert empty.json()["items"] == []

    async def fake_search(query: str, top_k: int = 5) -> list[dict[str, Any]]:
        return [
            {
                "chunk_id": "c-1",
                "text": "关闭长期空转的 ECS 实例。",
                "source": "finops-basics.md",
                "title": "闲置资源治理",
                "score": 0.9,
                "url": "https://example.com/idle",
            }
        ]

    monkeypatch.setattr("finops.rag.retriever.search", fake_search)
    period = previous_month()
    created = seeded_client.post(
        "/api/v1/analysis/runs",
        json={"question": f"{period} 哪些部门成本超支，有优化建议吗？"},
    )
    assert created.status_code == 202
    run_id = created.json()["run_id"]
    assert _wait_finished(seeded_client, run_id)["status"] == "done"

    response = seeded_client.get("/api/v1/insights/runs", params={"limit": 10})
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 1
    item = items[0]
    assert item["run_id"] == run_id
    assert item["question"] == f"{period} 哪些部门成本超支，有优化建议吗？"
    assert item["status"] == "done"
    assert item["planner"] == "heuristic"
    assert item["llm_used"] is False
    assert item["period"] == period
    assert item["planned_skills"][0] == "summarize_cost"
    assert "allocate_cost" in item["planned_skills"]
    executed = {entry["skill"]: entry for entry in item["executed"]}
    assert executed["search_best_practice"]["status"] == "ok"
    assert item["rag_used"] is True
    assert item["citations_count"] >= 1
    assert item["tool_calls"] >= 2
    assert "规则规划（heuristic）" in item["tech_tags"]
    assert "RAG 召回+重排" in item["tech_tags"]
    assert "AgentScope ReAct" in item["tech_tags"]
    assert "SSE 事件流" in item["tech_tags"]
    assert item["answer_excerpt"].startswith("## 结论摘要")
