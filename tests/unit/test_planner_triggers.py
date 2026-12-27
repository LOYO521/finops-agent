"""Skill 触发规则目录 / 反思候选 / 标签映射单测（与 planner 常量同源）。"""

from __future__ import annotations

from finops.agent import planner
from finops.skills import registry


def test_trigger_catalog_covers_all_registered_skills() -> None:
    names = [item["name"] for item in planner.trigger_catalog()]
    assert len(names) == len(set(names))
    assert set(names) == {skill.name for skill in registry.all_skills()}
    assert len(names) == 9


def test_trigger_catalog_kinds_and_labels() -> None:
    catalog = {item["name"]: item for item in planner.trigger_catalog()}
    assert catalog["recommendations"]["kind"] == "reflect"
    assert catalog["list_resources"]["kind"] == "llm_only"
    assert catalog["list_resources"]["keywords"] == []
    for name, item in catalog.items():
        if name not in {"recommendations", "list_resources"}:
            assert item["kind"] == "keyword", name
        assert item["kind_label"]
        assert item["when"]
        assert item["notes"]
        assert item["input_defaults"]
    assert "默认兜底" in catalog["summarize_cost"]["kind_label"]
    assert "RAG" in catalog["search_best_practice"]["kind_label"]
    assert "department" in catalog["allocate_cost"]["notes"]
    assert catalog["search_best_practice"]["input_defaults"] == {
        "query": "用户原始问题",
        "top_k": 3,
    }
    assert "超支" in catalog["detect_anomaly"]["keywords"]
    assert "部门" in catalog["allocate_cost"]["keywords"]
    assert "总成本" in catalog["summarize_cost"]["keywords"]


def test_tag_hint_map_and_execution_dependent_skills() -> None:
    hints = planner.tag_hint_map()
    assert hints["部门"] == "department"
    assert hints["项目"] == "project"
    assert hints["成本中心"] == "cost_center"
    hints["注入"] = "x"
    assert "注入" not in planner.tag_hint_map()
    assert planner.execution_dependent_skills() == ["recommendations"]


def test_reflect_candidates_match_keywords() -> None:
    matched = {
        item["skill"]: item
        for item in planner.reflect_candidates("2026-11 哪些部门成本超支，有优化建议吗？")
    }
    assert matched["detect_anomaly"]["matched"] is True
    assert matched["recommendations"]["matched"] is True
    assert matched["recommendations"]["requires"] == ["idle_detection", "detect_anomaly"]
    assert matched["detect_anomaly"]["requires"] == []
    assert "超支" in matched["detect_anomaly"]["keywords"]

    quiet = {item["skill"]: item for item in planner.reflect_candidates("看看本月总成本")}
    assert quiet["detect_anomaly"]["matched"] is False
    assert quiet["recommendations"]["matched"] is False
