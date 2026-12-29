"""Agent 运行时：事件顺序、金额可追溯与调用预算（AC-05）。"""

from __future__ import annotations

import asyncio
import json

from agentscope.message import ToolResultState
from pydantic import BaseModel

from finops.agent import executor as executor_module
from finops.agent import run_analysis, scope_runtime
from finops.agent.executor import MAX_RETRIES
from finops.agent.memory import RunMemory
from finops.agent.reporter import compose
from finops.agent.schemas import PlanStep, ToolResult
from finops.agent.scope_runtime import AnalysisSession, PolicyChatModel, build_chat_model
from finops.domain.shared.period import previous_month
from finops.skills.base import SkillError


def _final(events) -> dict:
    return next(event.data for event in events if event.event == "final")


async def test_runtime_emits_full_trace(seeded_client) -> None:
    period = previous_month()
    events = [event async for event in run_analysis(f"{period} 哪些部门成本超支，有优化建议吗？")]

    names = [event.event for event in events]
    assert names[0] == "plan"
    assert names[-1] == "done"
    assert {"tool", "delta", "final"} <= set(names)

    final = _final(events)
    assert final["status"] == "done"
    assert final["tool_calls"] >= 2
    assert final["evidence"]
    assert "总成本" in final["answer_markdown"]
    assert all(item["skill"] for item in final["evidence"])
    assert events[-1].data["status"] == "done"


async def test_runtime_respects_budget(seeded_client) -> None:
    events = [event async for event in run_analysis("11 月部门成本", budget=1)]
    final = _final(events)
    assert final["tool_calls"] == 1
    assert any("上限" in warning for warning in final["warnings"])


async def test_runtime_reports_tool_failure_without_inventing_numbers(
    seeded_client, monkeypatch
) -> None:
    from finops.db.milvus.client import MilvusUnavailable
    from finops.rag import retriever

    async def _unavailable(query: str, top_k: int = 5):
        raise MilvusUnavailable("测试注入：Milvus 不可用")

    monkeypatch.setattr(retriever, "search", _unavailable)
    events = [event async for event in run_analysis("知识库里的成本优化最佳实践是什么？")]
    tool_events = [event.data for event in events if event.event == "tool"]
    assert tool_events
    failed = [item for item in tool_events if item["status"] == "error"]
    assert failed, "检索不可用时应记录失败事件而不是编造内容"
    assert failed[0]["error_code"]
    final = _final(events)
    assert "知识库" in final["answer_markdown"] or "未返回可用数据" in final["answer_markdown"]


async def test_runtime_policy_model_pins_daily_anomaly_facts(seeded_client) -> None:
    """无对话 LLM Key 时走 PolicyChatModel 同一条 AgentScope 链路，且阈值被钉死。"""
    question = "2026-11 日成本哪里异常？"
    period = "2026-11"
    memory = RunMemory(question=question, period=period, budget=8)
    session = AnalysisSession(
        question=question,
        period=period,
        memory=memory,
        initial_steps=[PlanStep(skill="summarize_cost", input={"period": period})],
        max_reflect_rounds=2,
    )
    model, used_llm = build_chat_model(session)
    assert used_llm is False
    assert isinstance(model, PolicyChatModel)

    events = [event async for event in run_analysis(question)]
    assert events[0].event == "plan"
    assert events[0].data["planner"] == "heuristic"
    assert events[0].data["period"] == period

    tool_events = [event.data for event in events if event.event == "tool"]
    detect = next(item for item in tool_events if item["skill"] == "detect_anomaly")
    assert detect["input"] == {
        "period": period,
        "mode": "daily",
        "dimension": "product",
        "mom_threshold_pct": 30,
        "sigma_threshold": 3,
    }
    assert detect["status"] == "ok"

    final = _final(events)
    assert final["status"] == "done"
    assert final["tool_calls"] == 2
    assert "检测到成本异常" in final["answer_markdown"]
    evidence = next(item for item in final["evidence"] if item["skill"] == "detect_anomaly")
    assert evidence["params"] == detect["input"]
    assert evidence["status"] == "ok"


