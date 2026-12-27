"""成本中心用例：构建两级归集视图与五级下钻树。"""

from __future__ import annotations

from datetime import date, timedelta

from finops.application.common import not_synced_409, parse_period_or_422
from finops.core.errors import AppError
from finops.domain.billing.model import BillRecord
from finops.domain.billing.ports import BillingRepositoryPort
from finops.domain.billing.tags import apply_resource_tags
from finops.domain.budget.ports import BudgetRepositoryPort
from finops.domain.costcenter.model import CostCenterNode
from finops.domain.costcenter.services import CostCenterBuilder, CostCenterTreeBuilder
from finops.domain.resource.model import ResourceRecord
from finops.domain.resource.ports import ResourceRepositoryPort
from finops.domain.shared.errors import DomainError
from finops.domain.shared.period import Period
from finops.schemas.costcenter import (
    AppCodeCostOut,
    CostCenterCostOut,
    CostCenterNodeOut,
    CostCenterOverviewOut,
    ProductCostOut,
    UnallocatedCostOut,
)


def _node_out(node: CostCenterNode) -> CostCenterNodeOut:
    return CostCenterNodeOut(
        level=node.level,
        key=node.key,
        name=node.name,
        instance_id=node.instance_id,
        product_code=node.product_code or None,
        product_name=node.product_name or None,
        charge_type=node.charge_type or None,
        month_cost=node.month_cost.render(),
        day_cost=node.day_cost.render(),
        prev_month_cost=node.prev_month_cost.render(),
        last_year_cost=node.last_year_cost.render(),
        mom_pct=None if node.mom_pct is None else str(node.mom_pct),
        yoy_pct=None if node.yoy_pct is None else str(node.yoy_pct),
        budget_amount=(
            None if node.budget_amount is None else node.budget_amount.render()
        ),
        budget_usage_pct=(
            None if node.budget_usage_pct is None else str(node.budget_usage_pct)
        ),
        resource_count=node.resource_count,
        utilization_pct=(
            None if node.utilization_pct is None else str(node.utilization_pct)
        ),
        children=[_node_out(child) for child in node.children],
    )


class CostCenterService:
    """成本中心归集应用服务。"""

    def __init__(
        self,
        billing_repository: BillingRepositoryPort,
        resource_repository: ResourceRepositoryPort | None = None,
        budget_repository: BudgetRepositoryPort | None = None,
    ) -> None:
        self._billing = billing_repository
        self._resources = resource_repository
        self._budgets = budget_repository

    def _resource_map(self) -> dict[str, ResourceRecord]:
        if self._resources is None:
            return {}
        return {row.resource_id: row for row in self._resources.iter_all()}

    def _safe_records(
        self, period: Period, resource_tags: dict[str, dict[str, str]]
    ) -> list[BillRecord]:
        """查询上月/去年同月账单；查询失败或缺失时降级为空序列。"""
        try:
            rows = self._billing.fetch_range(period.bounds())
        except Exception:
            return []
        return apply_resource_tags(rows, resource_tags)

    def overview(
        self,
        period: str,
        day: date | None = None,
        cost_center_key: str = "cost_center",
        app_code_key: str = "app_code",
        project_key: str = "project",
        env_key: str = "env",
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
        resources = self._resource_map()
        resource_tags = {
            resource_id: dict(row.tags or {}) for resource_id, row in resources.items()
        }
        enriched = apply_resource_tags(records, resource_tags)
        try:
            overview = CostCenterBuilder.build(
                month, day, enriched, cost_center_key, app_code_key
            )
        except DomainError as exc:
            raise not_synced_409(period) from exc
        prev_records = self._safe_records(month.previous(), resource_tags)
        last_year_records = self._safe_records(
            Period(month.year - 1, month.month), resource_tags
        )
        budgets = (
            list(self._budgets.list_budgets(month)) if self._budgets is not None else []
        )
        tree = CostCenterTreeBuilder.build(
            month,
            day,
            enriched,
            prev_records=prev_records,
            last_year_records=last_year_records,
            resources=resources,
            budgets=budgets,
            cost_center_key=cost_center_key,
            project_key=project_key,
            app_code_key=app_code_key,
            env_key=env_key,
        )
        return CostCenterOverviewOut(
            period=period,
            date=overview.day,
            cost_center_key=overview.cost_center_key,
            project_key=project_key,
            app_code_key=overview.app_code_key,
            env_key=env_key,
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
            tree=[_node_out(node) for node in tree],
        )
