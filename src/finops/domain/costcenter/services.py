"""成本中心领域服务：由账单标签构建两级归集树，纯计算、零 IO。"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import date
from decimal import Decimal

from finops.domain.billing.model import BillRecord
from finops.domain.billing.product_categories import product_category
from finops.domain.billing.product_names import product_display_name
from finops.domain.costcenter.model import (
    AppCodeCost,
    CostCenterCost,
    CostCenterOverview,
    ProductCost,
    UnallocatedCost,
)
from finops.domain.enums import UNALLOCATED
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money, Share, quantize_cent
from finops.domain.shared.period import Period
from finops.domain.shared.tags import lookup_tag

_ZERO = Decimal("0")


class CostCenterBuilder:
    """按 (成本中心, AppCode, 产品) 归集当月/当日成本并排序成树。"""

    @staticmethod
    def build(
        period: Period,
        day: date,
        records: Sequence[BillRecord],
        cost_center_key: str = "cost_center",
        app_code_key: str = "app_code",
    ) -> CostCenterOverview:
        if not records:
            raise DomainError("BILL_NOT_SYNCED", "该账期尚未同步账单，请先执行 make sync")

        month: dict[tuple[str, str, str], Decimal] = defaultdict(lambda: _ZERO)
        day_cost: dict[tuple[str, str, str], Decimal] = defaultdict(lambda: _ZERO)
        unalloc_month: dict[tuple[str, str], Decimal] = defaultdict(lambda: _ZERO)
        unalloc_day: dict[tuple[str, str], Decimal] = defaultdict(lambda: _ZERO)
        names: dict[str, str] = {}
        for record in records:
            tags = record.tags or {}
            cost_center = lookup_tag(tags, cost_center_key) or UNALLOCATED
            app_code = lookup_tag(tags, app_code_key) or UNALLOCATED
            if record.product_name and record.product_code not in names:
                names[record.product_code] = record.product_name
            key = (cost_center, app_code, record.product_code)
            month[key] += record.cost
            if record.bill_date == day:
                day_cost[key] += record.cost
            if cost_center == UNALLOCATED:
                unalloc_key = (record.product_code, record.instance_id or "")
                unalloc_month[unalloc_key] += record.cost
                if record.bill_date == day:
                    unalloc_day[unalloc_key] += record.cost

        cc_month: dict[str, Decimal] = defaultdict(lambda: _ZERO)
        cc_day: dict[str, Decimal] = defaultdict(lambda: _ZERO)
        app_month: dict[tuple[str, str], Decimal] = defaultdict(lambda: _ZERO)
        app_day: dict[tuple[str, str], Decimal] = defaultdict(lambda: _ZERO)
        for (cost_center, app_code, _product), cost in month.items():
            cc_month[cost_center] += cost
            app_month[(cost_center, app_code)] += cost
        for (cost_center, app_code, _product), cost in day_cost.items():
            cc_day[cost_center] += cost
            app_day[(cost_center, app_code)] += cost

        cost_centers: list[CostCenterCost] = []
        for cost_center in sorted(cc_month, key=lambda key: cc_month[key], reverse=True):
            app_codes: list[AppCodeCost] = []
            apps = sorted(
                (app for (cc, app) in app_month if cc == cost_center),
                key=lambda app: app_month[(cost_center, app)],
                reverse=True,
            )
            for app_code in apps:
                products = sorted(
                    (
                        product
                        for (cc, app, product) in month
                        if cc == cost_center and app == app_code
                    ),
                    key=lambda product: month[(cost_center, app_code, product)],
                    reverse=True,
                )
                app_total = app_month[(cost_center, app_code)]
                app_codes.append(
                    AppCodeCost(
                        app_code=app_code,
                        day=Money.of(app_day[(cost_center, app_code)]),
                        month=Money.of(app_total),
                        products=tuple(
                            ProductCost(
                                product_code=product,
                                product_name=product_display_name(product, names.get(product)),
                                product_category=product_category(product, names.get(product)),
                                day=Money.of(day_cost[(cost_center, app_code, product)]),
                                month=Money.of(month[(cost_center, app_code, product)]),
                                share=Share.of(month[(cost_center, app_code, product)], app_total),
                            )
                            for product in products
                        ),
                    )
                )
            union_products = [
                product
                for (cc, _app, product) in sorted(
                    month, key=lambda key: month[key], reverse=True
                )
                if cc == cost_center
            ]
            unique_products = list(dict.fromkeys(union_products))
            cost_centers.append(
                CostCenterCost(
                    cost_center=cost_center,
                    day=Money.of(cc_day[cost_center]),
                    month=Money.of(cc_month[cost_center]),
                    products=tuple(unique_products),
                    product_names=tuple(
                        product_display_name(product, names.get(product))
                        for product in unique_products
                    ),
                    product_categories=tuple(
                        product_category(product, names.get(product))
                        for product in unique_products
                    ),
                    app_codes=tuple(app_codes),
                )
            )

        total_month = sum(cc_month.values(), _ZERO)
        unallocated_items = tuple(
            UnallocatedCost(
                product_code=product_code,
                product_name=product_display_name(product_code, names.get(product_code)),
                product_category=product_category(product_code, names.get(product_code)),
                instance_id=instance_ref or None,
                day=Money.of(unalloc_day[(product_code, instance_ref)]),
                month=Money.of(cost_value),
                share=Share.of(cost_value, total_month),
            )
            for (product_code, instance_ref), cost_value in sorted(
                unalloc_month.items(),
                key=lambda pair: (-pair[1], pair[0][0], pair[0][1]),
            )
            # 零金额（含不足一分钱的极小金额）不进拆解表，避免治理列表被噪音淹没
            if quantize_cent(cost_value) != _ZERO
        )
        return CostCenterOverview(
            period=period,
            day=day,
            cost_center_key=cost_center_key,
            app_code_key=app_code_key,
            total_day=Money.of(sum(cc_day.values(), _ZERO)),
            total_month=Money.of(total_month),
            unallocated_day=Money.of(cc_day.get(UNALLOCATED, _ZERO)),
            unallocated_month=Money.of(cc_month.get(UNALLOCATED, _ZERO)),
            cost_centers=tuple(cost_centers),
            unallocated_items=unallocated_items,
        )
