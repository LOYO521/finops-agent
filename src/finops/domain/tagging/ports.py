"""标签分账端口：分账结果持久化（由基础设施实现）。"""

from __future__ import annotations

from typing import Protocol

from finops.domain.tagging.model import Allocation


class TagAllocationRepositoryPort(Protocol):
    """分账结果仓储端口：按 (账期, 标签键) 覆盖写入。"""

    def replace(self, allocation: Allocation) -> None: ...
