"""知识图谱接口契约（B 档）。"""

from __future__ import annotations

from pydantic import BaseModel, Field


class GraphHealthOut(BaseModel):
    ok: bool
    node_count: int = 0
    rel_count: int = 0
    message: str = ""


class ResourceTagsOut(BaseModel):
    resource_id: str
    tags: list[dict[str, str]]


class CostCenterAllocationOut(BaseModel):
    items: list[dict[str, str | float]]
    period: str | None = None
    totals: list[dict[str, str | float]] = []
    note: str = ""


class ResourceChainOut(BaseModel):
    resource_id: str
    chain: list[dict[str, object]]


class UntaggedOut(BaseModel):
    total: int
    sample: list[str]
    resources: int = 0          # 真实云资源（Resource）总数
    billing_items: int = 0      # 账单计费项（BillingItem）总数，不打标不算治理问题


class GraphQueryIn(BaseModel):
    """通用查询（白名单模板 + 参数）。"""

    template: str = Field(min_length=1, max_length=64)
    params: dict[str, str] = Field(default_factory=dict)
