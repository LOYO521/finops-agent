"""任务规划：意图启发式规则优先，配置 LLM 时尝试大模型规划，失败自动回退。"""

from __future__ import annotations

import json
import logging
import re
from datetime import date
from typing import Any

from pydantic import ValidationError

from finops.agent.memory import RunMemory
from finops.agent.schemas import PlanStep
from finops.core.prompts import render_prompt
from finops.domain.shared.period import parse_period, previous_month
from finops.integrations.llm.client import LLMClient, LLMError
from finops.skills import registry

logger = logging.getLogger(__name__)

MAX_PLAN_STEPS = 6
MAX_REFLECT_STEPS = 3

_FULL_PERIOD = re.compile(r"(20\d{2})\s*[-/年]\s*(1[0-2]|0?[1-9])")
_MONTH_ONLY = re.compile(r"(1[0-2]|0?[1-9])\s*月")
_TAG_HINTS = {
    "部门": "department",
    "团队": "department",
    "项目": "project",
    "业务线": "project",
    "环境": "env",
    "负责人": "owner",
    "成本中心": "cost_center",
}
_SUGGESTION_WORDS = ("建议", "优化", "降本", "怎么省", "节省", "最佳实践", "如何降低", "改进")
_ANOMALY_WORDS = (
    "异常",
    "突增",
    "暴涨",
    "骤增",
    "波动",
    "超支",
    "日成本",
    "每日成本",
    "单日",
    "逐日",
    "日环比",
    "日异常",
    "按日",
    "每天成本",
)
_DAILY_ANOMALY_WORDS = (
    "日成本",
    "每日成本",
    "单日",
    "逐日",
    "日环比",
    "日异常",
    "按日",
    "每天成本",
)
# 新增资源标签巡检意图（与分账意图区分：问“新增资源”时不再叠加 allocate_cost）
_NEW_RESOURCE_WORDS = ("新增资源", "新资源", "新购", "新增了哪些", "新增的")
# 仅允许 Skill 输入模型接受的维度，避免 LLM 输出非法枚举
_ALLOWED_DIMENSIONS = {"product", "instance", "tag"}
_DAILY_ANOMALY_DIMENSIONS = {"product", "instance"}
# 日异常阈值由代码钉死，LLM 不得改写
_DAILY_MOM_THRESHOLD_PCT = 30
_DAILY_SIGMA_THRESHOLD = 3
_BASELINE_THRESHOLD_SIGMA = 2.0
# 闲置判定阈值由代码钉死：LLM 每轮给的 cpu_threshold_pct/days 略有不同会绕过去重，
# 导致同类 skill 被反复调用、烧光 8 次工具预算（见 eval 用例 A10）。
_IDLE_CPU_THRESHOLD_PCT = 5.0
_IDLE_DAYS = 7
# recommendations 依赖前置工具的真实产出，只能由 reflect 基于 memory 追加
_EXECUTION_DEPENDENT_SKILLS = {"recommendations"}
_BILL_DETAIL_WORDS = ("明细", "每一笔", "实例费用", "实例成本", "账单行", "账单", "清单")
_SUMMARY_WORDS = (
    "总成本",
    "花了多少",
    "总额",
    "概览",
    "构成",
    "按产品",
    "分布",
    "环比",
    "趋势",
    "多少",
    "成本",
    "费用",
)
_ALLOCATION_WORDS = (
    "部门",
    "分账",
    "归集",
    "标签",
    "业务线",
    "项目",
    "环境",
    "成本中心",
    "超支",
)
_IDLE_WORDS = ("闲置", "浪费", "低负载", "停机", "空转")


def extract_period(question: str, today: date | None = None) -> str:
    """从问题中解析账期；无法解析时使用上一个自然月。"""
    match = _FULL_PERIOD.search(question)
    if match:
        return f"{match.group(1)}-{int(match.group(2)):02d}"
    match = _MONTH_ONLY.search(question)
    if match:
        today = today or date.today()
        month = int(match.group(1))
        year = today.year if month <= today.month else today.year - 1
        return f"{year}-{month:02d}"
    return previous_month(today)


def extract_tag_key(question: str) -> str:
    for hint, tag_key in _TAG_HINTS.items():
        if hint in question:
            return tag_key
    return "department"