async def test_session_run_skill_dedups_cached_result(monkeypatch) -> None:
    memory = RunMemory(question="q", period="2026-11", budget=8)
    session = AnalysisSession(
        question="q",
        period="2026-11",
        memory=memory,
        initial_steps=[],
        max_reflect_rounds=2,
    )
    calls: list[tuple[str, dict]] = []

    async def fake_execute(step: PlanStep) -> ToolResult:
        calls.append((step.skill, dict(step.input)))
        return ToolResult(skill=step.skill, ok=True, input=step.input, output={"page": 1})

    monkeypatch.setattr(scope_runtime, "execute", fake_execute)

    first = await session.run_skill("list_resources", {"page": 1})
    second = await session.run_skill("list_resources", {"page": 1})
    third = await session.run_skill("list_resources", {"page": 2})

    assert first.state == ToolResultState.SUCCESS
    assert second.state == ToolResultState.SUCCESS
    assert third.state == ToolResultState.SUCCESS
    assert json.loads(first.content[0].text) == {"page": 1}
    assert json.loads(second.content[0].text) == {"page": 1}
    assert calls == [
        ("list_resources", {"page": 1}),
        ("list_resources", {"page": 2}),
    ]
    assert memory.calls == 2
    assert memory.seen("list_resources", {"page": 1})


async def test_session_run_skill_enforces_budget(monkeypatch) -> None:
    memory = RunMemory(question="q", period="2026-11", budget=1)
    session = AnalysisSession(
        question="q",
        period="2026-11",
        memory=memory,
        initial_steps=[],
        max_reflect_rounds=2,
    )
    calls: list[PlanStep] = []

    async def fake_execute(step: PlanStep) -> ToolResult:
        calls.append(step)
        return ToolResult(skill=step.skill, ok=True, input=step.input, output={})

    monkeypatch.setattr(scope_runtime, "execute", fake_execute)

    first = await session.run_skill("list_resources", {"page": 1})
    second = await session.run_skill("list_resources", {"page": 2})

    assert first.state == ToolResultState.SUCCESS
    assert second.state == ToolResultState.ERROR
    payload = json.loads(second.content[0].text)
    assert payload["error_code"] == "BUDGET_EXCEEDED"
    assert "预算上限" in payload["error"]
    assert len(calls) == 1
    assert memory.calls == 1


async def test_session_blocks_recommendations_without_findings(monkeypatch) -> None:
    memory = RunMemory(question="q", period="2026-11", budget=8)
    session = AnalysisSession(
        question="q",
        period="2026-11",
        memory=memory,
        initial_steps=[],
        max_reflect_rounds=2,
    )
    calls: list[PlanStep] = []

    async def fake_execute(step: PlanStep) -> ToolResult:
        calls.append(step)
        return ToolResult(skill=step.skill, ok=True, input=step.input, output={})

    monkeypatch.setattr(scope_runtime, "execute", fake_execute)

    chunk = await session.run_skill(
        "recommendations",
        {
            "period": "2024-11",
            "findings": [{"kind": "idle", "summary": "编造", "evidence_ref": "made-up"}],
        },
    )
    assert chunk.state == ToolResultState.ERROR
    payload = json.loads(chunk.content[0].text)
    assert payload["error_code"] == "INVALID_INPUT"
    assert "缺少真实 findings" in payload["error"]
    assert calls == []


async def test_session_pins_recommendations_findings_and_period(monkeypatch) -> None:
    question = "优化建议"
    memory = RunMemory(question=question, period="2026-11", budget=8)
    idle_step = PlanStep(skill="idle_detection", input={"cpu_threshold_pct": 5.0, "days": 7})
    memory.record(
        idle_step,
        ToolResult(
            skill="idle_detection",
            ok=True,
            input=idle_step.input,
            output={"items": [{"resource_id": "i-1", "reason": "CPU 低"}]},
        ),
    )
    session = AnalysisSession(
        question=question,
        period="2026-11",
        memory=memory,
        initial_steps=[],
        max_reflect_rounds=2,
    )
    captured: list[PlanStep] = []

    async def fake_execute(step: PlanStep) -> ToolResult:
        captured.append(step)
        return ToolResult(skill=step.skill, ok=True, input=step.input, output={"actions": []})

    monkeypatch.setattr(scope_runtime, "execute", fake_execute)
    await session.run_skill(
        "recommendations",
        {
            "period": "2024-11",
            "findings": [{"kind": "idle", "summary": "编造", "evidence_ref": "made-up"}],
        },
    )

    (step,) = captured
    assert step.input["period"] == "2026-11"
    assert step.input["findings"] == [
        {
            "kind": "idle",
            "summary": "i-1：CPU 低",
            "evidence_ref": "idle_detection:i-1",
        }
    ]


