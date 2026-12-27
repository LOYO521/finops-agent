"""资源标签用例：新增资源窗口查询 + 标签健康评估 + 批量修复/绑定 + 覆盖率治理。

- 窗口语义在 domain/resource/windows.py（今天/本周/本月/上月 → DateRange）；
- 策略与健康度在 domain/resource/tags.py（纯函数）；
- 本层只做编排、错误翻译（DomainError/ValueError → AppError）与输出映射；
- 修复默认只改本地快照；apply_cloud=true 时经 ResourceTagWriterPort 写云上标签。
"""

from __future__ import annotations

import csv
import io
import json
import logging
from datetime import date, datetime, time

from finops.application.job_service import JobService
from finops.core.errors import AppError
from finops.domain.enums import SyncStatus
from finops.domain.resource.model import ResourceRecord
from finops.domain.resource.ports import (
    ResourceRepositoryPort,
    ResourceTagWriterPort,
    TagPolicyProviderPort,
)
from finops.domain.resource.tags import (
    TagHealth,
    TagPolicy,
    compute_tag_coverage,
    evaluate_tag_health,
    validate_tag_assignment,
)
from finops.domain.resource.windows import named_window
from finops.domain.shared.errors import DomainError
from finops.schemas.governance import (
    TagBindOut,
    TagCoverageOut,
    TagKeysOut,
    TagKeySpecOut,
    UntaggedItemOut,
    UntaggedOut,
)
from finops.schemas.resources import (
    NewResourceItemOut,
    NewResourcesOut,
    TagCoverageKeyOut,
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
        jobs: JobService | None = None,
    ) -> None:
        self._repository = repository
        self._policy_provider = policy_provider
        self._writer = writer
        self._jobs = jobs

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
        untagged_ids: list[str] = []
        compliant = missing = invalid = 0
        for record in records:
            health = evaluate_tag_health(record, policy)
            if health.compliant:
                compliant += 1
            elif health.missing:
                missing += 1
            else:
                invalid += 1
            if not health.compliant:
                untagged_ids.append(record.resource_id)
            source = (
                "resource_group"
                if policy.uses_resource_group_fallback(record.resource_type)
                else "tag"
            )
            fallback_value = (
                (record.resource_group_id or None) if source == "resource_group" else None
            )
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
                    source=source,
                    fallback_value=fallback_value,
                )
            )
        coverage_rows = compute_tag_coverage(records, policy)
        below_keys = [row.key for row in coverage_rows if row.below_threshold]
        return NewResourcesOut(
            window=window,
            start=span.start,
            end=span.end,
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
            coverage=[
                TagCoverageKeyOut(
                    key=row.key,
                    tagged=row.tagged,
                    valid=row.valid,
                    invalid=row.invalid,
                    missing=row.missing,
                    total=row.total,
                    coverage=row.coverage.render(),
                    threshold=row.threshold,
                    below_threshold=row.below_threshold,
                    status=row.status,
                )
                for row in coverage_rows
            ],
            coverage_threshold=policy.coverage_threshold,
            below_threshold_keys=below_keys,
            alert=bool(below_keys),
            untagged_ids=untagged_ids,
            items=items,
        )

    # ---- 标签覆盖率治理 ----

    def keys(self) -> TagKeysOut:
        """必打键与标签策略（含阈值与资源组兑底产品）。"""
        policy = self.policy()
        return TagKeysOut(
            required_keys=list(policy.required_keys),
            keys=[
                TagKeySpecOut(
                    key=rule.key,
                    description=rule.description,
                    allowed_values=list(rule.allowed_values),
                )
                for rule in policy.rules
            ],
            coverage_threshold=policy.coverage_threshold,
            resource_group_fallback_products=list(policy.resource_group_fallback_products),
        )

    def _filter_records(
        self,
        records: list[ResourceRecord],
        *,
        resource_type: str | None = None,
        product: str | None = None,
        account: str | None = None,
    ) -> list[ResourceRecord]:
        types = {
            value.strip().lower()
            for value in (resource_type, product)
            if value and value.strip()
        }
        account_norm = (account or "").strip()
        filtered: list[ResourceRecord] = []
        for record in records:
            if types and record.resource_type.strip().lower() not in types:
                continue
            if account_norm and (record.account_id or "").strip() != account_norm:
                continue
            filtered.append(record)
        return filtered

    def coverage(
        self,
        resource_type: str | None = None,
        product: str | None = None,
        account: str | None = None,
    ) -> TagCoverageOut:
        """各必打键覆盖率（已打标资源数/总资源数，<90% 标红）。"""
        policy = self.policy()
        all_records = list(self._repository.iter_all())
        records = self._filter_records(
            all_records, resource_type=resource_type, product=product, account=account
        )
        compliant = missing = invalid = 0
        for record in records:
            health = evaluate_tag_health(record, policy)
            if health.compliant:
                compliant += 1
            elif health.missing:
                missing += 1
            else:
                invalid += 1
        rows = compute_tag_coverage(records, policy)
        keys = [
            TagCoverageKeyOut(
                key=row.key,
                tagged=row.tagged,
                valid=row.valid,
                invalid=row.invalid,
                missing=row.missing,
                total=row.total,
                coverage=row.coverage.render(),
                threshold=row.threshold,
                below_threshold=row.below_threshold,
                status=row.status,
            )
            for row in rows
        ]
        below = [row.key for row in rows if row.below_threshold]
        return TagCoverageOut(
            total=len(records),
            compliant=compliant,
            missing=missing,
            invalid=invalid,
            threshold=policy.coverage_threshold,
            total_resources=len(all_records),
            keys=keys,
            below_threshold_keys=below,
            alert=bool(below),
        )

    def untagged(
        self,
        *,
        resource_type: str | None = None,
        product: str | None = None,
        account: str | None = None,
        key: str | None = None,
        page: int = 1,
        page_size: int = 50,
    ) -> UntaggedOut:
        """待补标清单：缺失/非法必打键的资源，支持筛选与分页（含资源组兑底）。"""
        policy = self.policy()
        records = self._filter_records(
            list(self._repository.iter_all()),
            resource_type=resource_type,
            product=product,
            account=account,
        )
        key_filter = (key or "").strip()
        items: list[UntaggedItemOut] = []
        for record in sorted(records, key=lambda row: (row.resource_type, row.resource_id)):
            health = evaluate_tag_health(record, policy)
            if health.compliant:
                continue
            invalid = {name: value for name, value in health.invalid}
            if key_filter and key_filter not in health.missing and key_filter not in invalid:
                continue
            source = (
                "resource_group"
                if policy.uses_resource_group_fallback(record.resource_type)
                else "tag"
            )
            fallback_value = (
                (record.resource_group_id or None) if source == "resource_group" else None
            )
            items.append(
                UntaggedItemOut(
                    resource_id=record.resource_id,
                    resource_type=record.resource_type,
                    region_id=record.region_id,
                    status=record.status,
                    account_id=record.account_id,
                    resource_group_id=record.resource_group_id,
                    tags=dict(record.tags or {}),
                    missing=list(health.missing),
                    invalid=invalid,
                    source=source,
                    fallback_value=fallback_value,
                )
            )
        total = len(items)
        safe_page = max(int(page), 1)
        safe_size = max(int(page_size), 1)
        start = (safe_page - 1) * safe_size
        return UntaggedOut(
            items=items[start : start + safe_size],
            total=total,
            page=safe_page,
            page_size=safe_size,
            threshold=policy.coverage_threshold,
        )

    def untagged_csv(
        self,
        *,
        resource_type: str | None = None,
        product: str | None = None,
        account: str | None = None,
        key: str | None = None,
    ) -> str:
        """待补标清单 CSV（与 untagged 相同筛选条件，不分页）。"""
        result = self.untagged(
            resource_type=resource_type,
            product=product,
            account=account,
            key=key,
            page=1,
            page_size=100_000,
        )
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(
            [
                "resource_id",
                "resource_type",
                "region_id",
                "status",
                "account_id",
                "resource_group_id",
                "source",
                "fallback_value",
                "missing",
                "invalid",
                "tags",
            ]
        )
        for item in result.items:
            writer.writerow(
                [
                    item.resource_id,
                    item.resource_type,
                    item.region_id,
                    item.status,
                    item.account_id or "",
                    item.resource_group_id or "",
                    item.source,
                    item.fallback_value or "",
                    "|".join(item.missing),
                    "|".join(f"{name}={value}" for name, value in item.invalid.items()),
                    json.dumps(item.tags, ensure_ascii=False, sort_keys=True),
                ]
            )
        return buffer.getvalue()

    def _validate_assignments(
        self, policy: TagPolicy, raw_set: dict[str, str], raw_remove: list[str]
    ) -> tuple[dict[str, str], list[str]]:
        for key, value in raw_set.items():
            try:
                validate_tag_assignment(policy, key.strip(), value.strip())
            except DomainError as exc:
                raise AppError(exc.code, exc.message, 422) from exc
        set_tags = {key.strip(): value.strip() for key, value in raw_set.items() if key.strip()}
        remove_keys = [key.strip() for key in raw_remove if key.strip()]
        return set_tags, remove_keys

    def _apply_local(
        self,
        resource_ids: list[str],
        set_tags: dict[str, str],
        remove_keys: list[str],
        policy: TagPolicy,
    ) -> tuple[list[TagRepairItemOut], int, int]:
        results: list[TagRepairItemOut] = []
        updated = failed = 0
        for resource_id in resource_ids:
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
        return results, updated, failed

    def batch_bind(self, payload: TagRepairIn) -> TagBindOut:
        """批量打标：默认只改本地快照；仅 apply_cloud=true 才写云，失败记失败作业。"""
        policy = self.policy()
        set_tags, remove_keys = self._validate_assignments(policy, payload.set, payload.remove)
        job_id: str | None = None
        if payload.apply_cloud:
            today = date.today()
            if self._jobs is not None:
                job_id = self._jobs.open("tag_bind", today, today)
            try:
                self._apply_cloud(payload.resource_ids, set_tags, remove_keys)
            except AppError as exc:
                if self._jobs is not None and job_id is not None:
                    self._jobs.close(
                        job_id, SyncStatus.FAILED, f"{exc.code}: {exc.message}"[:500]
                    )
                raise
        results, updated, failed = self._apply_local(
            payload.resource_ids, set_tags, remove_keys, policy
        )
        if payload.apply_cloud and self._jobs is not None and job_id is not None:
            self._jobs.close(
                job_id,
                SyncStatus.SUCCESS,
                f"updated={updated} failed={failed} resources={len(payload.resource_ids)}",
            )
        return TagBindOut(
            updated=updated,
            failed=failed,
            apply_cloud=payload.apply_cloud,
            job_id=job_id,
            results=results,
        )

    def repair(self, payload: TagRepairIn) -> TagRepairOut:
        policy = self.policy()
        set_tags, remove_keys = self._validate_assignments(policy, payload.set, payload.remove)

        if payload.apply_cloud:
            self._apply_cloud(payload.resource_ids, set_tags, remove_keys)

        results, updated, failed = self._apply_local(
            payload.resource_ids, set_tags, remove_keys, policy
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