def extract_window(question: str) -> str:
    """从问题中解析新增资源时间窗口，取问题中先出现的提及，默认本周。"""
    hits: list[tuple[int, str]] = []
    for words, window in (
        (("上月", "上个月"), "last_month"),
        (("本周", "这周", "这星期"), "this_week"),
        (("本月", "这个月"), "this_month"),
        (("今天", "今日"), "today"),
    ):
        positions = [question.find(word) for word in words if word in question]
        if positions:
            hits.append((min(positions), window))
    return min(hits)[1] if hits else "this_week"


def _has(question: str, *words: str) -> bool:
    return any(word in question for word in words)


def _dedup(steps: list[PlanStep]) -> list[PlanStep]:
    seen: set[str] = set()
    ordered: list[PlanStep] = []
    for step in steps:
        key = step.skill
        if key in seen:
            continue
        seen.add(key)
        ordered.append(step)
    return ordered[:MAX_PLAN_STEPS]


def extract_anomaly_mode(question: str) -> str:
    """从问题中解析异常检测模式：命中日粒度词走 daily，否则 baseline。"""
    return "daily" if _has(question, *_DAILY_ANOMALY_WORDS) else "baseline"


def pin_steps(steps: list[PlanStep], period: str, question: str) -> list[PlanStep]:
    """把计划中的账期/区间/标签键/异常模式与阈值固定为问题解析结果。

    LLM 规划可能编造年份、维度或阈值（例如把 2026-11 写成 2024-11），导致工具查错账期。
    账期口径属于用户问题事实，必须在代码层覆盖，不能交给模型自由生成。
    """
    start, end = parse_period(period)
    anomaly_mode = extract_anomaly_mode(question)
    pinned: list[PlanStep] = []
    for step in steps:
        payload = dict(step.input)
        if "period" in payload:
            payload["period"] = period
        if step.skill == "query_bill":
            payload["start"] = start.isoformat()
            payload["end"] = end.isoformat()
        if step.skill == "allocate_cost":
            payload["tag_key"] = extract_tag_key(question)
        if step.skill == "detect_anomaly":
            dimension = payload.get("dimension")
            if anomaly_mode == "daily":
                if dimension not in _DAILY_ANOMALY_DIMENSIONS:
                    dimension = "product"
                payload = {
                    "period": period,
                    "mode": "daily",
                    "dimension": dimension,
                    "mom_threshold_pct": _DAILY_MOM_THRESHOLD_PCT,
                    "sigma_threshold": _DAILY_SIGMA_THRESHOLD,
                }
            else:
                if dimension not in _ALLOWED_DIMENSIONS:
                    dimension = "product"
                payload = {
                    "period": period,
                    "mode": "baseline",
                    "dimension": dimension,
                    "threshold_sigma": _BASELINE_THRESHOLD_SIGMA,
                }
        if step.skill == "tag_audit":
            payload["window"] = extract_window(question)
        if step.skill == "idle_detection":
            payload["cpu_threshold_pct"] = _IDLE_CPU_THRESHOLD_PCT
            payload["days"] = _IDLE_DAYS
        pinned.append(step.model_copy(update={"input": payload}))
    return _enforce_intent_keywords(pinned, question, period)


def _enforce_intent_keywords(
    steps: list[PlanStep], question: str, period: str
) -> list[PlanStep]:
    """LLM 漏掉强意图（如明确问「账单明细」却没选 query_bill）时，代码层补齐。

    与 pin_steps 同属「事实钉死」：关键词意图属于用户问题事实，不能全靠模型判断。
    """
    start, end = parse_period(period)
    skills = {step.skill for step in steps}
    additions: list[PlanStep] = []
    if _has(question, *_BILL_DETAIL_WORDS) and "query_bill" not in skills:
        additions.append(
            PlanStep(
                skill="query_bill",
                input={"start": start.isoformat(), "end": end.isoformat()},
                reason="问题明确询问账单明细（关键词强制补步）",
            )
        )
    if not additions:
        return steps
    return _dedup(additions + steps)


