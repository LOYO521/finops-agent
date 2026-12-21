"""tag.allocate_cost —— 按标签归集成本并输出分账结果（薄适配器）。

I/O 模型保持不变，逻辑委托 TagAllocationService（application/tag_allocation_service）；
skill 只计算不落库（持久化由 /tags/allocation 与重算作业触发）。
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from finops.composition.container import tag_allocation_service
from finops.core.errors import AppError
from finops.domain.shared.period import Period
from finops.skills.base import BaseSkill, SkillError
from finops.skills.registry import register


class AllocateCostInput(BaseModel):
    period: str = Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    tag_key: str = Field(min_length=1, description="归集维度，如 department")
    mapping: dict[str, str] | None = Field(default=None, description="标签值 -> 业务单元的可选映射")


class AllocationItem(BaseModel):
    tag_value: str
    business_unit: str
    cost: str
    share: str


class AllocateCostOutput(BaseModel):
    period: str
    tag_key: str
    items: list[AllocationItem]
    unallocated_cost: str
    total: str


class AllocateCostSkill(BaseSkill):
    name = "allocate_cost"
    description = "按指定标签键归集账期成本，未打标金额进入 __UNALLOCATED__ 桶。"
    input_model = AllocateCostInput
    output_model = AllocateCostOutput

    async def run(self, payload: AllocateCostInput) -> AllocateCostOutput:  # type: ignore[override]
        try:
            Period.parse(payload.period)
        except ValueError as exc:
            raise SkillError("INVALID_PERIOD", str(exc)) from exc
        try:
            result = tag_allocation_service().allocate(
                payload.period, payload.tag_key, payload.mapping, persist=False
            )
        except AppError as exc:
            raise SkillError(exc.code, exc.message) from exc
        return AllocateCostOutput(
            period=payload.period,
            tag_key=payload.tag_key,
            items=[AllocationItem(**item.model_dump()) for item in result.items],
            unallocated_cost=result.unallocated_cost,
            total=result.total,
        )


register(AllocateCostSkill())
