"""成本中心领域服务：由账单标签构建两级归集树，纯计算、零 IO。"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from datetime import date
from decimal import Decimal, InvalidOperation

from finops.domain.billing.model import BillRecord
from finops.domain.billing.product_categories import product_category
from finops.domain.billing.product_names import product_display_name
from finops.domain.budget.model import BudgetRecord
from finops.domain.costcenter.model import (
    AppCodeCost,
    CostCenterCost,
    CostCenterNode,
    CostCenterOverview,
    ProductCost,
    UnallocatedCost,
)
from finops.domain.enums import UNALLOCATED
from finops.domain.resource.model import ResourceRecord
from finops.domain.shared.errors import DomainError
from finops.domain.shared.money import Money, Share, as_decimal, percent, quantize_cent
from finops.domain.shared.period import Period
from finops.domain.shared.tags import lookup_tag

_ZERO = Decimal("0")
TREE_LEVELS = ("cost_center", "project", "app", "env", "instance")
_ACCOUNT_INSTANCE = "(account)"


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


def _pct_change(current: Decimal, base: Decimal) -> Decimal | None:
    if base <= _ZERO:
        return None
    return as_decimal(percent((current - base) / base * Decimal("100")))


def _numeric(value: object) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


class CostCenterTreeBuilder:
    """构建五级下钻树：成本中心 → 项目 → 应用 → 环境 → 实例。

    每个节点输出本月/当日/上月/去年同月成本、环比同比、预算达成率、子树资源数
    与平均 CPU 利用率；旧两级 CostCenterBuilder 保持原口径不变。
    """

    @staticmethod
    def build(
        period: Period,
        day: date,
        records: Sequence[BillRecord],
        *,
        prev_records: Sequence[BillRecord] = (),
        last_year_records: Sequence[BillRecord] = (),
        resources: Mapping[str, ResourceRecord] | None = None,
        budgets: Sequence[BudgetRecord] = (),
        cost_center_key: str = "cost_center",
        project_key: str = "project",
        app_code_key: str = "app_code",
        env_key: str = "env",
    ) -> tuple[CostCenterNode, ...]:
        if not records:
            raise DomainError("BILL_NOT_SYNCED", "该账期尚未同步账单，请先执行 make sync")
        resource_map = resources or {}

        def path_of(record: BillRecord) -> tuple[str, str, str, str, str]:
            tags = record.tags or {}
            cost_center = lookup_tag(tags, cost_center_key) or UNALLOCATED
            project = lookup_tag(tags, project_key) or UNALLOCATED
            app_code = lookup_tag(tags, app_code_key) or UNALLOCATED
            env = lookup_tag(tags, env_key) or UNALLOCATED
            instance = record.instance_id or _ACCOUNT_INSTANCE
            return (cost_center, project, app_code, env, instance)

        cur_month: dict[tuple[str, ...], Decimal] = defaultdict(lambda: _ZERO)
        cur_day: dict[tuple[str, ...], Decimal] = defaultdict(lambda: _ZERO)
        meta: dict[tuple[str, ...], dict[tuple[str, str, str], Decimal]] = defaultdict(
            lambda: defaultdict(lambda: _ZERO)
        )
        names: dict[str, str] = {}
        for record in records:
            path = path_of(record)
            if record.product_name and record.product_code not in names:
                names[record.product_code] = record.product_name
            for size in range(1, 6):
                prefix = path[:size]
                cur_month[prefix] += record.cost
                if record.bill_date == day:
                    cur_day[prefix] += record.cost
            meta_key = (
                record.product_code,
                record.product_name or "",
                record.charge_type or "postpaid",
            )
            meta[path][meta_key] += record.cost

        def prefix_totals(rows: Sequence[BillRecord]) -> dict[tuple[str, ...], Decimal]:
            totals: dict[tuple[str, ...], Decimal] = defaultdict(lambda: _ZERO)
            for row in rows:
                path = path_of(row)
                for size in range(1, 6):
                    totals[path[:size]] += row.cost
            return totals

        prev_totals = prefix_totals(prev_records)
        last_year_totals = prefix_totals(last_year_records)

        children_paths: dict[tuple[str, ...], set[tuple[str, ...]]] = defaultdict(set)
        for meta_path in meta:
            for size in range(1, 6):
                children_paths[meta_path[: size - 1]].add(meta_path[:size])

        budget_map: dict[tuple[str, str], BudgetRecord] = {
            (budget.scope_type, budget.scope_value): budget
            for budget in budgets
            if budget.period == period.label
        }

        def dominant_product(path: tuple[str, ...]) -> tuple[str, str, str]:
            options = meta.get(path) or {}
            if not options:
                return ("", "", "postpaid")
            (product_code, raw_name, charge_type), _ = sorted(
                options.items(), key=lambda pair: (-pair[1], pair[0])
            )[0]
            return (
                product_code,
                product_display_name(product_code, raw_name or None),
                charge_type or "postpaid",
            )

        def build_node(
            prefix: tuple[str, ...], level_index: int
        ) -> tuple[CostCenterNode, set[str]]:
            month = cur_month.get(prefix, _ZERO)
            day_cost = cur_day.get(prefix, _ZERO)
            prev = prev_totals.get(prefix, _ZERO)
            last = last_year_totals.get(prefix, _ZERO)
            key = prefix[-1]
            child_nodes: list[CostCenterNode] = []
            resource_ids: set[str] = set()
            instance_id: str | None = None
            product_code: str | None = None
            product_name: str | None = None
            charge_type: str | None = None

            if level_index < 4:
                child_prefixes = sorted(
                    children_paths.get(prefix, set()),
                    key=lambda child: (-cur_month.get(child, _ZERO), child[-1]),
                )
                for child_prefix in child_prefixes:
                    child_node, child_resources = build_node(
                        child_prefix, level_index + 1
                    )
                    child_nodes.append(child_node)
                    resource_ids |= child_resources
                child_nodes.sort(key=lambda node: (-node.month_cost.amount, node.key))
            else:
                instance_id = None if key == _ACCOUNT_INSTANCE else key
                product_code, product_name, charge_type = dominant_product(prefix)
                if instance_id is not None and instance_id in resource_map:
                    resource_ids.add(instance_id)

            util_values = [
                _numeric((resource_map[rid].metrics or {}).get("cpu_avg_pct"))
                for rid in resource_ids
            ]
            present = [value for value in util_values if value is not None]
            utilization_pct = (
                as_decimal(percent(sum(present, _ZERO) / Decimal(len(present))))
                if present
                else None
            )

            budget_amount: Money | None = None
            budget_usage_pct: Decimal | None = None
            if level_index in (0, 1):
                scope_type = "cost_center" if level_index == 0 else "project"
                budget = budget_map.get((scope_type, key))
                if budget is not None:
                    budget_amount = budget.amount
                    if budget.amount.amount > _ZERO:
                        budget_usage_pct = as_decimal(
                            percent(month / budget.amount.amount * Decimal("100"))
                        )

            node = CostCenterNode(
                level=TREE_LEVELS[level_index],
                key=key,
                name=key,
                month_cost=Money.of(month),
                day_cost=Money.of(day_cost),
                prev_month_cost=Money.of(prev),
                last_year_cost=Money.of(last),
                mom_pct=_pct_change(month, prev),
                yoy_pct=_pct_change(month, last),
                budget_amount=budget_amount,
                budget_usage_pct=budget_usage_pct,
                resource_count=len(resource_ids),
                utilization_pct=utilization_pct,
                instance_id=instance_id,
                product_code=product_code,
                product_name=product_name,
                charge_type=charge_type,
                children=tuple(child_nodes),
            )
            return node, resource_ids

        roots: list[CostCenterNode] = []
        root_prefixes = sorted(
            children_paths.get((), set()),
            key=lambda child: (-cur_month.get(child, _ZERO), child[-1]),
        )
        for root_prefix in root_prefixes:
            node, _ = build_node(root_prefix, 0)
            roots.append(node)
        roots.sort(key=lambda node: (-node.month_cost.amount, node.key))
        return tuple(roots)


__all__ = ["TREE_LEVELS", "CostCenterBuilder", "CostCenterTreeBuilder"]