def heuristic_plan(question: str, today: date | None = None) -> list[PlanStep]:
    """基于关键词与账期解析的确定性计划，离线可用。"""
    period = extract_period(question, today)
    start, end = parse_period(period)
    steps: list[PlanStep] = []

    if _has(question, *_BILL_DETAIL_WORDS):
        steps.append(
            PlanStep(
                skill="query_bill",
                input={"start": start.isoformat(), "end": end.isoformat()},
                reason="获取账期内的账单明细",
            )
        )
    if _has(question, *_SUMMARY_WORDS):
        steps.append(
            PlanStep(
                skill="summarize_cost",
                input={"period": period},
                reason="获取账期总成本与产品分布",
            )
        )
    if _has(question, *_NEW_RESOURCE_WORDS):
        steps.append(
            PlanStep(
                skill="tag_audit",
                input={"window": extract_window(question)},
                reason="查询新增资源的标签健康状况与缺失项",
            )
        )
    elif _has(question, *_ALLOCATION_WORDS):
        steps.append(
            PlanStep(
                skill="allocate_cost",
                input={"period": period, "tag_key": extract_tag_key(question)},
                reason="按标签维度归集成本，检查未分配占比",
            )
        )
    if _has(question, *_IDLE_WORDS):
        steps.append(
            PlanStep(
                skill="idle_detection",
                input={"cpu_threshold_pct": _IDLE_CPU_THRESHOLD_PCT, "days": _IDLE_DAYS},
                reason="识别疑似闲置资源",
            )
        )
    if _has(question, *_ANOMALY_WORDS):
        steps.append(
            PlanStep(
                skill="detect_anomaly",
                input={"period": period, "dimension": "product"},
                reason="以近 30 天基线定位成本异常",
            )
        )
    if _has(question, *_SUGGESTION_WORDS):
        steps.append(
            PlanStep(
                skill="search_best_practice",
                input={"query": question, "top_k": 3},
                reason="检索 FinOps 最佳实践作为建议依据",
            )
        )

    if not steps:
        steps.append(
            PlanStep(
                skill="summarize_cost",
                input={"period": period},
                reason="问题未命中特定意图，先给出账期概览",
            )
        )
    # 汇总口径优先，便于后续结论引用同一组数字
    steps.sort(key=lambda step: 0 if step.skill == "summarize_cost" else 1)
    return _dedup(steps)


def _valid_step(raw: Any, known: dict[str, Any]) -> PlanStep | None:
    if not isinstance(raw, dict):
        return None
    skill_name = str(raw.get("skill") or "")
    skill = known.get(skill_name)
    if skill is None:
        return None
    payload = raw.get("input") or {}
    if not isinstance(payload, dict):
        return None
    try:
        validated = skill.input_model.model_validate(payload)
    except ValidationError:
        return None
    return PlanStep(
        skill=skill_name,
        input=validated.model_dump(mode="json"),
        reason=str(raw.get("reason") or ""),
    )


def _extract_json_array(text: str) -> list[Any] | None:
    start = text.find("[")
    end = text.rfind("]")
    if start == -1 or end <= start:
        return None
    try:
        parsed = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, list) else None


async def _llm_plan(question: str, period: str) -> list[PlanStep] | None:
    llm = LLMClient()
    if not llm.configured:
        return None
    known = {skill.name: skill for skill in registry.all_skills()}
    tools_json = json.dumps([skill.describe() for skill in known.values()], ensure_ascii=False)
    user_prompt = render_prompt(
        "tasks/plan",
        tools=tools_json,
        question=question,
        period=period,
        today=date.today().isoformat(),
    )
    system_prompt = render_prompt("system/agent_system", tools=tools_json)
    try:
        text = await llm.complete(system=system_prompt, user=user_prompt)
    except LLMError as exc:
        logger.warning("LLM 规划失败，回退启发式规则: %s", exc)
        return None
    raw_steps = _extract_json_array(text)
    if not raw_steps:
        logger.warning("LLM 规划输出无法解析，回退启发式规则")
        return None
    steps = [_valid_step(raw, known) for raw in raw_steps]
    valid = _dedup([step for step in steps if step is not None])
    return valid or None


async def plan(question: str, today: date | None = None) -> tuple[list[PlanStep], str]:
    """返回 (步骤列表, 规划器名称)。"""
    period = extract_period(question, today)
    steps = await _llm_plan(question, period)
    if steps:
        steps = [step for step in steps if step.skill not in _EXECUTION_DEPENDENT_SKILLS]
        steps = pin_steps(_dedup(steps), period, question)
        if steps:
            return steps, "llm"
    return pin_steps(heuristic_plan(question, today), period, question), "heuristic"


