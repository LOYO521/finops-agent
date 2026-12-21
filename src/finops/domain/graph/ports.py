"""知识图谱端口：只定义 Protocol，不依赖任何框架。"""

from __future__ import annotations

from typing import Any, Protocol


class GraphUnavailable(Exception):
    """图谱基础设施不可用（端口实现抛出，应用层翻译为 503）。"""


class GraphPort(Protocol):
    """图谱查询端口。"""

    def resource_tags(self, resource_id: str) -> list[dict[str, Any]]: ...

    def cost_center_allocation(self, period: str | None = None) -> list[dict[str, Any]]: ...

    def resource_chain(self, resource_id: str) -> list[dict[str, Any]]: ...

    def untagged_resources(self, limit: int = 10) -> dict[str, Any]: ...

    def resources_by_tag(self, key: str, value: str, limit: int = 10) -> list[dict[str, Any]]: ...

    def health(self) -> dict[str, Any]: ...
