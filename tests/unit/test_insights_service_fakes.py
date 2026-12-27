"""技术透视应用服务单测：假端口验证元数据、RAG 映射、规划预览与运行剖析。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

import pytest

from finops.application.analysis_run_service import RunRecord
from finops.application.insight_service import InsightsService
from finops.application.knowledge_service import KnowledgeUnavailable
from finops.core import config
from finops.core.errors import AppError
from finops.schemas.insights import PlanPreviewIn, RagTraceIn


class FakeRagTrace:
    def __init__(self) -> None:
        self.calls: list[tuple[str, int, bool]] = []
        self.fail: Exception | None = None
        self.result: dict[str, Any] = _trace_payload()

    async def trace(
        self, query: str, top_k: int, *, generate: bool = False
    ) -> Mapping[str, Any]:
        self.calls.append((query, top_k, generate))
        if self.fail is not None:
            raise self.fail
        return self.result


class FakeRunHistory:
    def __init__(self, records: list[RunRecord]) -> None:
        self.records = records
        self.limits: list[int] = []

    def recent(self, limit: int = 10) -> Sequence[RunRecord]:
        self.limits.append(limit)
        return self.records[:limit]


def _trace_payload() -> dict[str, Any]:
    selected_hit = {
        "recall_rank": 1,
        "rerank_rank": 1,
        "chunk_id": "c1",
        "score": 0.91,
        "source": "finops-basics.md",
        "title": "闲置治理",
        "url": "https://example.com/idle",
        "chunk_index": 0,
        "text_length": 12,
        "excerpt": "关闭空转实例",
        "text": "关闭空转实例全文",
    }
    dropped_hit = {
        "recall_rank": 2,
        "chunk_id": "c2",
        "score": 0.5,
        "source": "finops-basics.md",
        "title": "标签",
        "url": "",
        "chunk_index": 1,
        "text_length": 10,
        "excerpt": "标签规范",
        "drop_reason": "Top-K 已满",
    }
    return {
        "query": "闲置 ECS 如何治理？",
        "top_k": 3,
        "embedding": {
            "provider": "dashscope",
            "model": "text-embedding-v3",
            "dim": 1024,
            "degraded": False,
        },
        "recall": {
            "method": "vector_search",
            "index": "IVF_FLAT",
            "metric": "COSINE",
            "nprobe": 16,
            "limit": 6,
            "total": 2,
            "hits": [
                {
                    key: value
                    for key, value in selected_hit.items()
                    if key not in {"rerank_rank", "text"}
                },
                dict(dropped_hit),
            ],
        },
        "rerank": {
            "method": "rule_diversity",
            "rule": "按召回分数降序，同一来源最多保留 2 条，截取 Top-3",
            "max_per_source": 2,
            "top_k": 3,
            "selected": [selected_hit],
            "dropped": [dropped_hit],
        },
        "prompt": {
            "name": "rag/answer_grounded",
            "system": "你是 FinOps 知识库助手，严格基于给定上下文回答。",
            "user": "[1] 关闭空转实例全文\n（来源：finops-basics.md / 闲置治理）",
        },
        "generation": {
            "mode": "not_requested",
            "answer": "",
            "citations": [],
            "llm_configured": False,
            "provider": "dashscope",
            "model": "qwen-plus",
        },
    }


def _record(
    *,
    run_id: str = "run-1",
    events: tuple[dict[str, Any], ...] = (),
    result: dict[str, Any] | None = None,
    status: str = "done",
) -> RunRecord:
    return RunRecord(
        run_id=run_id,
        question="闲置资源怎么优化",
        status=status,
        result=result,
        events=events,
        created_at=datetime(2026, 12, 15, 8, 0, tzinfo=UTC),
    )


def test_overview_exposes_stages_tech_stack_and_triggers(app_env) -> None:
    service = InsightsService(FakeRagTrace(), FakeRunHistory([]))

    data = service.overview()

    assert data["project"]["agentscope_used"] is True
    assert "agentscope" in data["project"]["agentscope_note"].lower()
    stages = data["stages"]
    assert [stage["order"] for stage in stages] == list(range(1, 10))
    by_key = {stage["key"]: stage for stage in stages}
    assert by_key["rag_recall"]["rag_used"] is True
    assert by_key["rag_rerank"]["rerank_used"] is True
    assert by_key["rag_generate"]["llm_used"] is True
    assert by_key["report"]["llm_used"] is False

    tech = {item["key"]: item for item in data["tech_stack"]}
    statuses = {key: item["status"] for key, item in tech.items()}
    assert statuses["agentscope"] == "used"
    assert statuses["agent_orchestration"] == "used"
    assert statuses["llm"] == "conditional"
    assert statuses["rag_generation"] == "conditional"
    assert len(data["tech_stack"]) == 11
    assert tech["llm"]["status_label"] == "条件使用（未配置 DASHSCOPE_API_KEY）"
    assert tech["embedding"]["status_label"] == "已使用（HashEmbedder 降级）"

    triggers = data["triggers"]
    assert len(triggers) == 9
    assert all(item.get("kind_label") and item.get("description") for item in triggers)
    kinds = {item["name"]: item["kind"] for item in triggers}
    assert kinds["recommendations"] == "reflect"
    assert kinds["list_resources"] == "llm_only"

    used_prompts = [item["name"] for item in data["prompts"] if item["used"]]
    assert used_prompts == ["system/agent_system", "tasks/plan", "rag/answer_grounded"]

    llm = data["llm"]
    assert llm["provider"] == "dashscope"
    assert llm["configured"] is False
    assert llm["key_name"] == "DASHSCOPE_API_KEY"
    assert "key_masked" not in llm and "api_key" not in llm
    assert llm["embedding_degraded"] is True

    assert data["openapi"]["used"] is True
    assert len(data["openapi"]["items"]) == 3
    assert data["openapi"]["items"][0]["actions"] == ["DescribeInstanceBill"]
    assert data["rag"]["max_per_source"] == 2
    assert data["rag"]["prompt_name"] == "rag/answer_grounded"
    assert len(data["rag"]["used_by"]) == 3
    assert data["runtime"]["default_budget"] == 8
    assert data["planner"]["llm_plan"]["task_prompt"] == "tasks/plan"


@pytest.mark.parametrize(
    ("provider", "env_name"),
    [("dashscope", "DASHSCOPE_API_KEY"), ("deepseek", "DEEPSEEK_API_KEY")],
)
def test_overview_marks_llm_used_when_key_configured(
    app_env, monkeypatch, provider: str, env_name: str
) -> None:
    monkeypatch.setenv("LLM_PROVIDER", provider)
    monkeypatch.setenv(env_name, "sk-test")
    config.get_settings.cache_clear()
    service = InsightsService(FakeRagTrace(), FakeRunHistory([]))

    data = service.overview()

    tech = {item["key"]: item for item in data["tech_stack"]}
    assert data["llm"]["configured"] is True
    assert data["llm"]["key_name"] == env_name
    assert tech["llm"]["status"] == "used"
    assert tech["llm"]["status_label"] == f"已生效（{env_name} 已配置）"
    expected_embedding = (
        "已使用（DashScope 真实向量）"
        if provider == "dashscope"
        else "已使用（HashEmbedder 降级）"
    )
    assert tech["embedding"]["status_label"] == expected_embedding


def test_plan_preview_pins_facts_and_reports_reflect_candidates(app_env) -> None:
    service = InsightsService(FakeRagTrace(), FakeRunHistory([]))

    out = service.plan_preview(PlanPreviewIn(question="2026-11 哪些部门成本超支，有优化建议吗？"))

    assert out.extracted.period == "2026-11"
    assert out.extracted.tag_key == "department"
    assert out.extracted.window == "this_week"
    skills = [step.skill for step in out.heuristic_steps]
    assert skills == ["summarize_cost", "allocate_cost", "detect_anomaly", "search_best_practice"]
    assert "recommendations" not in skills
    allocate = next(step for step in out.heuristic_steps if step.skill == "allocate_cost")
    assert allocate.input == {"period": "2026-11", "tag_key": "department"}
    assert out.llm.configured is False
    assert out.llm.will_try is False
    assert "未配置" in out.llm.note
    candidates = {item.skill: item for item in out.reflect_candidates}
    assert candidates["detect_anomaly"].matched is True
    assert candidates["recommendations"].matched is True
    assert len(out.notes) == 3


async def test_rag_trace_maps_hits_prompt_and_generation(app_env) -> None:
    fake = FakeRagTrace()
    service = InsightsService(fake, FakeRunHistory([]))

    out = await service.rag_trace(RagTraceIn(query="闲置 ECS 如何治理？", top_k=3))

    assert fake.calls == [("闲置 ECS 如何治理？", 3, False)]
    assert out.embedding.provider == "dashscope"
    assert out.recall.limit == 6
    assert out.recall.hits[0].excerpt == "关闭空转实例"
    assert not hasattr(out.recall.hits[0], "text")
    assert out.rerank.selected[0].rerank_rank == 1
    assert out.rerank.dropped[0].drop_reason == "Top-K 已满"
    assert out.prompt is not None and out.prompt.name == "rag/answer_grounded"
    assert out.generation.mode == "not_requested"
    assert out.generation.llm_configured is False


async def test_rag_trace_unavailable_raises_503(app_env) -> None:
    fake = FakeRagTrace()
    fake.fail = KnowledgeUnavailable("connection refused")
    service = InsightsService(fake, FakeRunHistory([]))

    with pytest.raises(AppError) as excinfo:
        await service.rag_trace(RagTraceIn(query="闲置 ECS 如何治理？"))

    assert excinfo.value.code == "MILVUS_UNAVAILABLE"
    assert excinfo.value.http_status == 503
    assert excinfo.value.message == (
        "知识库暂不可用（connection refused），请先启动 Milvus 并执行 make index"
    )


def test_recent_runs_parses_events_and_clamps_limit(app_env) -> None:
    events = (
        {
            "event": "plan",
            "data": {
                "planner": "llm",
                "period": "2026-11",
                "steps": [{"skill": "summarize_cost"}, {"skill": "idle_detection"}],
            },
        },
        {
            "event": "tool",
            "data": {
                "skill": "summarize_cost",
                "status": "ok",
                "error_code": None,
                "elapsed_ms": 12,
            },
        },
        {
            "event": "tool",
            "data": {
                "skill": "idle_detection",
                "status": "error",
                "error_code": "SKILL_ERROR",
                "elapsed_ms": 5,
            },
        },
        {
            "event": "tool",
            "data": {
                "skill": "search_best_practice",
                "status": "ok",
                "error_code": None,
                "elapsed_ms": 20,
            },
        },
        {"event": "citations", "data": {"items": [{"chunk_id": "c1"}, {"chunk_id": "c2"}]}},
        {
            "event": "final",
            "data": {
                "answer_markdown": "## 结论摘要\n\n总成本 100 元",
                "warnings": [],
                "tool_calls": 3,
                "citations": [],
            },
        },
    )
    history = FakeRunHistory([_record(events=events)])
    service = InsightsService(FakeRagTrace(), history)

    out = service.recent_runs(999)

    assert history.limits == [50]
    assert len(out.items) == 1
    item = out.items[0]
    assert item.run_id == "run-1"
    assert item.planner == "llm"
    assert item.llm_used is True
    assert item.period == "2026-11"
    assert item.planned_skills == ["summarize_cost", "idle_detection"]
    assert [entry["skill"] for entry in item.executed] == [
        "summarize_cost",
        "idle_detection",
        "search_best_practice",
    ]
    assert item.executed[1]["status"] == "error"
    assert item.reflect_added == ["search_best_practice"]
    assert item.rag_used is True
    assert item.citations_count == 2
    assert item.tool_calls == 3
    assert item.tech_tags == [
        "LLM 规划",
        "Skills 执行",
        "RAG 召回+重排",
        "Reflect 补充",
        "引用 2",
        "AgentScope ReAct",
        "SSE 事件流",
    ]
    assert item.answer_excerpt.startswith("## 结论摘要")
    assert item.created_at == datetime(2026, 12, 15, 8, 0, tzinfo=UTC)

    service.recent_runs(0)
    assert history.limits == [50, 1]


def test_recent_runs_handles_record_without_events(app_env) -> None:
    record = _record(
        events=(),
        result={"answer_markdown": "无事件结果", "tool_calls": 1, "warnings": ["w1"]},
    )
    service = InsightsService(FakeRagTrace(), FakeRunHistory([record]))

    item = service.recent_runs(10).items[0]

    assert item.planner is None
    assert item.executed == []
    assert item.rag_used is False
    assert item.llm_used is False
    assert item.citations_count == 0
    assert item.tool_calls == 1
    assert item.warnings == ["w1"]
    assert item.tech_tags == []
    assert item.answer_excerpt == "无事件结果"
