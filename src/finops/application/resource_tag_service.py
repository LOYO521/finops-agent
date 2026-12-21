"""资源标签用例：新增资源窗口查询 + 标签健康评估 + 批量修复。

- 窗口语义在 domain/resource/windows.py（今天/本周/本月/上月 → DateRange）；
- 策略与健康度在 domain/resource/tags.py（纯函数）；
- 本层只做编排、错误翻译（DomainError/ValueError → AppError）与输出映射；
- 修复默认只改本地快照；apply_cloud=true 时经 ResourceTagWriterPort 写云上标签。
"""

from __future__ import annotations

import logging
from datetime import date, datetime, time

from finops.core.errors import AppError
from finops.domain.resource.ports import (
    ResourceRepositoryPort,
    ResourceTagWriterPort,
    TagPolicyProviderPort,
)
from finops.domain.resource.tags import (
    TagHealth,
    TagPolicy,
    evaluate_tag_health,
    validate_tag_assignment,
)
from finops.domain.resource.windows import named_window
from finops.domain.shared.errors import DomainError
from finops.schemas.resources import (
    NewResourceItemOut,
    NewResourcesOut,
    TagHealthOut,
    TagPolicyRuleOut,
    TagRepairIn,
    TagRepairItemOut,
    TagRepairOut,
)

logger = logging.getLogger(__name__)


def _health_out(health: TagHealth) -> TagHealthOut:
    return TagHealthOut(
        status=health.status,
        missing=list(health.missing),
        invalid={key: value for key, value in health.invalid},
    )


class ResourceTagService:
    """新增资源标签巡检与修复应用服务。"""

    def __init__(
        self,
        repository: ResourceRepositoryPort,
        policy_provider: TagPolicyProviderPort,
        writer: ResourceTagWriterPort | None = None,
    ) -> None:
        self._repository = repository
        self._policy_provider = policy_provider
        self._writer = writer

    def policy(self) -> TagPolicy:
        return TagPolicy.parse(self._policy_provider.load())

    def new_resources(
        self,
        window: str,
        resource_type: str | None = None,
        today: date | None = None,
    ) -> NewResourcesOut:
        try:
            span = named_window(window, today)
        except ValueError as exc:
            raise AppError("INVALID_WINDOW", str(exc), 422) from exc
        policy = self.policy()
        normalized = (resource_type or "").strip().lower() or None
        records = self._repository.list_created_between(
            datetime.combine(span.start, time.min),
            datetime.combine(span.end, time.min),
            normalized,
        )
        items: list[NewResourceItemOut] = []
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
                NewResourceItemOut(
                    resource_id=record.resource_id,
                    resource_type=record.resource_type,
                    region_id=record.region_id,
                    status=record.status,
                    tags=dict(record.tags or {}),
                    created_at=record.created_at,
                    first_seen_at=record.first_seen_at,
                    tag_health=_health_out(health),
                )
            )
        return NewResourcesOut(
            window=window,
            start=span.start,
            end=span.end,
            total=len(items),
            compliant=compliant,
            missing=missing,
            invalid=invalid,
            policy=[
                TagPolicyRuleOut(key=rule.key, allowed_values=list(rule.allowed_values))
                for rule in policy.rules
            ],
            items=items,
        )

    def repair(self, payload: TagRepairIn) -> TagRepairOut:
        policy = self.policy()
        for key, value in payload.set.items():
            try:
                validate_tag_assignment(policy, key.strip(), value.strip())
            except DomainError as exc:
                raise AppError(exc.code, exc.message, 422) from exc
        set_tags = {key.strip(): value.strip() for key, value in payload.set.items()}
        remove_keys = [key.strip() for key in payload.remove if key.strip()]

        if payload.apply_cloud:
            self._apply_cloud(payload.resource_ids, set_tags, remove_keys)

        results: list[TagRepairItemOut] = []
        updated = failed = 0
        for resource_id in payload.resource_ids:
            record = self._repository.update_tags(resource_id, set_tags, remove_keys)
            if record is None:
                failed += 1
                results.append(
                    TagRepairItemOut(resource_id=resource_id, status="not_found", tags={})
                )
                continue
            updated += 1
            results.append(
                TagRepairItemOut(
                    resource_id=resource_id,
                    status="updated",
                    tags=dict(record.tags or {}),
                    tag_health=_health_out(evaluate_tag_health(record, policy)),
                )
            )
        return TagRepairOut(updated=updated, failed=failed, results=results)

    def _apply_cloud(
        self, resource_ids: list[str], set_tags: dict[str, str], remove_keys: list[str]
    ) -> None:
        """按 (资源类型, 地域) 分组调用云侧标签写入；失败翻译为 502。"""
        if self._writer is None:
            raise AppError("CLOUD_TAG_UNSUPPORTED", "未配置云侧标签写入能力", 422)
        records: dict[tuple[str, str], list[str]] = {}
        for resource_id in resource_ids:
            record = self._repository.get(resource_id)
            if record is None:
                continue
            records.setdefault((record.resource_type, record.region_id), []).append(resource_id)
        try:
            for (resource_type, region_id), ids in records.items():
                if set_tags:
                    self._writer.tag_resources(region_id, resource_type, ids, set_tags)
                if remove_keys:
                    self._writer.untag_resources(region_id, resource_type, ids, remove_keys)
        except Exception as exc:  # 网关错误类型不反向依赖 application，统一翻译
            logger.warning("云侧标签写入失败: %s", exc)
            raise AppError("CLOUD_TAG_FAILED", f"云侧标签写入失败: {exc}", 502) from exc


__all__ = ["ResourceTagService"]
