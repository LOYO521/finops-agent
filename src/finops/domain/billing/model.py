"""账单上下文领域模型。

BillRecord 保留 Decimal 金额：它是持久化/同步边界的原始记录；
聚合结果（CostSummary / ProductShare）统一用 Money / Share 值对象表达。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money, Share
from finops.domain.shared.period import DateRange, Period


@dataclass(frozen=True)
class BillRecord:
    """按（日期, 产品, 实例）聚合后的账单记录，粒度契约见 specs/002-data-model.md。"""

    bill_date: date
    product_code: str
    cost: Decimal
    instance_id: str | None = None
    currency: str = "CNY"
    tags: dict[str, str] = field(default_factory=dict)
    # 云上 ProductName（中文名）；历史数据可能为空，展示时按 code 映射兜底
    product_name: str | None = None
    # 计费方式：postpaid / prepaid / spot（见 domain/billing/charge_types.py）
    charge_type: str = "postpaid"


@dataclass(frozen=True)
class ProductShare:
    """产品维度成本与占比。"""

    product_code: str
    cost: Money
    share: Share
    product_name: str = ""
    product_category: str = ""


@dataclass(frozen=True)
class CostSummary:
    """账期成本汇总（聚合结果）。

    不变式：各产品成本之和必须等于总成本，由工厂 CostSummaryCalculator 保证。
    """

    period: Period
    total: Money
    by_product: tuple[ProductShare, ...]
    currency: str = "CNY"

    def __post_init__(self) -> None:
        parts = Money.zero()
        for item in self.by_product:
            parts = parts + item.cost
        if parts.amount != self.total.amount:
            raise DomainError("SUMMARY_INVARIANT", "产品成本之和必须等于账期总成本")

    def top_product(self) -> ProductShare | None:
        return self.by_product[0] if self.by_product else None


@dataclass(frozen=True)
class TrendPoint:
    date: date
    cost: Money


@dataclass(frozen=True)
class TrendSeries:
    """趋势序列：窗口内逐日成本（缺失日期已补零）。"""

    window: DateRange
    points: tuple[TrendPoint, ...]


@dataclass(frozen=True)
class BillDetails:
    """账单明细读模型：明细列表 + 合计。"""

    bills: tuple[BillRecord, ...]
    total: Money
