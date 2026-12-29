"""AgentScope 运行时组件：模型适配、工具桥接、中间件与会话状态。

Agent 的 ReAct 循环、工具调用协议、权限校验、状态与事件流全部由
``agentscope`` 的 ``Agent`` / ``Toolkit`` / ``FunctionTool`` /
``ChatModelBase`` / ``MiddlewareBase`` 承担；本模块只负责把项目的
9 个只读 Skill、事实钉死规则、预算与 RunMemory 接入 AgentScope。
"""

from __future__ import annotations

import json
import logging
from datetime import date
from typing import Any

from agentscope.agent import (
    Agent,
    ContextConfig,
    InjectionConfig,
    ModelConfig,
    ReActConfig,
)
from agentscope.credential import (
    CredentialBase,
    DashScopeCredential,
    DeepSeekCredential,
)
from agentscope.formatter import FormatterBase
from agentscope.message import Msg, TextBlock, ToolCallBlock, ToolResultState
from agentscope.middleware import MiddlewareBase
from agentscope.model import (
    ChatModelBase,
    ChatResponse,
    ChatUsage,
    DashScopeChatModel,
    DeepSeekChatModel,
    FinishedReason,
)
from agentscope.permission import PermissionBehavior, PermissionDecision
from agentscope.state import AgentState
from agentscope.tool import FunctionTool, ToolChoice, ToolChunk, Toolkit
from pydantic import SecretStr

from finops.agent.executor import execute
from finops.agent.memory import RunMemory
from finops.agent.planner import findings_from_memory, pin_steps, reflect
from finops.agent.schemas import PlanStep
from finops.agent.schemas import ToolResult as AgentToolResult
from finops.core.config import get_settings
from finops.core.prompts import render_prompt
from finops.skills import registry
from finops.skills.base import BaseSkill

logger = logging.getLogger(__name__)

AGENT_NAME = "finops-agent"
POLICY_MODEL_NAME = "finops-deterministic-policy"


