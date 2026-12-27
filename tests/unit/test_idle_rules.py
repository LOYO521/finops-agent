"""闲置识别规则单测（AC-02.2）。"""

from __future__ import annotations

from datetime import UTC, datetime

from finops.db.sqlite.repositories import resources_repo
from finops.db.sqlite.session import get_session_factory, init_db
from finops.domain.resource.model import ResourceRecord
from finops.skills import registry


def _seed_resources() -> None:
    init_db()
    session = get_session_factory()()
    now = datetime.now(UTC)
    try:
        records = [
            ResourceRecord(
                "i-lowcpu",
                "ecs",
                "cn-hangzhou",
                "Running",
                {},
                {"cpu_avg_pct": 2.0, "stopped_days": 0},
                now,
            ),
            ResourceRecord(
                "i-stopped",
                "ecs",
                "cn-hangzhou",
                "Stopped",
                {},
                {"cpu_avg_pct": 0.0, "stopped_days": 10},
                now,
            ),
            ResourceRecord(
                "i-healthy",
                "ecs",
                "cn-hangzhou",
                "Running",
                {},
                {"cpu_avg_pct": 45.0, "stopped_days": 0},
                now,
            ),
            ResourceRecord(
                "eip-free", "eip", "cn-hangzhou", "Available", {}, {"bound": False}, now
            ),
        ]
        for record in records:
            resources_repo.upsert_resource(session, record)
        session.commit()
    finally:
        session.close()


async def test_idle_rules_hit_expected_resources(app_env) -> None:
    _seed_resources()
    skill = registry.get("idle_detection")
    output = await skill.run(skill.input_model.model_validate({"cpu_threshold_pct": 5, "days": 7}))
    resource_ids = {item.resource_id for item in output.items}

    assert {"i-lowcpu", "i-stopped", "eip-free"} <= resource_ids
    assert "i-healthy" not in resource_ids
    assert all(item.reason for item in output.items)
    assert all(item.evidence.get("rule_id") for item in output.items)
    assert output.rules_applied >= 5


async def test_cpu_threshold_override(app_env) -> None:
    _seed_resources()
    skill = registry.get("idle_detection")
    output = await skill.run(skill.input_model.model_validate({"cpu_threshold_pct": 50, "days": 7}))
    assert "i-healthy" in {item.resource_id for item in output.items}


async def test_resource_type_case_insensitive(app_env) -> None:
    """LLM 常传大写 ECS，Skill 需按库内小写类型过滤。"""
    _seed_resources()
    skill = registry.get("idle_detection")
    output = await skill.run(
        skill.input_model.model_validate(
            {"resource_type": "ECS", "cpu_threshold_pct": 5, "days": 7}
        )
    )
    resource_ids = {item.resource_id for item in output.items}
    assert "i-lowcpu" in resource_ids
    assert "eip-free" not in resource_ids