async def test_session_run_skill_pins_anomaly_and_tag_key(monkeypatch) -> None:
    captured: list[PlanStep] = []

    async def fake_execute(step: PlanStep) -> ToolResult:
        captured.append(step)
        return ToolResult(skill=step.skill, ok=True, input=step.input, output={})

    monkeypatch.setattr(scope_runtime, "execute", fake_execute)

    anomaly_question = "11 月日成本异常吗"
    anomaly_memory = RunMemory(question=anomaly_question, period="2026-11", budget=8)
    anomaly_session = AnalysisSession(
        question=anomaly_question,
        period="2026-11",
        memory=anomaly_memory,
        initial_steps=[],
        max_reflect_rounds=2,
    )
    await anomaly_session.run_skill(
        "detect_anomaly",
        {"period": "2024-11", "mode": "baseline", "dimension": "tag", "sigma_threshold": 1},
    )
    assert captured[0].input == {
        "period": "2026-11",
        "mode": "daily",
        "dimension": "product",
        "mom_threshold_pct": 30,
        "sigma_threshold": 3,
    }

    alloc_question = "按项目分账看看 11 月"
    alloc_memory = RunMemory(question=alloc_question, period="2026-11", budget=8)
    alloc_session = AnalysisSession(
        question=alloc_question,
        period="2026-11",
        memory=alloc_memory,
        initial_steps=[],
        max_reflect_rounds=2,
    )
    await alloc_session.run_skill("allocate_cost", {"period": "2024-11", "tag_key": "env"})
    assert captured[1].input == {"period": "2026-11", "tag_key": "project"}


def test_session_initial_round_filters_seen_and_budget() -> None:
    memory = RunMemory(question="q", period="2026-11", budget=3)
    seen_step = PlanStep(skill="summarize_cost", input={"period": "2026-11"})
    memory.record(
        seen_step, ToolResult(skill="summarize_cost", ok=True, input=seen_step.input, output={})
    )
    session = AnalysisSession(
        question="q",
        period="2026-11",
        memory=memory,
        initial_steps=[
            PlanStep(skill="summarize_cost", input={"period": "2026-11"}),
            PlanStep(skill="list_resources", input={"page": 1}),
            PlanStep(skill="list_resources", input={"page": 2}),
            PlanStep(skill="idle_detection", input={"days": 7}),
        ],
        max_reflect_rounds=2,
    )
    steps = session.next_policy_steps()
    assert [step.input for step in steps] == [{"page": 1}, {"page": 2}]


def test_session_next_policy_steps_caps_reflect_rounds(monkeypatch) -> None:
    question = "11 月成本异常吗"
    memory = RunMemory(question=question, period="2026-11", budget=8)
    session = AnalysisSession(
        question=question,
        period="2026-11",
        memory=memory,
        initial_steps=[],
        max_reflect_rounds=2,
    )
    assert session.next_policy_steps() == []

    calls = {"count": 0}

    def fake_reflect(question: str, memory: RunMemory) -> list[PlanStep]:
        calls["count"] += 1
        return [PlanStep(skill="detect_anomaly", input={"period": "2026-11"})]

    monkeypatch.setattr(scope_runtime, "reflect", fake_reflect)
    assert len(session.next_policy_steps()) == 1
    assert len(session.next_policy_steps()) == 1
    assert session.next_policy_steps() == []
    assert session.next_policy_steps() == []
    assert calls["count"] == 2


class _EchoInput(BaseModel):
    value: int = 1


class _FakeSkill:
    input_model = _EchoInput

    def __init__(self, behavior) -> None:
        self.behavior = behavior
        self.calls = 0

    async def run(self, payload):
        self.calls += 1
        return await self.behavior(payload)


async def test_executor_times_out_and_retries_once(monkeypatch) -> None:
    async def slow(payload):
        await asyncio.sleep(0.05)
        return {"ok": True}

    skill = _FakeSkill(slow)
    monkeypatch.setattr(executor_module, "TIMEOUT_SECONDS", 0.01)
    monkeypatch.setattr(executor_module.registry, "get", lambda name: skill)

    result = await executor_module.execute(PlanStep(skill="slow_skill", input={"value": 2}))
    assert result.ok is False
    assert result.error_code == "TOOL_TIMEOUT"
    assert "执行超时" in (result.error or "")
    assert skill.calls == MAX_RETRIES + 1 == 2


