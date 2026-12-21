"""从阿里云同步账单（可选资源快照）到 SQLite。

用法：
    uv run python scripts/sync_bills.py --period 2026-11
    uv run python scripts/sync_bills.py --period 2026-11 --with-resources

前置条件：.env 中配置只读 RAM 子账号的 AK/SK，且已安装阿里云 SDK。
"""

from __future__ import annotations

import argparse
import sys
from datetime import date

from finops.composition.container import job_service, resource_sync_service, sync_service
from finops.core.errors import AppError
from finops.db.sqlite.session import init_db
from finops.domain.enums import SyncStatus
from finops.domain.shared.period import Period, previous_month
from finops.infrastructure.gateway.aliyun.client import AliyunClientError


def _sync_bills(period: str) -> int:
    start = date.fromisoformat(f"{period}-01")
    job_id = job_service().open("bill_sync", start, start)
    try:
        count = sync_service().sync_bills(Period.parse(period))
    except AliyunClientError as exc:
        job_service().close(job_id, SyncStatus.FAILED, str(exc))
        print(f"账单同步失败：{exc}", file=sys.stderr)
        return 0
    except Exception as exc:  # noqa: BLE001 - CLI 需要给出明确失败信息
        job_service().close(job_id, SyncStatus.FAILED, f"{type(exc).__name__}: {exc}")
        print(f"账单同步异常：{type(exc).__name__}: {exc}", file=sys.stderr)
        return 0
    job_service().close(job_id, SyncStatus.SUCCESS, f"bills={count}")
    return count


def _sync_resources() -> int:
    """同步云上 ECS 资源（自动发现地域）并打印标签标准比对结果。"""
    try:
        result = resource_sync_service().sync_ecs()
    except AppError as exc:
        print(f"资源同步失败：{exc.message}", file=sys.stderr)
        return 0
    print(
        f"资源同步完成：{result.total} 台，合规 {result.compliant}，"
        f"缺标签 {result.missing}，值非法 {result.invalid}。"
    )
    for item in result.items:
        if item.tag_health.status == "ok":
            continue
        parts: list[str] = []
        if item.tag_health.missing:
            parts.append("缺失 " + ", ".join(item.tag_health.missing))
        if item.tag_health.invalid:
            parts.append(
                "非法 "
                + ", ".join(f"{key}={value}" for key, value in item.tag_health.invalid.items())
            )
        print(f"  - {item.resource_id}（{item.region_id}）标签不合规：{'；'.join(parts)}")
    return result.total


def main() -> None:
    parser = argparse.ArgumentParser(description="同步阿里云账单/资源到 SQLite")
    parser.add_argument("--period", default=previous_month(), help="账期 YYYY-MM，默认上一自然月")
    parser.add_argument("--with-resources", action="store_true", help="同时同步 ECS 资源快照")
    args = parser.parse_args()

    init_db()
    count = _sync_bills(args.period)
    print(f"账期 {args.period} 同步账单 {count} 条。")
    if args.with_resources:
        resources = _sync_resources()
        print(f"同步 ECS 资源 {resources} 台。")
    if count == 0:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
