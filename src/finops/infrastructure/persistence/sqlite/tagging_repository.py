"""SQLite 标签治理仓储适配器：成本中心 / 分账规则 / 执行结果 / 共享分摊端口实现。"""

from __future__ import annotations

from collections.abc import Sequence

from finops.db.sqlite.repositories import tagging_repo
from finops.domain.tagging.governance import (
    AllocationResultRow,
    AllocationRule,
    CostCenter,
    SharedSplitRecord,
)
from finops.domain.tagging.ports import (
    AllocationResultRepositoryPort,
    AllocationRuleRepositoryPort,
    CostCenterRepositoryPort,
    SharedSplitRepositoryPort,
)
from finops.infrastructure.persistence.sqlite.scope import session_scope


class SqliteCostCenterRepository(CostCenterRepositoryPort):
    """成本中心树仓储。"""

    def list_all(self) -> Sequence[CostCenter]:
        with session_scope() as session:
            rows = tagging_repo.list_cost_centers(session)
            return [tagging_repo.to_cost_center(row) for row in rows]

    def get(self, cost_center_id: str) -> CostCenter | None:
        with session_scope() as session:
            row = tagging_repo.get_cost_center(session, cost_center_id)
            return None if row is None else tagging_repo.to_cost_center(row)

    def save(self, cost_center: CostCenter) -> CostCenter:
        with session_scope() as session:
            try:
                row = tagging_repo.save_cost_center(session, cost_center)
                session.commit()
                session.refresh(row)
                return tagging_repo.to_cost_center(row)
            except Exception:
                session.rollback()
                raise

    def delete(self, cost_center_id: str) -> bool:
        with session_scope() as session:
            try:
                deleted = tagging_repo.delete_cost_center(session, cost_center_id)
                session.commit()
                return deleted
            except Exception:
                session.rollback()
                raise


class SqliteAllocationRuleRepository(AllocationRuleRepositoryPort):
    """分账规则仓储。"""

    def list_rules(self, *, enabled_only: bool = False) -> Sequence[AllocationRule]:
        with session_scope() as session:
            rows = tagging_repo.list_allocation_rules(session, enabled_only=enabled_only)
            return [tagging_repo.to_allocation_rule(row) for row in rows]

    def get(self, rule_id: str) -> AllocationRule | None:
        with session_scope() as session:
            row = tagging_repo.get_allocation_rule(session, rule_id)
            return None if row is None else tagging_repo.to_allocation_rule(row)

    def save(self, rule: AllocationRule) -> AllocationRule:
        with session_scope() as session:
            try:
                row = tagging_repo.save_allocation_rule(session, rule)
                session.commit()
                session.refresh(row)
                return tagging_repo.to_allocation_rule(row)
            except Exception:
                session.rollback()
                raise

    def delete(self, rule_id: str) -> bool:
        with session_scope() as session:
            try:
                deleted = tagging_repo.delete_allocation_rule(session, rule_id)
                session.commit()
                return deleted
            except Exception:
                session.rollback()
                raise


class SqliteAllocationResultRepository(AllocationResultRepositoryPort):
    """分账执行结果仓储（按账期覆盖写入）。"""

    def replace_period(self, period: str, rows: Sequence[AllocationResultRow]) -> None:
        with session_scope() as session:
            try:
                tagging_repo.replace_allocation_results(session, period, rows)
                session.commit()
            except Exception:
                session.rollback()
                raise

    def list_period(
        self, period: str, dimension: str | None = None
    ) -> Sequence[AllocationResultRow]:
        with session_scope() as session:
            rows = tagging_repo.list_allocation_results(session, period, dimension)
            return [tagging_repo.to_allocation_result(row) for row in rows]


class SqliteSharedSplitRepository(SharedSplitRepositoryPort):
    """共享资源分摊记录仓储（ratios 存 JSON）。"""

    def save(self, record: SharedSplitRecord) -> SharedSplitRecord:
        with session_scope() as session:
            try:
                row = tagging_repo.save_shared_split(session, record)
                session.commit()
                session.refresh(row)
                return tagging_repo.to_shared_split(row)
            except Exception:
                session.rollback()
                raise

    def get(self, split_id: str) -> SharedSplitRecord | None:
        with session_scope() as session:
            row = tagging_repo.get_shared_split(session, split_id)
            return None if row is None else tagging_repo.to_shared_split(row)


__all__ = [
    "SqliteAllocationResultRepository",
    "SqliteAllocationRuleRepository",
    "SqliteCostCenterRepository",
    "SqliteSharedSplitRepository",
]
