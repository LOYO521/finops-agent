"""规划器与记忆的纯逻辑单测。"""

from __future__ import annotations

from datetime import date

from finops.agent import planner
from finops.agent.memory import RunMemory
from finops.agent.planner import (
    extract_anomaly_mode,
    extract_period,
    extract_tag_key,
    extract_window,
    heuristic_plan,
    pin_steps,
    reflect,
)
from finops.agent.schemas import PlanStep, ToolResult


def test_extract_period_prefers_explicit_year_month() -> None:
    assert extract_period("看看 2026-11 的账单") == "2026-11"
    assert extract_period("2026年3月成本") == "2026-03"


def test_extract_period_month_only_rolls_back_year() -> None:
    assert extract_period("11 月成本多少", today=date(2026, 12, 12)) == "2026-11"
    assert extract_period("3 月的账单", today=date(2026, 1, 5)) == "2025-03"


def test_extract_period_defaults_to_previous_month() -> None:
    assert extract_period("最近花了多少", today=date(2026, 12, 12)) == "2026-11"


def test_extract_tag_key_from_hints() -> None:
    assert extract_tag_key("按部门看成本") == "department"
    assert extract_tag_key("按项目分账") == "project"
    assert extract_tag_key("看看环境维度") == "env"
    assert extract_tag_key("分账情况") == "department"


def test_extract_window_prefers_first_mention() -> None:
    assert extract_window("本周，本月，上月，今天新增了哪些资源") == "this_week"
    assert extract_window("今天新增了哪些资源") == "today"
    assert extract_window("上个月新购的机器标签齐吗") == "last_month"
    assert extract_window("看看新增资源") == "this_week"


def test_heuristic_plan_tag_audit_excludes_allocation() -> None:
    steps = heuristic_plan("本周新增了哪些资源？标签情况如何", today=date(2026, 12, 12))
    assert [step.skill for step in steps] == ["tag_audit"]
    assert steps[0].input == {"window": "this_week"}


def test_pin_steps_pins_tag_audit_window() -> None:
    steps = [PlanStep(skill="tag_audit", input={"window": "last_month"})]
    pinned = pin_steps(steps, "2026-11", "今天新增了哪些资源")
    assert pinned[0].input["window"] == "today"


def test_heuristic_plan_covers_department_question() -> None:
    steps = heuristic_plan("11 月哪些部门成本超支？", today=date(2026, 12, 12))
    skills = [step.skill for step in steps]
    assert skills[0] == "summarize_cost"
    assert "allocate_cost" in skills
    assert "detect_anomaly" in skills
    allocate = next(step for step in steps if step.skill == "allocate_cost")
    assert allocate.input == {"period": "2026-11", "tag_key": "department"}


def test_heuristic_plan_falls_back_to_summary() -> None:
    steps = heuristic_plan("你好", today=date(2026, 12, 12))
    assert [step.skill for step in steps] == ["summarize_cost"]


def test_reflect_adds_anomaly_when_missing() -> None:
    memory = RunMemory(question="11 月成本异常吗", period="2026-11")
    steps = reflect("11 月成本异常吗", memory)
    assert [step.skill for step in steps] == ["detect_anomaly"]


def test_reflect_builds_recommendations_from_findings() -> None:
    memory = RunMemory(question="闲置资源怎么优化", period="2026-11")
    step = PlanStep(skill="idle_detection", input={"days": 7})
    memory.record(
        step,
        ToolResult(
            skill="idle_detection",
            ok=True,
            input=step.input,
            output={"items": [{"resource_id": "i-1", "reason": "CPU 低"}]},
        ),
    )
    steps = reflect("闲置资源怎么优化", memory)
    assert [item.skill for item in steps] == ["recommendations"]
    findings = steps[0].input["findings"]
    assert findings[0]["evidence_ref"] == "idle_detection:i-1"


def test_memory_dedup_by_skill_and_params() -> None:
    memory = RunMemory(question="q", period="2026-11")
    step = PlanStep(skill="summarize_cost", input={"period": "2026-11"})
    assert not memory.seen(step.skill, step.input)
    memory.record(step, ToolResult(skill=step.skill, ok=True, input=step.input, output={}))
    assert memory.seen(step.skill, step.input)
    assert not memory.seen(step.skill, {"period": "2026-10"})


def test_pin_steps_overrides_llm_facts() -> None:
    """LLM 可能编造年份/维度，账期与标签键必须由代码覆盖。"""
    steps = [
        PlanStep(skill="summarize_cost", input={"period": "2024-11"}),
        PlanStep(skill="query_bill", input={"start": "2024-11-01", "end": "2024-12-01"}),
        PlanStep(skill="allocate_cost", input={"period": "2024-11", "tag_key": "env"}),
        PlanStep(skill="detect_anomaly", input={"period": "2024-11", "dimension": "unknown"}),
    ]
    pinned = pin_steps(steps, "2026-11", "按项目分账，检查异常")

    assert pinned[0].input["period"] == "2026-11"
    assert pinned[1].input == {"start": "2026-11-01", "end": "2026-12-01"}
    assert pinned[2].input == {"period": "2026-11", "tag_key": "project"}
    assert pinned[3].input["dimension"] == "product"


async def test_plan_drops_llm_recommendations(monkeypatch) -> None:
    """recommendations 只能由 reflect 依据真实工具产出追加，LLM 不得直接规划。"""

    async def fake_llm(question: str, period: str) -> list[PlanStep]:
        return [
            PlanStep(skill="summarize_cost", input={"period": "2024-11"}),
            PlanStep(
                skill="recommendations",
                input={
                    "period": "2024-11",
                    "findings": [{"kind": "idle", "summary": "编造", "evidence_ref": "made-up"}],
                },
            ),
        ]

    monkeypatch.setattr(planner, "_llm_plan", fake_llm)
    steps, planner_name = await planner.plan("2026-11 总成本", today=date(2026, 12, 12))

    assert planner_name == "llm"
    assert [step.skill for step in steps] == ["summarize_cost"]
    assert steps[0].input["period"] == "2026-11"


