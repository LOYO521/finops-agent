"""领域枚举：跨层共享的业务取值。"""

from __future__ import annotations

from enum import StrEnum


class ResourceType(StrEnum):
    ECS = "ecs"
    RDS = "rds"
    OSS = "oss"
    EIP = "eip"


class AnomalyDimension(StrEnum):
    PRODUCT = "product"
    TAG = "tag"
    INSTANCE = "instance"


class RunStatus(StrEnum):
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"


class SyncStatus(StrEnum):
    RUNNING = "running"
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"


UNALLOCATED = "__UNALLOCATED__"