def reflect(question: str, memory: RunMemory) -> list[PlanStep]:
    """复盘已完成结果，必要时补充步骤（规则版，最多 3 步）。"""
    period = memory.period
    extra: list[PlanStep] = []
    executed = memory.executed_skills()

    if _has(question, *_ANOMALY_WORDS) and "detect_anomaly" not in executed:
        extra.append(
            PlanStep(
                skill="detect_anomaly",
                input={"period": period, "dimension": "product"},
                reason="问题涉及成本异常，补充基线对比",
            )
        )

    if (
        _has(question, *_SUGGESTION_WORDS)
        and "recommendations" not in executed
        and ("idle_detection" in executed or "detect_anomaly" in executed)
    ):
        findings = _findings_from_memory(memory)
        if findings:
            extra.append(
                PlanStep(
                    skill="recommendations",
                    input={"period": period, "findings": findings},
                    reason="把已发现的浪费与异常转成优化动作",
                )
            )

    return [step for step in extra if not memory.seen(step.skill, step.input)][:MAX_REFLECT_STEPS]


def findings_from_memory(memory: RunMemory) -> list[dict[str, Any]]:
    """从已执行结果中提炼 findings（recommendations 的唯一事实来源）。"""
    return _findings_from_memory(memory)


def _findings_from_memory(memory: RunMemory) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    idle = memory.last_ok("idle_detection") or {}
    for item in (idle.get("items") or [])[:3]:
        resource_id = str(item.get("resource_id"))
        findings.append(
            {
                "kind": "idle",
                "summary": f"{resource_id}：{item.get('reason')}",
                "evidence_ref": f"idle_detection:{resource_id}",
            }
        )
    anomaly = memory.last_ok("detect_anomaly") or {}
    for item in (anomaly.get("anomalies") or [])[:2]:
        findings.append(
            {
                "kind": "anomaly",
                "summary": f"{item.get('key')} 实际 {item.get('actual')} 元，"
                f"基线 {item.get('expected')} 元（{item.get('sigma')}σ）",
                "evidence_ref": f"detect_anomaly:{item.get('key')}",
            }
        )
    allocation = memory.last_ok("allocate_cost") or {}
    unallocated = _to_decimal(allocation.get("unallocated_cost"))
    if unallocated and unallocated > 0:
        findings.append(
            {
                "kind": "tag_coverage",
                "summary": f"未分配成本 {allocation.get('unallocated_cost')} 元",
                "evidence_ref": f"allocate_cost:{allocation.get('tag_key')}",
            }
        )
    return findings


def _to_decimal(value: Any) -> Any:
    from decimal import Decimal, InvalidOperation

    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def tag_hint_map() -> dict[str, str]:
    """标签维度关键词映射（问题关键词 → tag_key）。"""
    return dict(_TAG_HINTS)


def execution_dependent_skills() -> list[str]:
    """依赖前置工具产出、只能由 reflect 追加的 Skill。"""
    return sorted(_EXECUTION_DEPENDENT_SKILLS)


def reflect_candidates(question: str) -> list[dict[str, Any]]:
    """reflect 补充规则在当前问题下的静态命中情况（不执行工具，供预览）。"""
    return [
        {
            "skill": "detect_anomaly",
            "matched": _has(question, *_ANOMALY_WORDS),
            "keywords": list(_ANOMALY_WORDS),
            "condition": "问题命中异常词，且初始计划/已执行技能不含 detect_anomaly",
            "requires": [],
        },
        {
            "skill": "recommendations",
            "matched": _has(question, *_SUGGESTION_WORDS),
            "keywords": list(_SUGGESTION_WORDS),
            "condition": (
                "问题命中建议词，且已执行 idle_detection 或 detect_anomaly，"
                "并能从结果中提取 findings（闲置/异常/未分配成本）"
            ),
            "requires": ["idle_detection", "detect_anomaly"],
        },
    ]


