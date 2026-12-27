"""阿里云只读客户端：实例账单与 ECS 资源清单（惰性导入 SDK）。

- 账单方法实现 domain.sync.ports.BillingSourcePort（ACL：计费项 → BillRecord 粒度折叠在此完成）；
- ECS 快照方法在资源上下文迁移（step 2）前由同步脚本直接使用。
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from finops.core.config import get_settings
from finops.domain.billing.charge_types import normalize_charge_type
from finops.domain.billing.model import BillRecord
from finops.domain.resource.model import ResourceRecord
from finops.domain.shared.period import Period

logger = logging.getLogger(__name__)


class AliyunClientError(RuntimeError):
    """阿里云上游调用失败。"""


# 写云接口（TagResources / UntagResources）限流与重试参数
_TAG_WRITE_MIN_INTERVAL_SECONDS = 0.2  # QPS ≤ 5
_TAG_WRITE_MAX_ATTEMPTS = 3
_TAG_WRITE_BACKOFF_BASE_SECONDS = 0.2

_tag_write_lock = threading.Lock()
_last_tag_write_at = 0.0


def _throttle_tag_write() -> None:
    """写云打标限流：全局限流器保证相邻调用间隔 ≥ 0.2s（QPS ≤ 5）。"""
    global _last_tag_write_at
    with _tag_write_lock:
        now = time.monotonic()
        wait = _TAG_WRITE_MIN_INTERVAL_SECONDS - (now - _last_tag_write_at)
        if wait > 0:
            time.sleep(wait)
            now = time.monotonic()
        _last_tag_write_at = now


def _call_with_retry(action: Callable[[], Any], label: str, *, throttle: bool = False) -> Any:
    """指数退避重试：最多 3 次尝试，退避间隔 0.2s × 2^(attempt-1)，最终抛 AliyunClientError。"""
    last_exc: Exception | None = None
    for attempt in range(1, _TAG_WRITE_MAX_ATTEMPTS + 1):
        if throttle:
            _throttle_tag_write()
        try:
            return action()
        except Exception as exc:  # SDK 异常类型随版本变化，统一兜底
            last_exc = exc
            if attempt >= _TAG_WRITE_MAX_ATTEMPTS:
                break
            delay = _TAG_WRITE_BACKOFF_BASE_SECONDS * (2 ** (attempt - 1))
            logger.warning("%s 第 %d 次尝试失败，%.1fs 后重试: %s", label, attempt, delay, exc)
            time.sleep(delay)
    raise AliyunClientError(f"{label} 失败: {last_exc}") from last_exc


def _to_decimal(value: Any) -> Decimal:
    try:
        return Decimal(str(value or 0))
    except (InvalidOperation, ValueError):
        return Decimal("0")


def _parse_tags(raw: Any) -> dict[str, str]:
    """解析 BSS 账单 Tag 字段。

    阿里云实际返回格式为 `key:<标签键> value:<标签值>`，多条以 `;` 分隔，
    标签键自身可能含冒号（如 `acs:cms:workspace`）；同时兼容旧格式 `k:v` / `k=v`。
    未开启分账标签时为空。
    """
    text = str(raw or "").strip()
    if not text:
        return {}
    tags: dict[str, str] = {}
    if "key:" in text and " value:" in text:
        for part in text.split(";"):
            part = part.strip()
            if not part.startswith("key:"):
                continue
            key, sep, value = part[4:].partition(" value:")
            key = key.strip()
            if sep and key:
                tags[key] = value.strip()
        if tags:
            return tags
    for part in re.split(r"[,;]", text):
        key, sep, value = part.partition(":")
        if not sep:
            key, sep, value = part.partition("=")
        key = key.strip()
        if key and sep:
            tags[key] = value.strip()
    return tags


def _parse_creation_time(raw: Any) -> datetime | None:
    """解析 ECS CreationTime（ISO8601，形如 2026-12-01T10:20Z）；无法解析返回 None。"""
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None


class AliyunCloudClient:
    """BSS OpenAPI + ECS 只读客户端，凭证来自环境变量。

    实现 BillingSourcePort（结构子类型，无需显式继承 Protocol）。
    """

    def __init__(self) -> None:
        self.settings = get_settings()

    def _require_credentials(self) -> None:
        if not self.settings.alibaba_cloud_access_key_id:
            raise AliyunClientError("未配置 ALIBABA_CLOUD_ACCESS_KEY_ID / SECRET")

    def _bss_client(self) -> Any:
        self._require_credentials()
        try:
            from alibabacloud_bssopenapi20171214.client import Client
            from alibabacloud_tea_openapi import models as open_api_models
        except ImportError as exc:
            raise AliyunClientError(
                "BSS SDK 未安装：请先安装 alibabacloud-bssopenapi20171214"
            ) from exc
        config = open_api_models.Config(
            access_key_id=self.settings.alibaba_cloud_access_key_id,
            access_key_secret=self.settings.alibaba_cloud_access_key_secret,
            endpoint="business.aliyuncs.com",
            connect_timeout=10_000,
            read_timeout=30_000,
        )
        return Client(config)

    def query_instance_bill(self, period: Period) -> list[BillRecord]:
        """拉取账期按实例账单（DescribeInstanceBill，自动翻页）。

        ACL 归一化：同一 (日期, 产品, 实例) 可能包含多条计费项，
        先聚合再返回，避免唯一键覆盖丢金额。
        """
        billing_cycle = period.label
        from alibabacloud_bssopenapi20171214 import models as bss_models

        client = self._bss_client()
        totals: dict[tuple[date, str, str | None], Decimal] = {}
        tags_by_key: dict[tuple[date, str, str | None], dict[str, str]] = {}
        currency_by_key: dict[tuple[date, str, str | None], str] = {}
        names_by_key: dict[tuple[date, str, str | None], str] = {}
        charge_by_key: dict[tuple[date, str, str | None], str] = {}
        next_token: str | None = None
        while True:
            request = bss_models.DescribeInstanceBillRequest(
                billing_cycle=billing_cycle,
                max_results=300,
                next_token=next_token,
                is_billing_item=True,
            )
            try:
                response = client.describe_instance_bill(request)
            except Exception as exc:  # SDK 异常类型随版本变化，统一兜底
                raise AliyunClientError(f"DescribeInstanceBill 失败: {exc}") from exc
            body = response.body
            items = getattr(getattr(body, "data", None), "items", None) or []
            for item in items:
                raw_date = str(getattr(item, "billing_date", "") or f"{billing_cycle}-01")
                bill_date = date.fromisoformat(raw_date[:10])
                product_code = getattr(item, "product_code", None) or "unknown"
                instance_id = getattr(item, "instance_id", None)
                key = (bill_date, product_code, instance_id)
                totals[key] = totals.get(key, Decimal("0")) + _to_decimal(
                    getattr(item, "pretax_amount", None)
                )
                tags_by_key.setdefault(key, {}).update(_parse_tags(getattr(item, "tag", None)))
                currency_by_key.setdefault(key, getattr(item, "currency", None) or "CNY")
                raw_charge = getattr(item, "instance_charge_type", None) or getattr(
                    item, "charge_type", None
                )
                normalized_charge = normalize_charge_type(raw_charge)
                existing_charge = charge_by_key.get(key)
                if existing_charge is None or (
                    existing_charge == "postpaid" and normalized_charge != "postpaid"
                ):
                    charge_by_key[key] = normalized_charge
                product_name = str(getattr(item, "product_name", None) or "").strip()
                if product_name:
                    names_by_key.setdefault(key, product_name)
            next_token = getattr(getattr(body, "data", None), "next_token", None)
            if not next_token:
                break
        return [
            BillRecord(
                bill_date=bill_date,
                product_code=product_code,
                product_name=names_by_key.get((bill_date, product_code, instance_id)) or None,
                instance_id=instance_id,
                cost=cost,
                currency=currency_by_key[(bill_date, product_code, instance_id)],
                charge_type=charge_by_key.get((bill_date, product_code, instance_id), "postpaid"),
                tags=tags_by_key[(bill_date, product_code, instance_id)],
            )
            for (bill_date, product_code, instance_id), cost in totals.items()
        ]

    def list_ecs_instances(self, region_id: str | None = None) -> list[ResourceRecord]:
        """拉取 ECS 实例与云上实际标签快照（含云端创建时间）。

        - 指定 region_id：仅拉取该地域；
        - 未指定：扫描全部候选地域（ALIBABA_CLOUD_REGIONS 优先，否则 DescribeRegions
          自动发现，发现失败回退默认地域），并发查询后按 (region_id, resource_id) 排序。
        """
        if region_id is not None:
            return self._list_ecs_in_region(region_id)
        regions = self._candidate_regions()
        if len(regions) == 1:
            return self._list_ecs_in_region(regions[0])

        records: list[ResourceRecord] = []
        errors: list[str] = []
        succeeded = 0
        with ThreadPoolExecutor(max_workers=min(8, len(regions))) as pool:
            futures = {
                pool.submit(self._list_ecs_in_region, region): region for region in regions
            }
            for future, region in futures.items():
                try:
                    records.extend(future.result())
                    succeeded += 1
                except AliyunClientError as exc:
                    errors.append(f"{region}: {exc}")
        if succeeded == 0 and errors:
            raise AliyunClientError(f"全部地域查询失败: {errors[0]}")
        for error in errors:
            logger.warning("ECS 地域查询失败（已跳过）: %s", error)
        records.sort(key=lambda item: (item.region_id, item.resource_id))
        return records

    def _candidate_regions(self) -> list[str]:
        configured = self.settings.alibaba_cloud_region_list
        if configured:
            return configured
        try:
            regions = self._describe_regions()
            if regions:
                return regions
        except AliyunClientError as exc:
            logger.warning("DescribeRegions 失败，回退默认地域: %s", exc)
        return [self.settings.alibaba_cloud_region_id]

    def _describe_regions(self) -> list[str]:
        """用 ECS DescribeRegions 发现可用地域（只读）。"""
        from alibabacloud_ecs20140526 import models as ecs_models

        client = self._ecs_client(self.settings.alibaba_cloud_region_id)
        try:
            response = client.describe_regions(ecs_models.DescribeRegionsRequest())
        except Exception as exc:
            raise AliyunClientError(f"DescribeRegions 失败: {exc}") from exc
        items = getattr(getattr(response.body, "regions", None), "region", None) or []
        return [str(item.region_id) for item in items if getattr(item, "region_id", None)]

    def _list_ecs_in_region(self, region: str) -> list[ResourceRecord]:
        from alibabacloud_ecs20140526 import models as ecs_models

        client = self._ecs_client(region)
        records: list[ResourceRecord] = []
        page = 1
        while True:
            request = ecs_models.DescribeInstancesRequest(
                region_id=region, page_number=page, page_size=100
            )
            try:
                response = client.describe_instances(request)
            except Exception as exc:
                raise AliyunClientError(f"DescribeInstances 失败: {exc}") from exc
            instances = getattr(response.body, "instances", None)
            items = getattr(instances, "instance", None) or []
            for instance in items:
                tags_container = getattr(instance, "tags", None)
                tag_items = getattr(tags_container, "tag", None) or []
                tags = {
                    tag.tag_key: tag.tag_value for tag in tag_items if getattr(tag, "tag_key", None)
                }
                records.append(
                    ResourceRecord(
                        resource_id=instance.instance_id,
                        resource_type="ecs",
                        region_id=region,
                        status=getattr(instance, "status", "Unknown"),
                        tags=tags,
                        metrics={},
                        snapshot_at=datetime.now(UTC),
                        created_at=_parse_creation_time(
                            getattr(instance, "creation_time", None)
                        ),
                        account_id=self.settings.alibaba_cloud_account_id or None,
                        resource_group_id=(
                            getattr(instance, "resource_group_id", None) or None
                        ),
                    )
                )
            if len(items) < 100:
                break
            page += 1
        return records

    def _ecs_client(self, region: str) -> Any:
        """构造 ECS 客户端（惰性导入 SDK，凭证校验前置）。"""
        self._require_credentials()
        try:
            from alibabacloud_ecs20140526.client import Client
            from alibabacloud_tea_openapi import models as open_api_models
        except ImportError as exc:
            raise AliyunClientError("ECS SDK 未安装：请先安装 alibabacloud-ecs20140526") from exc
        config = open_api_models.Config(
            access_key_id=self.settings.alibaba_cloud_access_key_id,
            access_key_secret=self.settings.alibaba_cloud_access_key_secret,
            endpoint=f"ecs.{region}.aliyuncs.com",
            connect_timeout=10_000,
            read_timeout=30_000,
        )
        return Client(config)

    # ---- 云侧标签写入（ResourceTagWriterPort 的结构子类型实现，需要写 RAM 权限） ----

    def tag_resources(
        self,
        region_id: str,
        resource_type: str,
        resource_ids: list[str],
        tags: dict[str, str],
    ) -> None:
        """调用 ECS TagResources 给实例打标签（当前仅支持 ecs）。"""
        if resource_type != "ecs":
            raise AliyunClientError(f"暂不支持资源类型 {resource_type} 的云侧标签写入")
        from alibabacloud_ecs20140526 import models as ecs_models

        client = self._ecs_client(region_id)
        request = ecs_models.TagResourcesRequest(
            region_id=region_id,
            resource_type="instance",
            resource_id=list(resource_ids),
            tag=[
                ecs_models.TagResourcesRequestTag(key=key, value=value)
                for key, value in tags.items()
            ],
        )
        _call_with_retry(lambda: client.tag_resources(request), "TagResources", throttle=True)

    def untag_resources(
        self,
        region_id: str,
        resource_type: str,
        resource_ids: list[str],
        tag_keys: list[str],
    ) -> None:
        """调用 ECS UntagResources 移除实例标签（当前仅支持 ecs）。"""
        if resource_type != "ecs":
            raise AliyunClientError(f"暂不支持资源类型 {resource_type} 的云侧标签写入")
        from alibabacloud_ecs20140526 import models as ecs_models

        client = self._ecs_client(region_id)
        request = ecs_models.UntagResourcesRequest(
            region_id=region_id,
            resource_type="instance",
            resource_id=list(resource_ids),
            tag_key=list(tag_keys),
        )
        _call_with_retry(
            lambda: client.untag_resources(request), "UntagResources", throttle=True
        )
