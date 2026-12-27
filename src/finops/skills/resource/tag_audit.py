"""resource.tag_audit —— 新增资源标签健康巡检（薄适配器，只读）。

窗口与合规计算在 domain/resource（windows.py / tags.py），
编排在 application/resource_tag_service.py，本文件只做 I/O 模型映射。
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from finops.composition.container import resource_tag_service
from finops.skills.base import BaseSkill
from finops.skills.registry import register


class TagAuditInput(BaseModel):
    window: Literal["today", "this_week", "this_month", "last_month"] = "this_week"
    resource_type: str | None = None


class TagAuditItem(BaseModel):
    resource_id: str
    resource_type: str
    region_id: str
    status: str
    tags: dict[str, str]
    created_at: str | None
    missing: list[str]
    invalid: dict[str, str]
    compliant: bool
    source: str = "tag"


class TagAuditCoverageItem(BaseModel):
    key: str
    tagged: int
    valid: int
    invalid: int
    missing: int
    total: int
    coverage: str
    threshold: int
    below_threshold: bool
    status: str


class TagAuditOutput(BaseModel):
    window: str
    start: str
    end: str
    total: int
    compliant: int
    missing_count: int
    invalid_count: int
    required_keys: list[str]
    coverage: list[TagAuditCoverageItem]
    coverage_threshold: int
    below_threshold_keys: list[str]
    alert: bool
    untagged_ids: list[str]
    items: list[TagAuditItem]


class TagAuditSkill(BaseSkill):
    name = "tag_audit"
    description = (
        "查询今天/本周/本月/上月新增资源及其标签健康状况（缺失必填键、非法值），只读。"
    )
    input_model = TagAuditInput
    output_model = TagAuditOutput

    async def run(self, payload: TagAuditInput) -> TagAuditOutput:  # type: ignore[override]
        result = resource_tag_service().new_resources(payload.window, payload.resource_type)
        return TagAuditOutput(
            window=result.window,
            start=result.start.isoformat(),
            end=result.end.isoformat(),
            total=result.total,
            compliant=result.compliant,
            missing_count=result.missing,
            invalid_count=result.invalid,
            required_keys=[rule.key for rule in result.policy],
            coverage=[
                TagAuditCoverageItem(**row.model_dump()) for row in result.coverage
            ],
            coverage_threshold=result.coverage_threshold,
            below_threshold_keys=list(result.below_threshold_keys),
            alert=result.alert,
            untagged_ids=list(result.untagged_ids),
            items=[
                TagAuditItem(
                    resource_id=item.resource_id,
                    resource_type=item.resource_type,
                    region_id=item.region_id,
                    status=item.status,
                    tags=item.tags,
                    created_at=item.created_at.isoformat() if item.created_at else None,
                    missing=item.tag_health.missing,
                    invalid=item.tag_health.invalid,
                    compliant=item.tag_health.status == "ok",
                    source=item.source,
                )
                for item in result.items
            ],
        )


register(TagAuditSkill())
