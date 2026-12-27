"""看板聚合模型（契约见 specs/003-api-contract.md §7）。"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class KpiOut(BaseModel):
    key: str
    label: str
    value: str | None = None
    unit: str = ""
    delta_pct: str | None = None


class DashboardTrendPointOut(BaseModel):
    date: date
    label: str = ""
    cost: str


class DashboardTopProductOut(BaseModel):
    product_code: str
    product_name: str = ""
    product_category: str = ""
    cost: str
    share: str


class DashboardTopItemOut(BaseModel):
    key: str
    label: str
    cost: str
    share: str


class DashboardCostStructureOut(BaseModel):
    charge_type: str
    label: str
    cost: str
    share: str


class DashboardOverviewOut(BaseModel):
    period: str
    synced: bool
    data_cutoff: date | None = None
    granularity: str = "day"
    dimension: str = "product"
    kpis: list[KpiOut]
    trend: list[DashboardTrendPointOut]
    budget_line: str | None = None
    top_products: list[DashboardTopProductOut]
    top_items: list[DashboardTopItemOut] = Field(default_factory=list)
    cost_structure: list[DashboardCostStructureOut] = Field(default_factory=list)