def test_extract_anomaly_mode_detects_daily_words() -> None:
    assert extract_anomaly_mode("11 月日成本异常吗") == "daily"
    assert extract_anomaly_mode("每天成本有暴涨吗") == "daily"
    assert extract_anomaly_mode("按日看成本趋势") == "daily"
    assert extract_anomaly_mode("11 月成本异常吗") == "baseline"
    assert extract_anomaly_mode("最近花了多少") == "baseline"


def test_pin_steps_pins_daily_anomaly_payload_over_llm_tampering() -> None:
    """daily 模式整块替换：LLM 编造的阈值/模式/维度必须被钉死。"""
    steps = [
        PlanStep(
            skill="detect_anomaly",
            input={
                "period": "2024-11",
                "mode": "baseline",
                "dimension": "tag",
                "mom_threshold_pct": 1,
                "sigma_threshold": 0.1,
                "threshold_sigma": 9,
            },
        )
    ]
    pinned = pin_steps(steps, "2026-11", "11 月日成本哪里异常？")
    assert pinned[0].input == {
        "period": "2026-11",
        "mode": "daily",
        "dimension": "product",
        "mom_threshold_pct": 30,
        "sigma_threshold": 3,
    }


def test_pin_steps_keeps_daily_instance_dimension() -> None:
    step = PlanStep(
        skill="detect_anomaly",
        input={"dimension": "instance", "sigma_threshold": 1},
    )
    pinned = pin_steps([step], "2026-11", "单日成本按实例看")
    assert pinned[0].input == {
        "period": "2026-11",
        "mode": "daily",
        "dimension": "instance",
        "mom_threshold_pct": 30,
        "sigma_threshold": 3,
    }


def test_pin_steps_pins_baseline_anomaly_payload_over_llm_tampering() -> None:
    step = PlanStep(
        skill="detect_anomaly",
        input={
            "period": "2024-11",
            "dimension": "owner",
            "threshold_sigma": 9,
            "mom_threshold_pct": 1,
            "mode": "daily",
        },
    )
    pinned = pin_steps([step], "2026-11", "11 月成本异常吗")
    assert pinned[0].input == {
        "period": "2026-11",
        "mode": "baseline",
        "dimension": "product",
        "threshold_sigma": 2.0,
    }


def test_pin_steps_keeps_valid_baseline_dimension() -> None:
    step = PlanStep(skill="detect_anomaly", input={"dimension": "tag", "threshold_sigma": 5})
    pinned = pin_steps([step], "2026-11", "11 月哪个标签异常")
    assert pinned[0].input == {
        "period": "2026-11",
        "mode": "baseline",
        "dimension": "tag",
        "threshold_sigma": 2.0,
    }


def test_heuristic_plan_daily_anomaly_becomes_daily_after_pin() -> None:
    question = "11 月日成本哪里异常"
    steps = heuristic_plan(question, today=date(2026, 12, 12))
    detect = next(step for step in steps if step.skill == "detect_anomaly")
    assert detect.input == {"period": "2026-11", "dimension": "product"}

    pinned = pin_steps(steps, "2026-11", question)
    pinned_detect = next(step for step in pinned if step.skill == "detect_anomaly")
    assert pinned_detect.input == {
        "period": "2026-11",
        "mode": "daily",
        "dimension": "product",
        "mom_threshold_pct": 30,
        "sigma_threshold": 3,
    }


def test_reflect_adds_anomaly_step_pinned_to_daily() -> None:
    question = "11 月日成本异常吗"
    memory = RunMemory(question=question, period="2026-11")
    steps = reflect(question, memory)
    assert [step.skill for step in steps] == ["detect_anomaly"]
    assert steps[0].input == {"period": "2026-11", "dimension": "product"}

    pinned = pin_steps(steps, "2026-11", question)
    assert pinned[0].input["mode"] == "daily"
    assert pinned[0].input["mom_threshold_pct"] == 30
    assert pinned[0].input["sigma_threshold"] == 3


async def test_plan_pins_tampered_llm_anomaly_thresholds(monkeypatch) -> None:
    async def fake_llm(question: str, period: str) -> list[PlanStep]:
        return [
            PlanStep(skill="summarize_cost", input={"period": "2024-11"}),
            PlanStep(
                skill="detect_anomaly",
                input={
                    "period": "2024-11",
                    "mode": "baseline",
                    "dimension": "tag",
                    "mom_threshold_pct": 5,
                    "sigma_threshold": 0.5,
                },
            ),
        ]

    monkeypatch.setattr(planner, "_llm_plan", fake_llm)
    steps, planner_name = await planner.plan("2026-11 日成本异常吗", today=date(2026, 12, 12))

    assert planner_name == "llm"
    assert steps[0].input["period"] == "2026-11"
    detect = next(step for step in steps if step.skill == "detect_anomaly")
    assert detect.input == {
        "period": "2026-11",
        "mode": "daily",
        "dimension": "product",
        "mom_threshold_pct": 30,
        "sigma_threshold": 3,
    }


async def test_plan_falls_back_to_heuristic_when_llm_empty(monkeypatch) -> None:
    async def fake_llm(question: str, period: str) -> None:
        return None

    monkeypatch.setattr(planner, "_llm_plan", fake_llm)
    steps, planner_name = await planner.plan("2026-11 总成本", today=date(2026, 12, 12))

    assert planner_name == "heuristic"
    assert steps[0].skill == "summarize_cost"
    assert steps[0].input["period"] == "2026-11"
