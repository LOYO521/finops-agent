"""资源上下文端口：仓储、规则来源与云侧标签写入（由基础设施实现）。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any, Protocol

from finops.domain.resource.model import ResourceRecord


class ResourceRepositoryPort(Protocol):
    """资源快照读写端口。"""

    def list_page(
        self,
        resource_type: str | None = None,
        region_id: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> tuple[Sequence[ResourceRecord], int]:
        """返回 (当前页资源, 总数)。"""
        ...

    def iter_all(self, resource_type: str | None = None) -> Sequence[ResourceRecord]:
        """返回全量资源快照（按 resource_id 排序）。"""
        ...

    def get(self, resource_id: str) -> ResourceRecord | None:
        """按资源 ID 取快照；不存在返回 None。"""
        ...

    def list_created_between(
        self,
        start: datetime,
        end: datetime,
        resource_type: str | None = None,
    ) -> Sequence[ResourceRecord]:
        """返回创建时间落在 [start, end) 的资源（缺创建时间时回退首次入库时间）。"""
        ...

    def update_tags(
        self,
        resource_id: str,
        set_tags: Mapping[str, str],
        remove_keys: Sequence[str],
    ) -> ResourceRecord | None:
        """合并/移除资源标签并持久化，返回更新后快照；资源不存在返回 None。"""
        ...

    def upsert_many(self, records: Sequence[ResourceRecord]) -> int:
        """批量写入/更新资源快照（按 resource_id 覆盖云端标签），返回写入数量。"""
        ...


class ResourceInventoryPort(Protocol):
    """云上资源清单来源端口（返回含云上实际标签的资源快照）。"""

    def list_ecs_instances(self, region_id: str | None = None) -> Sequence[ResourceRecord]: ...


class IdleRulesProviderPort(Protocol):
    """闲置规则来源端口（YAML/远端配置等）。"""

    def load(self) -> Sequence[Mapping[str, Any]]: ...


class TagPolicyProviderPort(Protocol):
    """标签合规策略来源端口，返回策略原始映射（由 TagPolicy.parse 解析）。"""

    def load(self) -> Mapping[str, Any]: ...


class ResourceTagWriterPort(Protocol):
    """云侧标签写入端口（修复 apply_cloud=true 时使用）。"""

    def tag_resources(
        self,
        region_id: str,
        resource_type: str,
        resource_ids: Sequence[str],
        tags: Mapping[str, str],
    ) -> None: ...

    def untag_resources(
        self,
        region_id: str,
        resource_type: str,
        resource_ids: Sequence[str],
        tag_keys: Sequence[str],
    ) -> None: ...
