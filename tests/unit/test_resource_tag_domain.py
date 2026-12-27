"""标签策略领域单测：策略解析、健康评估与修复赋值校验。"""

from __future__ import annotations

import pytest

from finops.domain.resource.model import ResourceRecord
from finops.domain.resource.tags import (
    TagPolicy,
    TagRule,
    evaluate_tag_health,
    validate_tag_assignment,
)
from finops.domain.shared.errors import DomainError

_POLICY_DATA = {
    "required": {
        "department": {},
        "env": {"allowed_values": ["prod", "staging", "dev", "test"]},
    }
}


def _record(tags: dict[str, str]) -> ResourceRecord:
    return ResourceRecord(
        resource_id="i-1",
        resource_type="ecs",
        region_id="cn-hangzhou",
        status="Running",
        tags=tags,
    )


def test_policy_parse_mapping_form() -> None:
    policy = TagPolicy.parse(_POLICY_DATA)
    assert policy.required_keys == ("department", "env")
    env_rule = policy.rule_of("env")
    assert isinstance(env_rule, TagRule)
    assert env_rule.allowed_values == ("prod", "staging", "dev", "test")


def test_policy_parse_list_form() -> None:
    policy = TagPolicy.parse(
        {"required": ["department", {"key": "env", "allowed_values": ["prod"]}]}
    )
    assert policy.required_keys == ("department", "env")
    env_rule = policy.rule_of("env")
    assert env_rule is not None and env_rule.allowed_values == ("prod",)


def test_health_ok() -> None:
    policy = TagPolicy.parse(_POLICY_DATA)
    health = evaluate_tag_health(_record({"department": "platform", "env": "prod"}), policy)
    assert health.status == "ok"
    assert health.compliant


def test_health_missing_and_invalid_reported_together() -> None:
    policy = TagPolicy.parse(_POLICY_DATA)
    health = evaluate_tag_health(_record({"env": "prd"}), policy)
    assert health.status == "missing"
    assert health.missing == ("department",)
    assert health.invalid == (("env", "prd"),)


def test_health_invalid_only() -> None:
    policy = TagPolicy.parse({"required": {"env": {"allowed_values": ["prod", "dev"]}}})
    health = evaluate_tag_health(_record({"env": "prd"}), policy)
    assert health.status == "invalid"
    assert health.missing == ()
    assert health.invalid == (("env", "prd"),)


def test_validate_assignment_allows_policy_value_and_custom_key() -> None:
    policy = TagPolicy.parse(_POLICY_DATA)
    validate_tag_assignment(policy, "env", "prod")
    validate_tag_assignment(policy, "owner", "alice")  # 策略外键放行


def test_validate_assignment_rejects_out_of_policy_value() -> None:
    policy = TagPolicy.parse(_POLICY_DATA)
    with pytest.raises(DomainError) as excinfo:
        validate_tag_assignment(policy, "env", "prd")
    assert excinfo.value.code == "INVALID_TAG_VALUE"