def trigger_catalog() -> list[dict[str, Any]]:
    """返回 9 个 Skill 的触发规则（与 heuristic_plan / reflect 共用同一份常量）。"""
    return [
        {
            "name": "summarize_cost",
            "kind": "keyword",
            "kind_label": "关键词触发（默认兜底）",
            "keywords": list(_SUMMARY_WORDS),
            "when": "问题命中汇总类关键词；未命中任何意图时也默认执行，并在计划中排序置首",
            "input_defaults": {"period": "extract_period 解析，默认上一自然月"},
            "notes": "汇总口径优先，后续结论引用同一组数字",
        },
        {
            "name": "query_bill",
            "kind": "keyword",
            "kind_label": "关键词触发",
            "keywords": list(_BILL_DETAIL_WORDS),
            "when": "问题询问账单明细、实例费用或账单行",
            "input_defaults": {
                "start": "账期起始日（pin_steps 覆盖）",
                "end": "账期次日，右开区间（pin_steps 覆盖）",
            },
            "notes": "start/end 由 pin_steps 强制钉死为问题解析账期",
        },
        {
            "name": "tag_audit",
            "kind": "keyword",
            "kind_label": "关键词触发",
            "keywords": list(_NEW_RESOURCE_WORDS),
            "when": "问题询问新增资源及其标签健康；命中时不再叠加 allocate_cost（互斥）",
            "input_defaults": {
                "window": "extract_window 取问题中先出现的时间窗口，默认 this_week",
            },
            "notes": "window 支持 today/this_week/this_month/last_month，pin_steps 会覆盖",
        },
        {
            "name": "allocate_cost",
            "kind": "keyword",
            "kind_label": "关键词触发",
            "keywords": list(_ALLOCATION_WORDS),
            "when": "问题涉及部门/分账/标签归集/超支，且未命中新增资源词",
            "input_defaults": {
                "period": "问题账期",
                "tag_key": "extract_tag_key 按关键词映射，默认 department",
            },
            "notes": "关键词映射："
            + "、".join(f"{hint}→{key}" for hint, key in _TAG_HINTS.items()),
        },
        {
            "name": "idle_detection",
            "kind": "keyword",
            "kind_label": "关键词触发",
            "keywords": list(_IDLE_WORDS),
            "when": "问题询问闲置、浪费或低负载资源",
            "input_defaults": {"cpu_threshold_pct": _IDLE_CPU_THRESHOLD_PCT, "days": _IDLE_DAYS},
            "notes": "结果进入 RunMemory，可作为 reflect 生成 recommendations 的 findings 来源",
        },
        {
            "name": "detect_anomaly",
            "kind": "keyword",
            "kind_label": "关键词触发（也可由 reflect 补充）",
            "keywords": list(_ANOMALY_WORDS),
            "when": (
                "问题命中异常/突增/超支或日成本/单日等日粒度词；"
                "reflect 发现未执行时也会补充"
            ),
            "input_defaults": {
                "period": "问题账期",
                "mode": "命中日粒度词为 daily，否则 baseline（pin_steps 钉死）",
                "dimension": (
                    "product（baseline 限定 product/instance/tag，"
                    "daily 限定 product/instance）"
                ),
                "mom_threshold_pct": "daily 固定 30（pin_steps 钉死）",
                "sigma_threshold": "daily 固定 3（pin_steps 钉死）",
            },
            "notes": (
                "baseline 以近 30 天为基线按 sigma 偏离检测；"
                "daily 逐日检测日环比 >30% 或滚动基线 3σ 上穿"
            ),
        },
        {
            "name": "search_best_practice",
            "kind": "keyword",
            "kind_label": "关键词触发（RAG 检索）",
            "keywords": list(_SUGGESTION_WORDS),
            "when": "问题命中建议/优化/降本/最佳实践等词",
            "input_defaults": {"query": "用户原始问题", "top_k": 3},
            "notes": "唯一触发 RAG 召回+重排的 Skill；只检索不生成，命中切片进入报告引用（≤5 条）",
        },
        {
            "name": "recommendations",
            "kind": "reflect",
            "kind_label": "仅 reflect 阶段触发",
            "keywords": list(_SUGGESTION_WORDS),
            "when": "命中建议词，且已执行 idle_detection 或 detect_anomaly，且能提取 findings",
            "input_defaults": {
                "period": "问题账期",
                "findings": "由 RunMemory 提炼的闲置/异常/未分配成本",
            },
            "notes": "执行依赖型 Skill：LLM 规划与启发式初始计划均剔除，只能由 reflect 追加",
        },
        {
            "name": "list_resources",
            "kind": "llm_only",
            "kind_label": "仅 LLM 规划可选",
            "keywords": [],
            "when": "启发式规则不会生成；仅配置 LLM 时由 tasks/plan 规划选择（如先盘点资源）",
            "input_defaults": {
                "resource_type": "可选",
                "region_id": "可选",
                "page": 1,
                "page_size": 50,
            },
            "notes": "只读资源清单；未配置 LLM 或回退启发式时不会出现该 Skill",
        },
    ]
