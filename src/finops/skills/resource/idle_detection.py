"""resource.idle_detection —— 基于配置规则的闲置资源识别（薄适配器）。

I/O 模型保持不变；规则匹配逻辑在 domain/resource/idle.py，
规则来源与资源快照经 ResourceService（application/resource_service）注入。
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from finops.composition.container import resource_service
from finops.skills.base import BaseSkill
from finops.skills.registry import register


class IdleDetectionInput(BaseModel):
    resource_type: str | None = None
    cpu_threshold_pct: float = Field(default=5.0, ge=0, le=100)
    days: int = Field(default=7, ge=1, le=90)


class IdleItem(BaseModel):
    resource_id: str
    resource_type: str
    reason: str
    evidence: dict[str, Any]


class IdleDetectionOutput(BaseModel):
    items: list[IdleItem]
    rules_applied: int


class IdleDetectionSkill(BaseSkill):
    name = "idle_detection"
    description = "按 config/idle_rules.yaml 规则识别疑似闲置资源，每条结果附原因与证据。"
    input_model = IdleDetectionInput
    output_model = IdleDetectionOutput

    async def run(self, payload: IdleDetectionInput) -> IdleDetectionOutput:  # type: ignore[override]
        result = resource_service().idle(
            resource_type=payload.resource_type,
            cpu_threshold_pct=payload.cpu_threshold_pct,
            days=payload.days,
        )
        return IdleDetectionOutput(
            items=[IdleItem(**item.model_dump()) for item in result.items],
            rules_applied=result.rules_applied,
        )


register(IdleDetectionSkill())
