"""云上资源同步用例：拉取云上资源清单落库，并用标签标准比对云上实际标签。

- 来源经 ResourceInventoryPort 注入（AliyunCloudClient 多地域 ECS 查询，带云上实际标签）；
- 落库经 ResourceRepositoryPort.upsert_many（按 resource_id 覆盖云端标签快照）；
- 比对策略来自 config/tag_policy.yaml（TagPolicyProviderPort）；
- 每次同步登记一条 resource_sync 作业，失败翻译为 502 RESOURCE_SYNC_FAILED。
"""

from __future__ import annotations

import logging
from datetime import date

from finops.application.job_service import JobService
from finops.core.errors import AppError
from finops.domain.enums import SyncStatus
from finops.domain.resource.ports import (
    ResourceInventoryPort,
    ResourceRepositoryPort,
    TagPolicyProviderPort,
)
from finops.domain.resource.tags import TagHealth, TagPolicy, evaluate_tag_health
from finops.schemas.resources import (
    ResourceSyncItemOut,
    ResourceSyncOut,
    TagHealthOut,
    TagPolicyRuleOut,
)

logger = logging.getLogger(__name__)


def _health_out(health: TagHealth) -> TagHealthOut:
    return TagHealthOut(
        status=health.status,
        missing=list(health.missing),
        invalid={key: value for key, value in health.invalid},
    )


class ResourceSyncService:
    """云上资源同步与标签合规比对应用服务。"""

    def __init__(
        self,
        source: ResourceInventoryPort,
        repository: ResourceRepositoryPort,
        policy_provider: TagPolicyProviderPort,
        jobs: JobService,
    ) -> None:
        self._source = source
        self._repository = repository
        self._policy_provider = policy_provider
        self._jobs = jobs

    def sync_ecs(self, region_id: str | None = None) -> ResourceSyncOut:
        """同步云上 ECS 实例（缺省自动发现地域），返回逐资源标签比对结果。"""
        today = date.today()
        job_id = self._jobs.open("resource_sync", today, today)
        try:
            records = list(self._source.list_ecs_instances(region_id))
            stored = self._repository.upsert_many(records)
            policy = TagPolicy.parse(self._policy_provider.load())
            items: list[ResourceSyncItemOut] = []
            compliant = missing = invalid = 0
            for record in records:
                health = evaluate_tag_health(record, policy)
                if health.compliant:
                    compliant += 1
                elif health.missing:
                    missing += 1
                else:
                    invalid += 1
                items.append(
                    ResourceSyncItemOut(
                        resource_id=record.resource_id,
                        resource_type=record.resource_type,
                        region_id=record.region_id,
                        status=record.status,
                        tags=dict(record.tags or {}),
                        tag_health=_health_out(health),
                    )
                )
            regions = sorted({record.region_id for record in records})
            detail = (
                f"resources={stored} compliant={compliant} missing={missing} "
                f"invalid={invalid} regions={','.join(regions) or '-'}"
            )
            self._jobs.close(job_id, SyncStatus.SUCCESS, detail)
        except Exception as exc:  # 网关/仓储错误统一翻译，作业记失败
            logger.warning("资源同步失败: %s", exc)
            self._jobs.close(job_id, SyncStatus.FAILED, f"{type(exc).__name__}: {exc}"[:500])
            raise AppError("RESOURCE_SYNC_FAILED", f"资源同步失败: {exc}", 502) from exc
        return ResourceSyncOut(
            job_id=job_id,
            total=len(items),
            compliant=compliant,
            missing=missing,
            invalid=invalid,
            policy=[
                TagPolicyRuleOut(
                    key=rule.key,
                    allowed_values=list(rule.allowed_values),
                    description=rule.description,
                )
                for rule in policy.rules
            ],
            items=items,
        )


__all__ = ["ResourceSyncService"]