class _NoopFormatter(FormatterBase):
    """策略模型不访问真实 API，仅满足 Agent 对 formatter 接口的读取。"""

    async def format(self, *args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        return []


class PolicyChatModel(ChatModelBase):
    """无对话 LLM Key 时的确定性 ReAct 策略模型。

    继承 AgentScope ``ChatModelBase``，复用 ``Agent`` 的推理-行动循环、
    工具调用与事件流；按 ``planner`` / ``reflect`` 的确定性规则输出
    ``ToolCallBlock``，全部步骤完成后返回纯文本以结束循环。
    """

    def __init__(self, session: AnalysisSession) -> None:
        super().__init__(
            credential=CredentialBase(name="finops-policy"),
            model=POLICY_MODEL_NAME,
            parameters=ChatModelBase.Parameters(),
            stream=False,
            max_retries=0,
            retry_delay=0.0,
            context_size=131072,
        )
        self.formatter = _NoopFormatter()
        self._session = session
        self._seq = 0

    def _next_call_id(self) -> str:
        self._seq += 1
        return f"call_policy_{self._seq}"

    @staticmethod
    def _usage() -> ChatUsage:
        return ChatUsage(input_tokens=0, output_tokens=0, time=0.0)

    def _final_response(self) -> ChatResponse:
        return ChatResponse(
            content=[TextBlock(text="确定性策略步骤已执行完毕，交由 reporter 生成最终报告。")],
            is_last=True,
            usage=self._usage(),
            finished_reason=FinishedReason.COMPLETED,
        )

    async def _call_api(
        self,
        model_name: str,
        messages: list[Msg],
        tools: list[dict[str, Any]] | None = None,
        tool_choice: ToolChoice | None = None,
        **kwargs: Any,
    ) -> ChatResponse:
        if getattr(tool_choice, "mode", None) == "none":
            return self._final_response()

        steps = self._session.next_policy_steps()
        if not steps:
            return self._final_response()

        blocks: list[Any] = [
            ToolCallBlock(
                id=self._next_call_id(),
                name=step.skill,
                input=json.dumps(step.input, ensure_ascii=False, default=str),
            )
            for step in steps
        ]
        return ChatResponse(
            content=blocks,
            is_last=True,
            usage=self._usage(),
            finished_reason=FinishedReason.COMPLETED,
        )


class AnalysisSession:
    """单次分析的 AgentScope 会话：RunMemory、工具执行与预算/事实钉死护栏。"""

    def __init__(
        self,
        *,
        question: str,
        period: str,
        memory: RunMemory,
        initial_steps: list[PlanStep],
        max_reflect_rounds: int,
        today: date | None = None,
    ) -> None:
        self.question = question
        self.period = period
        self.memory = memory
        self.initial_steps = initial_steps
        self.max_reflect_rounds = max_reflect_rounds
        self.today = today
        self.pending_results: list[AgentToolResult] = []
        self._policy_started = False
        self._reflect_rounds = 0

    def reset_policy(self) -> None:
        """真实模型失败回退时重置确定性策略进度（已执行步骤由 memory 去重）。"""
        self._policy_started = False
        self._reflect_rounds = 0

    def drain_results(self) -> list[AgentToolResult]:
        results = self.pending_results
        self.pending_results = []
        return results

    def _fit_budget(self, steps: list[PlanStep]) -> list[PlanStep]:
        remaining = self.memory.budget - self.memory.calls
        if remaining <= 0:
            return []
        fresh = [step for step in steps if not self.memory.seen(step.skill, step.input)]
        return fresh[:remaining]

    def next_policy_steps(self) -> list[PlanStep]:
        """首轮执行初始计划，之后按 reflect 规则补充，始终受预算与去重约束。"""
        if not self._policy_started:
            self._policy_started = True
            return self._fit_budget(self.initial_steps)
        if self.memory.exhausted or self._reflect_rounds >= self.max_reflect_rounds:
            return []
        self._reflect_rounds += 1
        return self._fit_budget(reflect(self.question, self.memory))

    def _cached_result(
        self,
        skill_name: str,
        payload: dict[str, Any],
    ) -> AgentToolResult | None:
        for result in reversed(self.memory.results):
            if result.skill == skill_name and result.input == payload:
                return result
        return None

    def _pin_payload(self, skill_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        input_payload = dict(payload)
        if skill_name == "recommendations":
            # recommendations 只能基于真实工具产出，禁止模型自带 findings
            input_payload["findings"] = findings_from_memory(self.memory)
            input_payload["period"] = self.memory.period
        step = PlanStep(skill=skill_name, input=input_payload)
        return pin_steps([step], self.period, self.question)[0].input

    @staticmethod
    def _error_chunk(error_code: str, message: str) -> ToolChunk:
        return ToolChunk(
            content=[
                TextBlock(
                    text=json.dumps(
                        {"error_code": error_code, "error": message},
                        ensure_ascii=False,
                    )
                )
            ],
            state=ToolResultState.ERROR,
        )

    @staticmethod
    def _chunk_for(result: AgentToolResult) -> ToolChunk:
        if result.ok:
            text = json.dumps(result.output or {}, ensure_ascii=False, default=str)
            state = ToolResultState.SUCCESS
        else:
            text = json.dumps(
                {"error_code": result.error_code, "error": result.error},
                ensure_ascii=False,
                default=str,
            )
            state = ToolResultState.ERROR
        return ToolChunk(
            content=[TextBlock(text=text)],
            state=state,
            metadata={
                "finops_skill": result.skill,
                "finops_ok": result.ok,
                "finops_error_code": result.error_code,
            },
        )

    async def run_skill(self, skill_name: str, payload: dict[str, Any]) -> ToolChunk:
        """FunctionTool 执行入口：事实钉死、预算/去重、执行 Skill 并写入记忆。"""
        if skill_name == "recommendations" and not findings_from_memory(self.memory):
            return self._error_chunk(
                "INVALID_INPUT",
                "缺少真实 findings：需先执行 idle_detection / detect_anomaly / allocate_cost",
            )
        pinned = self._pin_payload(skill_name, payload)
        if self.memory.exhausted:
            return self._error_chunk(
                "BUDGET_EXCEEDED",
                f"已达到工具调用预算上限（{self.memory.budget} 次），请基于已有数据结束分析。",
            )
        if self.memory.seen(skill_name, pinned):
            cached = self._cached_result(skill_name, pinned)
            if cached is not None:
                return self._chunk_for(cached)
        step = PlanStep(skill=skill_name, input=pinned)
        result = await execute(step)
        self.memory.record(step, result)
        self.pending_results.append(result)
        return self._chunk_for(result)

    async def run_planned_steps(self) -> int:
        """确定性兜底：LLM 对话层一个工具都没调时，按 initial_steps 顺序执行。

        AgentScope 的 LLM 有权决定要不要调工具；一旦它跳过 tool-calling
        直接出结论（tool_calls=0），报告就会空转。这里用 plan 阶段已产出的
        initial_steps 补跑一轮，保证「plan 非空 ⇒ 至少执行一个工具」。

        返回实际新增的工具调用数（0 表示 plan 也为空或无 fresh step）。
        """
        before = self.memory.calls
        for step in self._fit_budget(self.initial_steps):
            await self.run_skill(step.skill, step.input)
        return self.memory.calls - before


class FinOpsMiddleware(MiddlewareBase):
    """向 AgentScope 系统提示注入事实钉死、只读与预算护栏。"""

    def __init__(self, session: AnalysisSession) -> None:
        self._session = session

    async def on_system_prompt(self, agent: Agent, current_prompt: str) -> str:
        steps = json.dumps(
            [step.model_dump(mode="json") for step in self._session.initial_steps],
            ensure_ascii=False,
        )
        guard = (
            "\n\n# 运行时护栏（系统注入）\n"
            f"- 事实钉死账期：{self._session.period}\n"
            f"- 工具调用预算：{self._session.memory.budget} 次（去重后生效）\n"
            "- 所有 Skill 均为只读工具，账期 / 区间 / 标签键 / 时间窗口 / 维度在工具层统一钉死。\n"
            "- 金额、数量只以工具返回为准；最终报告由系统确定性拼装，禁止编造数字。\n"
            f"- 初始计划参考：{steps}\n"
            "- 数据收集完成后请直接输出纯文本总结并停止调用工具。"
        )
        return current_prompt + guard


def _make_function_tool(skill: BaseSkill, session: AnalysisSession) -> FunctionTool:
    async def _run(**payload: Any) -> ToolChunk:
        return await session.run_skill(skill.name, payload)

    return FunctionTool(
        func=_run,
        name=skill.name,
        description=skill.description,
        input_schema=skill.input_model,
        is_concurrency_safe=False,
        is_read_only=True,
        permission=PermissionDecision(
            behavior=PermissionBehavior.ALLOW,
            message=f"{skill.name} 是只读 Skill，默认允许执行。",
        ),
    )


def build_toolkit(session: AnalysisSession) -> Toolkit:
    """把 9 个只读 Skill 包装为 AgentScope FunctionTool 并注册进 Toolkit。"""
    tools: list[Any] = [_make_function_tool(skill, session) for skill in registry.all_skills()]
    return Toolkit(tools=tools)


def build_chat_model(session: AnalysisSession) -> tuple[ChatModelBase, bool]:
    """优先使用 AgentScope 内置 DashScope/DeepSeek 模型；无 Key 时用确定性策略模型。"""
    settings = get_settings()
    api_key = settings.chat_api_key.strip()
    if not api_key:
        return PolicyChatModel(session), False
    try:
        if settings.llm_provider == "deepseek":
            deepseek_credential = DeepSeekCredential(
                api_key=SecretStr(api_key),
                base_url=settings.chat_base_url,
            )
            model: ChatModelBase = DeepSeekChatModel(
                credential=deepseek_credential,
                model=settings.chat_model,
                parameters=DeepSeekChatModel.Parameters(temperature=0.2),
                stream=False,
                max_retries=1,
            )
        else:
            dashscope_credential = DashScopeCredential(
                api_key=SecretStr(api_key),
                base_url=settings.chat_base_url,
            )
            model = DashScopeChatModel(
                credential=dashscope_credential,
                model=settings.chat_model,
                parameters=DashScopeChatModel.Parameters(temperature=0.2),
                stream=False,
                max_retries=1,
            )
        return model, True
    except Exception as exc:  # noqa: BLE001 - 初始化失败回退离线确定性策略
        logger.warning("初始化 AgentScope 对话模型失败，回退确定性策略模型: %s", exc)
        return PolicyChatModel(session), False


def build_agent(
    session: AnalysisSession,
    model: ChatModelBase,
    *,
    budget: int,
    used_llm: bool,
) -> Agent:
    """按 AgentScope 标准构造 ReAct Agent（Toolkit + 中间件 + 状态 + 事件流）。"""
    tools_json = json.dumps(registry.describe_for_llm(), ensure_ascii=False)
    system_prompt = render_prompt("system/agent_system", tools=tools_json)
    max_iters = max(6, budget + 4) if used_llm else 6
    return Agent(
        name=AGENT_NAME,
        system_prompt=system_prompt,
        model=model,
        toolkit=build_toolkit(session),
        middlewares=[FinOpsMiddleware(session)],
        state=AgentState(),
        react_config=ReActConfig(max_iters=max_iters),
        context_config=ContextConfig(),
        injection_config=InjectionConfig(inject_runtime_state=False),
        model_config=ModelConfig(),
    )


__all__ = [
    "AGENT_NAME",
    "AnalysisSession",
    "FinOpsMiddleware",
    "PolicyChatModel",
    "build_agent",
    "build_chat_model",
    "build_toolkit",
]
