"""标签治理与分账规则底层 SQL 仓储：成本中心、分账规则、执行结果与共享分摊。"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from finops.db.sqlite.models import (
    AllocationResultModel,
    AllocationRuleModel,
    CostCenterModel,
    SharedSplitModel,
)
from finops.domain.shared.money import Money, Share
from finops.domain.tagging.governance import (
    AllocationResultRow,
    AllocationRule,
    CostCenter,
    RuleConditions,
    SharedSplitItem,
    SharedSplitRecord,
)

# ---- 成本中心 ----


def list_cost_centers(session: Session) -> list[CostCenterModel]:
    stmt = select(CostCenterModel).order_by(CostCenterModel.level, CostCenterModel.id)
    return list(session.scalars(stmt).all())


def get_cost_center(session: Session, cost_center_id: str) -> CostCenterModel | None:
    return session.get(CostCenterModel, cost_center_id)


def save_cost_center(session: Session, center: CostCenter) -> CostCenterModel:
    now = datetime.now(UTC)
    row = session.get(CostCenterModel, center.id)
    if row is None:
        row = CostCenterModel(
            id=center.id,
            name=center.name,
            parent_id=center.parent_id,
            level=center.level,
            project=center.project,
            department=center.department,
            description=center.description,
            enabled=center.enabled,
            created_at=center.created_at or now,
            updated_at=now,
        )
        session.add(row)
        return row
    row.name = center.name
    row.parent_id = center.parent_id
    row.level = center.level
    row.project = center.project
    row.department = center.department
    row.description = center.description
    row.enabled = center.enabled
    row.updated_at = now
    return row


def delete_cost_center(session: Session, cost_center_id: str) -> bool:
    row = session.get(CostCenterModel, cost_center_id)
    if row is None:
        return False
    session.delete(row)
    return True


# ---- 分账规则 ----


def list_allocation_rules(
    session: Session, *, enabled_only: bool = False
) -> list[AllocationRuleModel]:
    stmt = select(AllocationRuleModel)
    if enabled_only:
        stmt = stmt.where(AllocationRuleModel.enabled.is_(True))
    return list(session.scalars(stmt.order_by(AllocationRuleModel.rule_id)).all())


def get_allocation_rule(session: Session, rule_id: str) -> AllocationRuleModel | None:
    return session.get(AllocationRuleModel, rule_id)


def save_allocation_rule(session: Session, rule: AllocationRule) -> AllocationRuleModel:
    now = datetime.now(UTC)
    row = session.get(AllocationRuleModel, rule.rule_id)
    conditions = rule.conditions.to_dict()
    if row is None:
        row = AllocationRuleModel(
            rule_id=rule.rule_id,
            name=rule.name,
            cost_center_id=rule.cost_center_id,
            allocation_type=rule.allocation_type,
            match_mode=rule.match_mode,
            conditions=conditions,
            priority=rule.priority,
            enabled=rule.enabled,
            created_at=rule.created_at or now,
            updated_at=now,
        )
        session.add(row)
        return row
    row.name = rule.name
    row.cost_center_id = rule.cost_center_id
    row.allocation_type = rule.allocation_type
    row.match_mode = rule.match_mode
    row.conditions = conditions
    row.priority = rule.priority
    row.enabled = rule.enabled
    row.updated_at = now
    return row


def delete_allocation_rule(session: Session, rule_id: str) -> bool:
    row = session.get(AllocationRuleModel, rule_id)
    if row is None:
        return False
    session.delete(row)
    return True


# ---- 分账执行结果 ----


def replace_allocation_results(
    session: Session, period: str, rows: Sequence[AllocationResultRow]
) -> None:
    session.execute(delete(AllocationResultModel).where(AllocationResultModel.period == period))
    now = datetime.now(UTC)
    for item in rows:
        session.add(
            AllocationResultModel(
                period=item.period,
                dimension=item.dimension,
                dimension_key=item.key,
                label=item.label,
                cost=item.cost.amount,
                cost_center_id=item.cost_center_id,
                rule_id=item.rule_id,
                allocation_type=item.allocation_type,
                matched=item.matched,
                computed_at=item.computed_at or now,
            )
        )


def list_allocation_results(
    session: Session, period: str, dimension: str | None = None
) -> list[AllocationResultModel]:
    stmt = select(AllocationResultModel).where(AllocationResultModel.period == period)
    if dimension:
        stmt = stmt.where(AllocationResultModel.dimension == dimension)
    return list(
        session.scalars(
            stmt.order_by(AllocationResultModel.dimension, AllocationResultModel.cost.desc())
        ).all()
    )


# ---- 共享分摊记录 ----


def save_shared_split(session: Session, record: SharedSplitRecord) -> SharedSplitModel:
    now = datetime.now(UTC)
    split_id = record.split_id or ""
    row = session.get(SharedSplitModel, split_id) if split_id else None
    ratios = {key: str(value) for key, value in record.ratios}
    items: list[dict[str, Any]] = [
        {
            "cost_center_id": item.cost_center_id,
            "name": item.name,
            "cost": item.cost.render(),
            "share": item.share.render(),
            "ratio": str(item.ratio_pct),
            "usage": None if item.usage is None else str(item.usage),
        }
        for item in record.items
    ]
    if row is None:
        row = SharedSplitModel(
            split_id=record.split_id or split_id,
            period=record.period,
            resource_id=record.resource_id,
            product_code=record.product_code,
            cost=record.cost.amount,
            method=record.method,
            ratios=ratios,
            items=items,
            created_at=record.created_at or now,
        )
        session.add(row)
        return row
    row.period = record.period
    row.resource_id = record.resource_id
    row.product_code = record.product_code
    row.cost = record.cost.amount
    row.method = record.method
    row.ratios = ratios
    row.items = items
    return row


def get_shared_split(session: Session, split_id: str) -> SharedSplitModel | None:
    return session.get(SharedSplitModel, split_id)


# ---- ORM → 领域对象映射 ----


def to_cost_center(row: CostCenterModel) -> CostCenter:
    return CostCenter(
        id=row.id,
        name=row.name,
        parent_id=row.parent_id,
        level=row.level,
        project=row.project or "",
        department=row.department or "",
        description=row.description or "",
        enabled=bool(row.enabled),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def to_allocation_rule(row: AllocationRuleModel) -> AllocationRule:
    try:
        conditions = RuleConditions.parse(row.conditions or {})
    except Exception:  # noqa: BLE001 - 历史脏数据降级为空条件（validate 会拒绝）
        conditions = RuleConditions()
    return AllocationRule(
        rule_id=row.rule_id,
        name=row.name,
        cost_center_id=row.cost_center_id,
        allocation_type=row.allocation_type,
        match_mode=row.match_mode,
        conditions=conditions,
        priority=row.priority,
        enabled=bool(row.enabled),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def to_allocation_result(row: AllocationResultModel) -> AllocationResultRow:
    return AllocationResultRow(
        period=row.period,
        dimension=row.dimension,
        key=row.dimension_key,
        label=row.label or "",
        cost=Money.of(row.cost),
        cost_center_id=row.cost_center_id,
        rule_id=row.rule_id,
        allocation_type=row.allocation_type,
        matched=bool(row.matched),
        computed_at=row.computed_at,
    )


def to_shared_split(row: SharedSplitModel) -> SharedSplitRecord:
    total = Money.of(row.cost)
    ratios = tuple((key, Decimal(str(value))) for key, value in (row.ratios or {}).items())
    items: list[SharedSplitItem] = []
    for entry in row.items or []:
        item_cost = Money.of(entry.get("cost"))
        usage_raw = entry.get("usage")
        items.append(
            SharedSplitItem(
                cost_center_id=str(entry.get("cost_center_id") or ""),
                name=str(entry.get("name") or ""),
                cost=item_cost,
                share=Share.of(item_cost.amount, total.amount),
                ratio_pct=Decimal(str(entry.get("ratio") or "0")),
                usage=None if usage_raw is None else Decimal(str(usage_raw)),
            )
        )
    return SharedSplitRecord(
        period=row.period,
        resource_id=row.resource_id,
        product_code=row.product_code,
        cost=total,
        method=row.method,
        ratios=ratios,
        items=tuple(items),
        split_id=row.split_id,
        created_at=row.created_at,
    )
