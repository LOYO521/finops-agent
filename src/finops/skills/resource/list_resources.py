"""resource.list_resources —— 资源清单分页查询（薄适配器）。"""

from __future__ import annotations

from pydantic import BaseModel, Field

from finops.composition.container import resource_service
from finops.skills.base import BaseSkill
from finops.skills.registry import register


class ListResourcesInput(BaseModel):
    resource_type: str | None = None
    region_id: str | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)


class ResourceItem(BaseModel):
    resource_id: str
    resource_type: str
    region_id: str
    status: str
    tags: dict[str, str]


class ListResourcesOutput(BaseModel):
    items: list[ResourceItem]
    total: int
    page: int
    page_size: int


class ListResourcesSkill(BaseSkill):
    name = "list_resources"
    description = "分页查询云资源快照（ECS/RDS/OSS/EIP），含标签键值对。"
    input_model = ListResourcesInput
    output_model = ListResourcesOutput

    async def run(self, payload: ListResourcesInput) -> ListResourcesOutput:  # type: ignore[override]
        page = resource_service().list_page(
            resource_type=payload.resource_type,
            region_id=payload.region_id,
            page=payload.page,
            page_size=payload.page_size,
        )
        return ListResourcesOutput(
            items=[ResourceItem(**item.model_dump()) for item in page.items],
            total=page.total,
            page=page.page,
            page_size=page.page_size,
        )


register(ListResourcesSkill())
