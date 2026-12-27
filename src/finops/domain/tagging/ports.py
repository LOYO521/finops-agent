"""标签分账与治理端口：分账结果、成本中心树、分账规则、执行结果与共享分摊持久化（由基础设施实现）。"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from finops.domain.tagging.governance import (
    AllocationResultRow,
    AllocationRule,
    CostCenter,
    SharedSplitRecord,
)
from finops.domain.tagging.model import Allocation


class TagAllocationRepositoryPort(Protocol):
    """分账结果仓储端口：按 (账期, 标签键) 覆盖写入。"""

    def replace(self, allocation: Allocation) -> None: ...


class CostCenterRepositoryPort(Protocol):
    """成本中心树仓储端口。"""

    def list_all(self) -> Sequence[CostCenter]: ...

    def get(self, cost_center_id: str) -> CostCenter | None: ...

    def save(self, cost_center: CostCenter) -> CostCenter: ...

    def delete(self, cost_center_id: str) -> bool: ...


class AllocationRuleRepositoryPort(Protocol):
    """分账规则仓储端口。"""

    def list_rules(self, *, enabled_only: bool = False) -> Sequence[AllocationRule]: ...

    def get(self, rule_id: str) -> AllocationRule | None: ...

    def save(self, rule: AllocationRule) -> AllocationRule: ...

    def delete(self, rule_id: str) -> bool: ...


class AllocationResultRepositoryPort(Protocol):
    """分账执行结果仓储端口：按账期覆盖写入，可按维度读取。"""

    def replace_period(self, period: str, rows: Sequence[AllocationResultRow]) -> None: ...

    def list_period(
        self, period: str, dimension: str | None = None
    ) -> Sequence[AllocationResultRow]: ...


class SharedSplitRepositoryPort(Protocol):
    """共享资源分摊记录仓储端口（ratios 存 JSON）。"""

    def save(self, record: SharedSplitRecord) -> SharedSplitRecord: ...

    def get(self, split_id: str) -> SharedSplitRecord | None: ...


__all__ = [
    "AllocationResultRepositoryPort",
    "AllocationRuleRepositoryPort",
    "CostCenterRepositoryPort",
    "SharedSplitRepositoryPort",
    "TagAllocationRepositoryPort",
]
