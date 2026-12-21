"""成本中心 → AppCode → 产品 响应模型（契约见 specs/003-api-contract.md §4）。"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class ProductCostOut(BaseModel):
    product_code: str
    product_name: str = ""
    product_category: str = ""
    day_cost: str
    month_cost: str
    share: str


class AppCodeCostOut(BaseModel):
    app_code: str
    day_cost: str
    month_cost: str
    products: list[ProductCostOut]


class CostCenterCostOut(BaseModel):
    cost_center: str
    app_code_count: int
    day_cost: str
    month_cost: str
    products: list[str]
    product_names: list[str] = Field(default_factory=list)
    product_categories: list[str] = Field(default_factory=list)
    app_codes: list[AppCodeCostOut]


class UnallocatedCostOut(BaseModel):
    """未分配成本条目：按 (产品, 实例) 拆解的当天与当月成本。"""

    product_code: str
    product_name: str = ""
    product_category: str = ""
    instance_id: str | None = None
    day_cost: str
    month_cost: str
    share: str
    in_snapshot: bool = False


class CostCenterOverviewOut(BaseModel):
    period: str
    date: date
    cost_center_key: str
    app_code_key: str
    total_day: str
    total_month: str
    unallocated_day: str
    unallocated_month: str
    unallocated_items: list[UnallocatedCostOut] = Field(default_factory=list)
    cost_centers: list[CostCenterCostOut]
