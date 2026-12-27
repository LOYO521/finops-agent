"""资源、闲置识别与标签健康响应模型（契约见 specs/003-api-contract.md §3）。"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field, model_validator


class ResourceOut(BaseModel):
    resource_id: str
    resource_type: str
    region_id: str
    status: str
    tags: dict[str, str]
    account_id: str | None = None
    resource_group_id: str | None = None



class ResourcePageOut(BaseModel):
    items: list[ResourceOut]
    total: int
    page: int
    page_size: int


class IdleItemOut(BaseModel):
    resource_id: str
    resource_type: str
    reason: str
    evidence: dict[str, Any]


class IdleListOut(BaseModel):
    items: list[IdleItemOut]
    rules_applied: int


class TagHealthOut(BaseModel):
    """单资源标签健康状况：ok / missing / invalid，附缺失键与非法值明细。"""

    status: str
    missing: list[str]
    invalid: dict[str, str]


class TagPolicyRuleOut(BaseModel):
    key: str
    allowed_values: list[str]
    description: str = ""


class TagCoverageKeyOut(BaseModel):
    """单个必打标签键覆盖率（已打标资源数 / 总资源数，<阈值标红）。"""

    key: str
    tagged: int
    valid: int
    invalid: int
    missing: int
    total: int
    coverage: str
    threshold: int
    below_threshold: bool
    status: str


class NewResourceItemOut(BaseModel):
    """新增资源条目：快照 + 创建/首见时间 + 标签健康 + 兜底来源。"""

    resource_id: str
    resource_type: str
    region_id: str
    status: str
    tags: dict[str, str]
    created_at: datetime | None
    first_seen_at: datetime | None
    tag_health: TagHealthOut
    source: str = "tag"
    fallback_value: str | None = None


class NewResourcesOut(BaseModel):
    """命名窗口内的新增资源与标签合规/覆盖率汇总。"""

    window: str
    start: date
    end: date
    total: int
    compliant: int
    missing: int
    invalid: int
    policy: list[TagPolicyRuleOut]
    coverage: list[TagCoverageKeyOut] = Field(default_factory=list)
    coverage_threshold: int = 90
    below_threshold_keys: list[str] = Field(default_factory=list)
    alert: bool = False
    untagged_ids: list[str] = Field(default_factory=list)
    items: list[NewResourceItemOut]


class TagRepairIn(BaseModel):
    """批量标签修复：对 resource_ids 合并 set 并移除 remove 中的键。"""

    resource_ids: list[str] = Field(min_length=1, max_length=100)
    set: dict[str, str] = Field(default_factory=dict)
    remove: list[str] = Field(default_factory=list)
    apply_cloud: bool = False

    @model_validator(mode="after")
    def _require_operation(self) -> TagRepairIn:
        if not self.set and not self.remove:
            raise ValueError("至少提供一个 set 或 remove 操作")
        empty_key = [key for key in self.set if not key.strip()]
        if empty_key:
            raise ValueError("set 中的标签键不能为空")
        return self


class TagRepairItemOut(BaseModel):
    resource_id: str
    status: str
    tags: dict[str, str]
    tag_health: TagHealthOut | None = None


class TagRepairOut(BaseModel):
    updated: int
    failed: int
    results: list[TagRepairItemOut]


class ResourceSyncItemOut(BaseModel):
    """云上同步到的单条资源及其标签健康（与标签标准比对结果）。"""

    resource_id: str
    resource_type: str
    region_id: str
    status: str
    tags: dict[str, str]
    tag_health: TagHealthOut


class ResourceSyncOut(BaseModel):
    """云上 ECS 资源同步结果：落库数量 + 标签标准比对汇总。"""

    job_id: str
    total: int
    compliant: int
    missing: int
    invalid: int
    policy: list[TagPolicyRuleOut]
    items: list[ResourceSyncItemOut]