async def test_executor_retries_upstream_error(monkeypatch) -> None:
    async def boom(payload):
        raise RuntimeError("boom")

    skill = _FakeSkill(boom)
    monkeypatch.setattr(executor_module.registry, "get", lambda name: skill)

    result = await executor_module.execute(PlanStep(skill="broken_skill", input={"value": 1}))
    assert result.ok is False
    assert result.error_code == "UPSTREAM_ERROR"
    assert result.error == "RuntimeError: boom"
    assert skill.calls == 2


async def test_executor_does_not_retry_skill_error(monkeypatch) -> None:
    async def fail(payload):
        raise SkillError("BILL_NOT_SYNCED", "该账期尚未同步账单，请先执行 make sync")

    skill = _FakeSkill(fail)
    monkeypatch.setattr(executor_module.registry, "get", lambda name: skill)

    result = await executor_module.execute(PlanStep(skill="query_bill", input={"value": 1}))
    assert result.ok is False
    assert result.error_code == "BILL_NOT_SYNCED"
    assert result.error == "该账期尚未同步账单，请先执行 make sync"
    assert skill.calls == 1


async def test_executor_returns_invalid_input_without_running(monkeypatch) -> None:
    async def ok(payload):
        return {"ok": True}

    skill = _FakeSkill(ok)
    monkeypatch.setattr(executor_module.registry, "get", lambda name: skill)

    result = await executor_module.execute(PlanStep(skill="echo", input={"value": "abc"}))
    assert result.ok is False
    assert result.error_code == "INVALID_INPUT"
    assert (result.error or "").startswith("value: ")
    assert skill.calls == 0


async def test_executor_unknown_skill_returns_skill_not_found() -> None:
    result = await executor_module.execute(PlanStep(skill="not_exists", input={}))
    assert result.ok is False
    assert result.error_code == "SKILL_NOT_FOUND"
    assert result.error == "未注册的 skill: not_exists"


def test_reporter_composes_grounded_sections_and_citations() -> None:
    memory = RunMemory(question="11 月成本优化", period="2026-11", budget=8)

    def record(skill: str, payload: dict, output: dict) -> None:
        step = PlanStep(skill=skill, input=payload)
        memory.record(step, ToolResult(skill=skill, ok=True, input=payload, output=output))

    record(
        "summarize_cost",
        {"period": "2026-11"},
        {
            "period": "2026-11",
            "total": "250.00",
            "by_product": [{"product_code": "ecs", "cost": "160", "share": "64.00"}],
        },
    )
    record(
        "idle_detection",
        {"cpu_threshold_pct": 5.0, "days": 7},
        {"items": [{"resource_id": "i-1", "reason": "CPU 低"}]},
    )
    record(
        "detect_anomaly",
        {"period": "2026-11", "mode": "baseline", "dimension": "product", "threshold_sigma": 2.0},
        {"anomalies": [{"key": "ecs", "actual": "20.00", "expected": "10.00", "sigma": "6.12"}]},
    )
    record(
        "recommendations",
        {"period": "2026-11"},
        {
            "actions": [
                {
                    "title": "释放或降配闲置资源",
                    "impact": "节省闲置费用",
                    "effort": "低",
                    "evidence_ref": "idle_detection:i-1",
                    "risk_level": "low",
                    "doc_id": "doc-idle",
                    "impact_amount": "76.00",
                }
            ]
        },
    )
    record(
        "search_best_practice",
        {"query": "闲置", "top_k": 3},
        {
            "hits": [
                {
                    "chunk_id": "c-1",
                    "doc_id": "doc-rag",
                    "source": "docs/finops.md",
                    "title": "FinOps 最佳实践",
                    "url": "https://example.com/doc",
                }
            ]
        },
    )

    result = compose("11 月成本优化", memory)

    assert result.status == "done"
    assert result.tool_calls == 5
    assert result.warnings == []
    answer = result.answer_markdown
    assert "## 结论摘要" in answer
    assert "2026-11 总成本 **250.00 元**，其中 ecs 占比 64.00%。" in answer
    assert "识别疑似闲置资源 1 个。" in answer
    assert "检测到成本异常 1 项。" in answer
    assert "## 数据依据" in answer
    assert "| 账期总成本 | 250.00 元 | summarize_cost |" in answer
    assert "## 优化建议" in answer
    assert "影响金额：76.00 元" in answer
    assert "风险：low" in answer
    assert "[引用:doc-idle]" in answer
    assert "## 参考资料" in answer
    assert (
        "[1] FinOps 最佳实践（docs/finops.md） [引用:doc-rag] [查看出处](https://example.com/doc)"
        in answer
    )
    assert "## 数据说明" in answer
    assert "工具调用：5 次（成功 5，失败 0）。" in answer
    assert result.citations == [
        {
            "chunk_id": "c-1",
            "doc_id": "doc-rag",
            "source": "docs/finops.md",
            "title": "FinOps 最佳实践",
            "url": "https://example.com/doc",
        }
    ]
    assert [item["skill"] for item in result.evidence] == [
        "summarize_cost",
        "idle_detection",
        "detect_anomaly",
        "recommendations",
        "search_best_practice",
    ]


