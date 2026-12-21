"""成本中心用例：构建 CostCenter → AppCode → Product 两级归集视图。"""

from __future__ import annotations

from datetime import date, timedelta

from finops.application.common import not_synced_409, parse_period_or_422
from finops.core.errors import AppError
from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.billing.tags import apply_resource_tags
from finops.domain.costcenter.services import CostCenterBuilder
from finops.domain.resource.ports import ResourceRepositoryPort
from finops.domain.shared.errors import DomainError
from finops.schemas.costcenter import (
    AppCodeCostOut,
    CostCenterCostOut,
    CostCenterOverviewOut,
    ProductCostOut,
    UnallocatedCostOut,
)


class CostCenterService:
    """成本中心归集应用服务。"""

    def __init__(
        self,
        billing_repository: BillingRepositoryPort,
        resource_repository: ResourceRepositoryPort | None = None,
    ) -> None:
        self._billing = billing_repository
        self._resources = resource_repository

    def _resource_tags(self) -> dict[str, dict[str, str]]:
        if self._resources is None:
            return {}
        return {row.resource_id: dict(row.tags or {}) for row in self._resources.iter_all()}

    def overview(
        self,
        period: str,
        day: date | None = None,
        cost_center_key: str = "cost_center",
        app_code_key: str = "app_code",
    ) -> CostCenterOverviewOut:
        month = parse_period_or_422(period)
        window = month.bounds()
        if day is None:
            # 今天在账期内则统计今天，否则退到账期最后一天（便于回溯历史账期）。
            today = date.today()
            day = today if window.contains(today) else window.end - timedelta(days=1)
        if not window.contains(day):
            raise AppError("INVALID_DATE", f"日期 {day} 不在账期 {period} 内", 422)

        records = self._billing.fetch_range(window)
        resource_tags = self._resource_tags()
        enriched = apply_resource_tags(records, resource_tags)
        try:
            overview = CostCenterBuilder.build(
                month, day, enriched, cost_center_key, app_code_key
            )
        except DomainError as exc:
            raise not_synced_409(period) from exc
        return CostCenterOverviewOut(
            period=period,
            date=overview.day,
            cost_center_key=overview.cost_center_key,
            app_code_key=overview.app_code_key,
            total_day=overview.total_day.render(),
            total_month=overview.total_month.render(),
            unallocated_day=overview.unallocated_day.render(),
            unallocated_month=overview.unallocated_month.render(),
            unallocated_items=[
                UnallocatedCostOut(
                    product_code=item.product_code,
                    product_name=item.product_name,
                    product_category=item.product_category,
                    instance_id=item.instance_id,
                    day_cost=item.day.render(),
                    month_cost=item.month.render(),
                    share=item.share.render(),
                    in_snapshot=bool(
                        item.instance_id and item.instance_id in resource_tags
                    ),
                )
                for item in overview.unallocated_items
            ],
            cost_centers=[
                CostCenterCostOut(
                    cost_center=center.cost_center,
                    app_code_count=center.app_code_count,
                    day_cost=center.day.render(),
                    month_cost=center.month.render(),
                    products=list(center.products),
                    product_names=list(center.product_names),
                    product_categories=list(center.product_categories),
                    app_codes=[
                        AppCodeCostOut(
                            app_code=app.app_code,
                            day_cost=app.day.render(),
                            month_cost=app.month.render(),
                            products=[
                                ProductCostOut(
                                    product_code=product.product_code,
                                    product_name=product.product_name,
                                    product_category=product.product_category,
                                    day_cost=product.day.render(),
                                    month_cost=product.month.render(),
                                    share=product.share.render(),
                                )
                                for product in app.products
                            ],
                        )
                        for app in center.app_codes
                    ],
                )
                for center in overview.cost_centers
            ],
        )
