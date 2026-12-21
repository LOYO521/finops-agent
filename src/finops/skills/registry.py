"""Skill 注册表：统一注册、查找与 LLM 工具描述生成。"""

from __future__ import annotations

from typing import Any

from finops.skills.base import BaseSkill, SkillError

_REGISTRY: dict[str, BaseSkill] = {}
_bootstrapped = False


def register(skill: BaseSkill) -> BaseSkill:
    if skill.name in _REGISTRY:
        raise ValueError(f"skill 重复注册: {skill.name}")
    _REGISTRY[skill.name] = skill
    return skill


def bootstrap() -> None:
    """导入所有 skill 模块以触发注册（幂等）。"""
    global _bootstrapped
    if _bootstrapped:
        return
    _bootstrapped = True
    from finops.skills.analysis import detect_anomaly, recommendations  # noqa: F401
    from finops.skills.billing import query_bill, summarize_cost  # noqa: F401
    from finops.skills.knowledge import search_best_practice  # noqa: F401
    from finops.skills.resource import idle_detection, list_resources, tag_audit  # noqa: F401
    from finops.skills.tag import allocate_cost  # noqa: F401


def _ensure_bootstrap() -> None:
    if not _bootstrapped:
        bootstrap()


def get(name: str) -> BaseSkill:
    _ensure_bootstrap()
    try:
        return _REGISTRY[name]
    except KeyError as exc:
        raise SkillError("SKILL_NOT_FOUND", f"未注册的 skill: {name}") from exc


def all_skills() -> list[BaseSkill]:
    _ensure_bootstrap()
    return sorted(_REGISTRY.values(), key=lambda skill: skill.name)


def describe_for_llm() -> list[dict[str, Any]]:
    return [skill.describe() for skill in all_skills()]
