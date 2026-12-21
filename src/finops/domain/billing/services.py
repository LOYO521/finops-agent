"""账单领域服务：成本汇总与趋势补零，纯计算、零 IO、可纯内存测试。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date

from finops.domain.billing.model import CostSummary, ProductShare, TrendPoint, TrendSeries
from finops.domain.billing.product_categories import product_category
from finops.domain.billing.product_names import product_display_name
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money, Share
from finops.domain.shared.period import DateRange, Period


class CostSummaryCalculator:
    """账期成本汇总计算器。

    输入为适配器已按产品聚合好的 (产品码, 产品名, 金额) 序列（聚合仍由 SQL 完成，
    保证大账期不把全量明细拉进内存）；占比计算、总量汇总与不变式校验在此完成。
    """

    @staticmethod
    def calculate(
        period: Period, product_costs: Sequence[tuple[str, str, Money]]
    ) -> CostSummary:
        if not product_costs:
            raise DomainError("BILL_NOT_SYNCED", f"账期 {period.label} 无账单数据")
        total = Money.zero()
        for _product_code, _product_name, cost in product_costs:
            total = total + cost
        by_product = tuple(
            ProductShare(
                product_code=product_code,
                product_name=product_display_name(product_code, product_name),
                product_category=product_category(product_code, product_name),
                cost=cost,
                share=Share.of(cost.amount, total.amount),
            )
            for product_code, product_name, cost in product_costs
        )
        return CostSummary(period=period, total=total, by_product=by_product)


class TrendBuilder:
    """趋势序列构建：按窗口逐日补零（缺失日期成本为 0）。"""

    @staticmethod
    def build(window: DateRange, daily: Mapping[date, Money]) -> TrendSeries:
        if not daily:
            raise DomainError("BILL_NOT_SYNCED", f"区间 {window.start}~{window.end} 无账单数据")
        points = tuple(
            TrendPoint(date=day, cost=daily.get(day, Money.zero())) for day in window.iter_days()
        )
        return TrendSeries(window=window, points=points)
