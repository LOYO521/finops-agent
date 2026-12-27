"""标签治理、成本中心树、分账规则与共享分摊请求/响应模型。

契约见 specs/003-api-contract.md §4 与 specs/009-tag-governance.md。
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from finops.schemas.resources import TagCoverageKeyOut, TagRepairItemOut
from finops.schemas.tags import PERIOD_PATTERN

# ---- 标签策略 / 覆盖率 / 待补标 ----


class TagKeySpecOut(BaseModel):
    key: str
    description: str = ""
    allowed_values: list[str] = Field(default_factory=list)


class TagKeysOut(BaseModel):
    required_keys: list[str]
    keys: list[TagKeySpecOut]
    coverage_threshold: int
    resource_group_fallback_products: list[str]


class TagCoverageOut(BaseModel):
    total: int
    compliant: int
    missing: int
    invalid: int
    threshold: int
    total_resources: int
    keys: list[TagCoverageKeyOut]
    below_threshold_keys: list[str]
    alert: bool


class UntaggedItemOut(BaseModel):
    resource_id: str
    resource_type: str
    region_id: str
    status: str
    account_id: str | None = None
    resource_group_id: str | None = None
    tags: dict[str, str] = Field(default_factory=dict)
    missing: list[str] = Field(default_factory=list)
    invalid: dict[str, str] = Field(default_factory=dict)
    source: str = "tag"
    fallback_value: str | None = None


class UntaggedOut(BaseModel):
    items: list[UntaggedItemOut]
    total: int
    page: int
    page_size: int
    threshold: int


class TagBindOut(BaseModel):
    updated: int
    failed: int
    apply_cloud: bool = False
    job_id: str | None = None
    results: list[TagRepairItemOut] = Field(default_factory=list)


class TagSyncIn(BaseModel):
    region_id: str | None = Field(default=None, max_length=64)


# ---- 成本中心树 ----


class CostCenterCreateIn(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    name: str = Field(min_length=1, max_length=200)
    parent_id: str | None = Field(default=None, max_length=128)
    project: str = Field(default="", max_length=128)
    department: str = Field(default="", max_length=128)
    description: str = Field(default="", max_length=500)
    enabled: bool = True


class CostCenterUpdateIn(BaseModel):
    """更新成本中心：id 由路径决定、不可修改；其余同创建。"""

    name: str = Field(min_length=1, max_length=200)
    parent_id: str | None = Field(default=None, max_length=128)
    project: str = Field(default="", max_length=128)
    department: str = Field(default="", max_length=128)
    description: str = Field(default="", max_length=500)
    enabled: bool = True


class CostCenterOut(BaseModel):
    id: str
    name: str
    parent_id: str | None = None
    level: int
    project: str = ""
    department: str = ""
    description: str = ""
    enabled: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None


class CostCenterTreeNodeOut(CostCenterOut):
    children: list[CostCenterTreeNodeOut] = Field(default_factory=list)


class CostCenterListOut(BaseModel):
    items: list[CostCenterOut]
    total: int
    tree: list[CostCenterTreeNodeOut]


class CostCenterDeleteOut(BaseModel):
    id: str
    deleted: bool = True


# ---- 分账规则 ----


class RuleConditionsIn(BaseModel):
    account_ids: list[str] = Field(default_factory=list)
    resource_group_ids: list[str] = Field(default_factory=list)
    region_ids: list[str] = Field(default_factory=list)
    tags: dict[str, str] = Field(default_factory=dict)


class RuleConditionsOut(BaseModel):
    account_ids: list[str] = Field(default_factory=list)
    resource_group_ids: list[str] = Field(default_factory=list)
    region_ids: list[str] = Field(default_factory=list)
    tags: dict[str, str] = Field(default_factory=dict)


class AllocationRuleIn(BaseModel):
    """创建/更新分账规则：枚举与条件取值交由领域校验（INVALID_TAG_VALUE 422）。"""

    name: str = Field(min_length=1, max_length=200)
    cost_center_id: str = Field(min_length=1, max_length=128)
    allocation_type: str = Field(min_length=1, max_length=32)
    match_mode: str = Field(default="and", min_length=1, max_length=16)
    conditions: RuleConditionsIn = Field(default_factory=RuleConditionsIn)
    priority: int = 0
    enabled: bool = True


class AllocationRuleOut(BaseModel):
    rule_id: str
    name: str
    cost_center_id: str
    allocation_type: str
    match_mode: str
    conditions: RuleConditionsOut
    priority: int
    enabled: bool
    created_at: datetime | None = None
    updated_at: datetime | None = None


class AllocationRuleListOut(BaseModel):
    items: list[AllocationRuleOut]
    total: int


class AllocationRuleDeleteOut(BaseModel):
    rule_id: str
    deleted: bool = True


# ---- 分账执行与多维结果 ----


class AllocationExecuteIn(BaseModel):
    period: str | None = Field(default=None, pattern=PERIOD_PATTERN)


class AllocationExecuteItemOut(BaseModel):
    cost_center_id: str
    cost: str
    share: str
    rule_id: str | None = None
    allocation_type: str | None = None
    matched: bool = False


class AllocationExecuteOut(BaseModel):
    period: str
    total: str
    allocated: str
    unallocated: str
    items: list[AllocationExecuteItemOut]
    executed: bool = True


class AllocationResultItemOut(BaseModel):
    key: str
    label: str
    cost: str
    share: str


class AllocationResultOut(BaseModel):
    period: str
    dimension: str
    total: str
    items: list[AllocationResultItemOut]
    executed: bool


# ---- 共享资源分摊 ----


class SharedSplitTargetIn(BaseModel):
    cost_center_id: str = Field(min_length=1, max_length=128)
    name: str = Field(default="", max_length=200)
    usage: Decimal | None = None
    ratio: Decimal | None = None


class SharedSplitIn(BaseModel):
    period: str | None = Field(default=None, pattern=PERIOD_PATTERN)
    resource_id: str | None = Field(default=None, max_length=128)
    product_code: str | None = Field(default=None, max_length=64)
    cost: Decimal
    method: str = Field(min_length=1, max_length=16)
    targets: list[SharedSplitTargetIn] = Field(min_length=1, max_length=200)
    ratios: dict[str, Decimal] | None = None


class SharedSplitItemOut(BaseModel):
    cost_center_id: str
    name: str
    cost: str
    share: str
    ratio: str
    usage: str | None = None


class SharedSplitOut(BaseModel):
    split_id: str
    period: str
    resource_id: str | None = None
    product_code: str | None = None
    cost: str
    method: str
    ratios: dict[str, str]
    items: list[SharedSplitItemOut]
    total: str


CostCenterTreeNodeOut.model_rebuild()
