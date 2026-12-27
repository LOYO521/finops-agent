"""分析上下文端口：优化规则来源与优化任务仓储（由基础设施实现）。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Protocol

from finops.domain.analysis.model import OptimizationTaskRecord


class OptimizationRulesProviderPort(Protocol):
    """优化规则来源端口（YAML/远端配置），返回 optimization_rules 原始映射列表。"""

    def load(self) -> Sequence[Mapping[str, Any]]: ...


class OptimizationTaskRepositoryPort(Protocol):
    """优化任务仓储端口（实现方：infrastructure/persistence/sqlite）。"""

    def get(self, task_id: str) -> OptimizationTaskRecord | None: ...

    def find_by_key(
        self, rule_code: str, resource_id: str
    ) -> OptimizationTaskRecord | None: ...

    def list_tasks(
        self,
        *,
        status: str | None = None,
        owner: str | None = None,
        rule_code: str | None = None,
        period: str | None = None,
        limit: int = 100,
    ) -> tuple[Sequence[OptimizationTaskRecord], int]:
        """按筛选条件返回 (当前页任务, 总数)，按更新时间倒序。"""
        ...

    def save(self, task: OptimizationTaskRecord) -> OptimizationTaskRecord:
        """按 task_id 幂等写入/更新任务，返回落库后的任务。"""
        ...
