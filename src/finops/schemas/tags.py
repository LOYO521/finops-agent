"""标签分账请求/响应模型（契约见 specs/003-api-contract.md §4）。"""

from __future__ import annotations

from pydantic import BaseModel, Field

PERIOD_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"


class AllocationItemOut(BaseModel):
    tag_value: str
    business_unit: str
    cost: str
    share: str


class TagKeyStatOut(BaseModel):
    """当期账单动态发现的标签键统计（按覆盖金额降序）。"""

    tag_key: str
    covered_cost: str
    coverage: str
    value_count: int


class UnallocatedItemOut(BaseModel):
    """未分配成本条目：按 (产品, 实例) 拆解。"""

    product_code: str
    product_name: str = ""
    product_category: str = ""
    instance_id: str | None = None
    cost: str
    share: str
    in_snapshot: bool = False


class AllocationOut(BaseModel):
    period: str
    tag_key: str
    items: list[AllocationItemOut]
    unallocated_cost: str
    total: str
    available_keys: list[TagKeyStatOut] = Field(default_factory=list)
    unallocated_items: list[UnallocatedItemOut] = Field(default_factory=list)


class RecomputeIn(BaseModel):
    period: str = Field(pattern=PERIOD_PATTERN)
    tag_key: str = Field(min_length=1, max_length=64, default="department")


class JobAcceptedOut(BaseModel):
    job_id: str
    status: str = "queued"
