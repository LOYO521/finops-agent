"""账单相关响应模型（契约见 specs/003-api-contract.md §2）。"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel


class ProductShareOut(BaseModel):
    product_code: str
    product_name: str = ""
    product_category: str = ""
    cost: str
    share: str


class BillSummaryOut(BaseModel):
    period: str
    total: str
    by_product: list[ProductShareOut]
    currency: str = "CNY"


class TrendPointOut(BaseModel):
    date: date
    cost: str


class BillTrendOut(BaseModel):
    start: date
    end: date
    series: list[TrendPointOut]


class TopInstanceOut(BaseModel):
    instance_id: str
    product_code: str
    product_name: str = ""
    product_category: str = ""
    cost: str


class TopInstancesOut(BaseModel):
    period: str
    order: str
    items: list[TopInstanceOut]
