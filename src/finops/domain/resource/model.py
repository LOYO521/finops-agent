"""资源上下文领域模型。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class ResourceRecord:
    """云资源快照（ECS/RDS/OSS/EIP），metrics 为判定规则的证据来源。"""

    resource_id: str
    resource_type: str
    region_id: str
    status: str
    tags: dict[str, str] = field(default_factory=dict)
    metrics: dict[str, object] = field(default_factory=dict)
    snapshot_at: datetime | None = None
    created_at: datetime | None = None
    first_seen_at: datetime | None = None
    account_id: str | None = None
    resource_group_id: str | None = None


@dataclass(frozen=True)
class IdleCandidate:
    """命中闲置规则的候选资源（含规则与证据）。"""

    resource_id: str
    resource_type: str
    reason: str
    evidence: dict[str, Any]


@dataclass(frozen=True)
class IdleReport:
    """闲置识别结果：候选列表 + 生效规则数。"""

    candidates: tuple[IdleCandidate, ...]
    rules_applied: int