def test_reporter_falls_back_when_no_results() -> None:
    """没有任何工具结果（非 FinOps 问题）时，给范围外提示而不是「请先同步账单」。"""
    memory = RunMemory(question="你好", period="2026-11")
    result = compose("你好", memory)
    assert "不在 FinOps 成本分析范围内" in result.answer_markdown
    assert "请先同步" not in result.answer_markdown
    assert "## 数据依据" not in result.answer_markdown
    assert result.warnings == []
    assert result.tool_calls == 0


def test_reporter_falls_back_when_tools_returned_nothing() -> None:
    """有工具调用但没有可用数据时，才提示同步账单。"""
    memory = RunMemory(question="q", period="2026-11")
    step = PlanStep(skill="search_best_practice", input={"query": "x", "top_k": 5})
    memory.record(
        step,
        ToolResult(skill="search_best_practice", ok=True, input=step.input, output={"hits": []}),
    )
    result = compose("q", memory)
    assert "未返回可用数据" in result.answer_markdown
    assert "请确认账期是否已同步账单与资源" in result.answer_markdown


def test_reporter_records_failures_in_warnings_and_footer() -> None:
    memory = RunMemory(question="q", period="2026-11")
    step = PlanStep(skill="query_bill", input={"start": "2026-11-01", "end": "2026-12-01"})
    memory.record(
        step,
        ToolResult(
            skill="query_bill",
            ok=False,
            input=step.input,
            error_code="BILL_NOT_SYNCED",
            error="该账期尚未同步账单，请先执行 make sync",
        ),
    )
    result = compose("q", memory)
    expected_warning = "query_bill 失败：BILL_NOT_SYNCED 该账期尚未同步账单，请先执行 make sync"
    assert result.warnings == [expected_warning]
    assert (
        "失败工具：`query_bill`（BILL_NOT_SYNCED：该账期尚未同步账单，请先执行 make sync）。"
        in result.answer_markdown
    )
    assert "结论基于已成功返回的数据，未覆盖部分请补齐数据后重试。" in result.answer_markdown
    assert result.evidence[0]["status"] == "error"
    assert result.evidence[0]["params"] == step.input


def test_reporter_marks_budget_exhaustion() -> None:
    memory = RunMemory(question="q", period="2026-11", budget=1)
    step = PlanStep(skill="summarize_cost", input={"period": "2026-11"})
    memory.record(
        step,
        ToolResult(skill="summarize_cost", ok=True, input=step.input, output={"total": "1.00"}),
    )
    result = compose("q", memory)
    assert result.warnings == ["已达到 1 次工具调用上限，分析未完全覆盖。"]
    assert "- 分析未完全覆盖：已达到 1 次工具调用上限。" in result.answer_markdown
    assert "结论基于已成功返回的数据，未覆盖部分请补齐数据后重试。" in result.answer_markdown


# ---- 确定性兜底：plan 非空但 LLM 对话层一个工具都没调（tool_calls=0）----


