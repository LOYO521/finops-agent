"""成本中心上下文领域模型（只读聚合视图）。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from finops.domain.shared.money import Money, Share
from finops.domain.shared.period import Period


@dataclass(frozen=True)
class ProductCost:
    product_code: str
    day: Money
    month: Money
    share: Share
    product_name: str = ""
    product_category: str = ""


@dataclass(frozen=True)
class AppCodeCost:
    app_code: str
    day: Money
    month: Money
    products: tuple[ProductCost, ...]


@dataclass(frozen=True)
class CostCenterCost:
    cost_center: str
    day: Money
    month: Money
    products: tuple[str, ...]
    app_codes: tuple[AppCodeCost, ...]
    product_names: tuple[str, ...] = ()
    product_categories: tuple[str, ...] = ()

    @property
    def app_code_count(self) -> int:
        return len(self.app_codes)


@dataclass(frozen=True)
class UnallocatedCost:
    """未分配成本拆解条目：按 (产品, 实例) 聚合的当天与当月成本。"""

    product_code: str
    day: Money
    month: Money
    share: Share
    instance_id: str | None = None
    product_name: str = ""
    product_category: str = ""


@dataclass(frozen=True)
class CostCenterOverview:
    """账期成本中心树 + 指定日期的当日成本。"""

    period: Period
    day: date
    cost_center_key: str
    app_code_key: str
    total_day: Money
    total_month: Money
    unallocated_day: Money
    unallocated_month: Money
    cost_centers: tuple[CostCenterCost, ...]
    unallocated_items: tuple[UnallocatedCost, ...] = ()
