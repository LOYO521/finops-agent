"""Agent 主循环：基于 AgentScope Agent 的 ReAct 运行，事件可持久化回放。

- 编排：``agentscope.agent.Agent`` 负责推理-行动循环、工具调用协议、权限、状态与事件流；
- 工具：9 个只读 Skill 通过 ``FunctionTool`` 注册到 ``Toolkit``（顺序执行、只读、默认允许）；
- 模型：配置对话 LLM Key 时使用 AgentScope ``DashScopeChatModel`` / ``DeepSeekChatModel``，
  否则使用实现 ``ChatModelBase`` 的确定性策略模型驱动同一条 AgentScope 链路；
- 报告：最终 Markdown 仍由 ``reporter.compose`` 确定性拼装，不调用 LLM 生成。
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from datetime import date

from agentscope.event import ReplyEndEvent, ReplyFinishedReason
from agentscope.message import UserMsg

from finops.agent.memory import DEFAULT_BUDGET, RunMemory
from finops.agent.planner import extract_period, plan
from finops.agent.reporter import compose
from finops.agent.schemas import AgentEvent, AgentResult
from finops.agent.schemas import ToolResult as AgentToolResult
from finops.agent.scope_runtime import (
    AnalysisSession,
    PolicyChatModel,
    build_agent,
    build_chat_model,
)

logger = logging.getLogger(__name__)

MAX_REFLECT_ROUNDS = 2
DELTA_CHUNK_CHARS = 240


def _chunks(text: str, size: int = DELTA_CHUNK_CHARS) -> list[str]:
    """按段落切分 delta，过长段落再按字符切，避免单帧过大。"""
    chunks: list[str] = []
    for paragraph in text.split("\n\n"):
        if len(paragraph) <= size:
            chunks.append(paragraph)
            continue
        for start in range(0, len(paragraph), size):
            chunks.append(paragraph[start : start + size])
    return [chunk for chunk in chunks if chunk.strip()]


def _tool_event(result: AgentToolResult) -> AgentEvent:
    return AgentEvent(
        event="tool",
        data={
            "skill": result.skill,
            "input": result.input,
            "status": "ok" if result.ok else "error",
            "error_code": result.error_code,
            "error": result.error,
            "elapsed_ms": result.elapsed_ms,
        },
    )


async def _consume_agent(
    agent,
    question: str,
    session: AnalysisSession,
) -> AsyncIterator[AgentEvent]:
    """消费 AgentScope 事件流，并把每个已执行 Skill 实时桥接为 tool 事件。"""
    async for item in agent.reply_stream(UserMsg(name="user", content=question)):
        for result in session.drain_results():
            yield _tool_event(result)
        if (
            isinstance(item, ReplyEndEvent)
            and item.finished_reason != ReplyFinishedReason.COMPLETED
        ):
            logger.warning(
                "AgentScope 回复未正常完成：finished_reason=%s",
                item.finished_reason,
            )


async def run_analysis(
    question: str,
    run_id: str | None = None,
    today: date | None = None,
    budget: int = DEFAULT_BUDGET,
) -> AsyncIterator[AgentEvent]:
    """执行一次分析并逐个产出事件；调用方负责持久化。"""
    period = extract_period(question, today)
    memory = RunMemory(question=question, period=period, budget=budget)
    steps, planner_name = await plan(question, today=today)

    yield AgentEvent(
        event="plan",
        data={
            "planner": planner_name,
            "period": period,
            "steps": [step.model_dump(mode="json") for step in steps],
        },
    )

    session = AnalysisSession(
        question=question,
        period=period,
        memory=memory,
        initial_steps=steps,
        max_reflect_rounds=MAX_REFLECT_ROUNDS,
        today=today,
    )
    model, used_llm = build_chat_model(session)
    agent = build_agent(session, model, budget=budget, used_llm=used_llm)
    try:
        async for event in _consume_agent(agent, question, session):
            yield event
    except Exception as exc:  # noqa: BLE001 - 真实模型异常时回退确定性策略继续分析
        if not used_llm:
            raise
        logger.warning("AgentScope 对话模型运行失败，回退确定性策略模型: %s", exc)
        for result in session.drain_results():
            yield _tool_event(result)
        session.reset_policy()
        fallback = build_agent(
            session,
            PolicyChatModel(session),
            budget=budget,
            used_llm=False,
        )
        async for event in _consume_agent(fallback, question, session):
            yield event

    for result in session.drain_results():
        yield _tool_event(result)

    # LLM 对话层跳过 tool-calling（plan 非空但一个工具没调）时，按 initial_steps 兜底补跑。
    # 用 plan 阶段已产出的步骤，保证「plan 非空 ⇒ 至少执行一个工具」，不再空转。
    if used_llm and memory.calls == 0 and session.initial_steps:
        logger.warning(
            "LLM 对话层未调用任何工具（plan 有 %d 步），按 initial_steps 确定性补跑",
            len(session.initial_steps),
        )
        await session.run_planned_steps()
        for result in session.drain_results():
            yield _tool_event(result)

    final = compose(question, memory)
    for chunk in _chunks(final.answer_markdown):
        yield AgentEvent(event="delta", data={"text": chunk})
    if final.citations:
        yield AgentEvent(event="citations", data={"items": final.citations})
    yield AgentEvent(event="final", data=final.model_dump(mode="json"))
    yield AgentEvent(
        event="done",
        data={
            "run_id": run_id,
            "status": final.status,
            "tool_calls": final.tool_calls,
            "warnings": final.warnings,
        },
    )


__all__ = ["AgentEvent", "AgentResult", "run_analysis"]