async def test_session_run_planned_steps_executes_initial_steps(monkeypatch) -> None:
    """LLM 跳过 tool-calling 时，按 initial_steps 顺序补跑，且有预算/去重保护。"""
    memory = RunMemory(question="q", period="2026-11", budget=8)
    steps = [
        PlanStep(skill="summarize_cost", input={"period": "2026-11"}),
        PlanStep(skill="idle_detection", input={"cpu_threshold_pct": 5.0, "days": 7}),
    ]
    session = AnalysisSession(
        question="q",
        period="2026-11",
        memory=memory,
        initial_steps=steps,
        max_reflect_rounds=2,
    )
    calls: list[str] = []

    async def fake_execute(step: PlanStep) -> ToolResult:
        calls.append(step.skill)
        return ToolResult(skill=step.skill, ok=True, input=step.input, output={"ok": True})

    monkeypatch.setattr(scope_runtime, "execute", fake_execute)

    ran = await session.run_planned_steps()
    assert ran == 2
    assert calls == ["summarize_cost", "idle_detection"]
    assert memory.calls == 2
    assert len(session.pending_results) == 2


async def test_session_run_planned_steps_respects_budget(monkeypatch) -> None:
    """补跑受预算与去重约束：超出预算的步骤不执行。"""
    memory = RunMemory(question="q", period="2026-11", budget=1)
    steps = [
        PlanStep(skill="summarize_cost", input={"period": "2026-11"}),
        PlanStep(skill="idle_detection", input={"cpu_threshold_pct": 5.0, "days": 7}),
    ]
    session = AnalysisSession(
        question="q",
        period="2026-11",
        memory=memory,
        initial_steps=steps,
        max_reflect_rounds=2,
    )
    calls: list[str] = []

    async def fake_execute(step: PlanStep) -> ToolResult:
        calls.append(step.skill)
        return ToolResult(skill=step.skill, ok=True, input=step.input, output={})

    monkeypatch.setattr(scope_runtime, "execute", fake_execute)

    ran = await session.run_planned_steps()
    assert ran == 1
    assert calls == ["summarize_cost"]
    assert memory.calls == 1


async def test_session_run_planned_steps_skips_when_no_initial_steps(monkeypatch) -> None:
    """plan 为空（非 FinOps 问题）时不应补跑任何工具。"""
    memory = RunMemory(question="你好", period="2026-11", budget=8)
    session = AnalysisSession(
        question="你好",
        period="2026-11",
        memory=memory,
        initial_steps=[],
        max_reflect_rounds=2,
    )
    calls: list[str] = []

    async def fake_execute(step: PlanStep) -> ToolResult:
        calls.append(step.skill)
        return ToolResult(skill=step.skill, ok=True, input=step.input, output={})

    monkeypatch.setattr(scope_runtime, "execute", fake_execute)

    assert await session.run_planned_steps() == 0
    assert calls == []
    assert memory.calls == 0


async def test_runtime_backfills_when_llm_skips_tool_calling(monkeypatch, seeded_client) -> None:
    """LLM 对话层只回文本不调工具（tool_calls=0）时，runtime 按 initial_steps 补跑。

    这是 A03 的复现路径：plan 有步骤但 AgentScope 的 LLM 直接出结论。
    兜底后必须至少有一次 tool 事件，报告不再空转。
    """
    from agentscope.credential import CredentialBase
    from agentscope.formatter import FormatterBase
    from agentscope.message import Msg, TextBlock
    from agentscope.model import ChatModelBase, ChatResponse, ChatUsage, FinishedReason

    class _SilentChatModel(ChatModelBase):
        """永远只返回纯文本、不发起任何工具调用的假模型。"""

        class _Fmt(FormatterBase):
            async def format(self, *args, **kwargs):
                return []

        def __init__(self) -> None:
            super().__init__(
                credential=CredentialBase(name="silent"),
                model="silent-model",
                parameters=ChatModelBase.Parameters(),
                stream=False,
                max_retries=0,
                retry_delay=0.0,
                context_size=131072,
            )
            self.formatter = self._Fmt()

        async def _call_api(self, model_name, messages, tools=None, tool_choice=None, **kwargs):
            return ChatResponse(
                content=[TextBlock(text="看起来不需要调用工具。")],
                is_last=True,
                usage=ChatUsage(input_tokens=0, output_tokens=0, time=0.0),
                finished_reason=FinishedReason.COMPLETED,
            )

    monkeypatch.setattr(
        "finops.agent.runtime.build_chat_model",
        lambda session: (_SilentChatModel(), True),
    )

    events = [event async for event in run_analysis("上个月成本是多少")]
    tool_events = [event.data for event in events if event.event == "tool"]
    assert tool_events, "LLM 跳过工具调用时，兜底补跑应产生 tool 事件"

    final = _final(events)
    assert final["tool_calls"] >= 1
    assert "未取得可用数据" not in final["answer_markdown"]
