"""生成可复现的演示数据（账单 + 资源），用于本地开发与验收。

用法：
    uv run python scripts/seed_demo_data.py            # 覆盖最近 90 天
    uv run python scripts/seed_demo_data.py --days 60
"""

from __future__ import annotations

import argparse
import random
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from finops.db.sqlite.repositories import bills_repo, resources_repo
from finops.db.sqlite.session import get_session_factory, init_db
from finops.domain.billing.model import BillRecord
from finops.domain.billing.product_names import product_display_name
from finops.domain.resource.model import ResourceRecord
from finops.domain.shared.period import Period

SEED = 20261212

# (产品, 实例, 日基线成本, 部门, 环境, 成本中心, AppCode, 计费方式)
BILL_SERIES = [
    ("ecs", "i-2zeecs0001", "186.40", "platform", "prod", "3126", "FDE", "postpaid"),
    ("bailian", "bailian-fde-0001", "36.50", "platform", "prod", "3126", "FDE", "postpaid"),
    ("ecs", "i-2zeecs0002", "92.10", "data", "prod", "3126", "CRM", "prepaid"),
    ("rds", "rm-2zerds0001", "143.80", "data", "prod", "4001", "DATA", "prepaid"),
    ("oss", "oss-finops-logs", "38.60", "platform", "prod", "4001", "DATA", "postpaid"),
    ("eip", "eip-2zeeip0001", "12.30", "growth", "staging", "5001", "GROWTH", "postpaid"),
    ("slb", "lb-2zelb0001", "26.90", "", "prod", "", "", "postpaid"),  # 故意不打部门/成本中心标签
]

RESOURCES = [
    ResourceRecord(
        "i-2zeecs0001",
        "ecs",
        "cn-hangzhou",
        "Running",
        {"AppCode": "FDE", "AppName": "FDE", "CostCenter": "3126"},
        {
            "cpu_avg_pct": 42.5,
            "stopped_days": 0,
            "cpu_max_pct": 65.0,
            "cpu_max_window_days": 30,
            "charge_type": "postpaid",
            "postpaid_months": 6,
            "stable": True,
        },
    ),
    ResourceRecord(
        "i-2zeecs0002",
        "ecs",
        "cn-hangzhou",
        "Running",
        {
            "AppCode": "CRM",
            "AppName": "CRM",
            "BU": "CD",
            "CostCenter": "3126",
            "Environment": "prod",
        },
        {
            "cpu_avg_pct": 3.1,
            "stopped_days": 0,
            "cpu_low_days": 16,
            "cpu_max_pct": 12.0,
            "cpu_max_window_days": 30,
        },
    ),
    ResourceRecord(
        "i-2zeecs0003",
        "ecs",
        "cn-hangzhou",
        "Stopped",
        {"AppCode": "DATA", "AppName": "DATA", "BU": "CD", "CostCenter": "3126"},
        {"cpu_avg_pct": 0.0, "stopped_days": 21, "cpu_low_days": 21, "monthly_cost": 180.0},
    ),
    ResourceRecord(
        "i-2zeecs0004",
        "ecs",
        "cn-shanghai",
        "Running",
        {
            "AppCode": "GROWTH",
            "AppName": "GROWTH",
            "BU": "CD",
            "CostCenter": "5001",
            "Environment": "dev",
        },
        {
            "cpu_avg_pct": 1.8,
            "stopped_days": 0,
            "cpu_low_days": 15,
            "workload_type": "batch",
            "monthly_cost": 95.0,
        },
    ),
    ResourceRecord(
        "rm-2zerds0001",
        "rds",
        "cn-hangzhou",
        "Running",
        {
            "AppCode": "DATA",
            "AppName": "DATA",
            "BU": "CD",
            "CostCenter": "4001",
            "Environment": "prod",
        },
        {
            "connections_avg": 36.0,
            "cpu_max_pct": 22.0,
            "cpu_max_window_days": 30,
        },
    ),
    ResourceRecord(
        "rm-2zerds0002",
        "rds",
        "cn-hangzhou",
        "Running",
        {"AppCode": "DATA", "AppName": "DATA", "CostCenter": "3126"},
        {"connections_avg": 0.2, "monthly_cost": 120.0},
    ),
    ResourceRecord(
        "oss-finops-logs",
        "oss",
        "cn-hangzhou",
        "Running",
        {
            "AppCode": "FDE",
            "AppName": "FDE",
            "BU": "CD",
            "CostCenter": "4001",
            "Environment": "prod",
        },
        {"requests_7d": 12034},
    ),
    ResourceRecord(
        "oss-archive-demo",
        "oss",
        "cn-hangzhou",
        "Running",
        {"AppCode": "DATA", "AppName": "DATA", "BU": "CD", "Environment": "prod"},
        {"requests_7d": 12, "monthly_cost": 30.0},
    ),
    ResourceRecord(
        "eip-2zeeip0001",
        "eip",
        "cn-hangzhou",
        "Available",
        {
            "AppCode": "GROWTH",
            "AppName": "GROWTH",
            "BU": "CD",
            "CostCenter": "5001",
            "Environment": "staging",
        },
        {"bound": False},
    ),
    ResourceRecord(
        "lb-2zelb0001", "slb", "cn-hangzhou", "Running", {}, {"active_connections": 120}
    ),
]

DEFAULT_ACCOUNT_ID = "100001"
RESOURCE_GROUPS = {
    "i-2zeecs0001": "rg-platform",
    "i-2zeecs0002": "rg-data",
    "i-2zeecs0003": "rg-data",
    "i-2zeecs0004": "rg-growth",
    "rm-2zerds0001": "rg-data",
    "rm-2zerds0002": "rg-data",
    "oss-finops-logs": "rg-platform",
    "oss-archive-demo": "rg-data",
    "eip-2zeeip0001": "rg-growth",
    "lb-2zelb0001": "rg-network",
}


def _daily_cost(base: Decimal, day: date, rng: random.Random, spike: bool) -> Decimal:
    weekday_factor = Decimal("0.72") if day.weekday() >= 5 else Decimal("1.0")
    noise = Decimal(str(round(rng.uniform(0.88, 1.12), 4)))
    cost = base * weekday_factor * noise
    if spike:
        cost *= Decimal("3.2")
    return cost.quantize(Decimal("0.01"))


def _resource_created_days(today: date) -> dict[str, date]:
    """为演示资源指定创建日，覆盖今天/本周/本月/上月的标签巡检窗口。"""
    last_month_start = Period(today.year, today.month).previous().bounds().start
    return {
        "i-2zeecs0001": today,
        "i-2zeecs0002": today - timedelta(days=2),
        "i-2zeecs0003": today - timedelta(days=12),
        "i-2zeecs0004": last_month_start + timedelta(days=9),
        "rm-2zerds0001": last_month_start + timedelta(days=19),
        "rm-2zerds0002": today - timedelta(days=45),
        "oss-finops-logs": today - timedelta(days=120),
        "oss-archive-demo": today - timedelta(days=15),
        "eip-2zeeip0001": today - timedelta(days=70),
        "lb-2zelb0001": today - timedelta(days=200),
    }


def seed(days: int = 90, today: date | None = None) -> dict[str, int]:
    init_db()
    today = today or date.today()
    start = today - timedelta(days=days - 1)
    rng = random.Random(SEED)
    created_days = _resource_created_days(today)
    session = get_session_factory()()
    bills = 0
    try:
        for (
            product,
            instance_id,
            base_text,
            department,
            env,
            cost_center,
            app_code,
            charge_type,
        ) in BILL_SERIES:
            base = Decimal(base_text)
            for offset in range(days):
                day = start + timedelta(days=offset)
                # 最后 8 天的 ECS 实例成本人为放大，供异常检测演示
                spike = product == "ecs" and instance_id == "i-2zeecs0001" and offset >= days - 8
                tags = {"env": env}
                if department:
                    tags["department"] = department
                if cost_center:
                    tags["cost_center"] = cost_center
                if app_code:
                    tags["app_code"] = app_code
                bills_repo.upsert_bill(
                    session,
                    BillRecord(
                        bill_date=day,
                        product_code=product,
                        product_name=product_display_name(product),
                        instance_id=instance_id,
                        cost=_daily_cost(base, day, rng, spike),
                        tags=tags,
                        charge_type=charge_type,
                    ),
                )
                bills += 1
        for record in RESOURCES:
            created_day = created_days.get(record.resource_id)
            tags = dict(record.tags)
            if record.resource_id == "oss-archive-demo":
                # 临时资源到期规则演示：lifecycle=temp 且 expire-at 已过期
                tags["lifecycle"] = "temp"
                tags["expire-at"] = (today - timedelta(days=3)).isoformat()
            resources_repo.upsert_resource(
                session,
                ResourceRecord(
                    resource_id=record.resource_id,
                    resource_type=record.resource_type,
                    region_id=record.region_id,
                    status=record.status,
                    tags=tags,
                    metrics=record.metrics,
                    snapshot_at=datetime.now(UTC),
                    created_at=(
                        datetime.combine(created_day, time(9, 30)) if created_day else None
                    ),
                    account_id=record.account_id or DEFAULT_ACCOUNT_ID,
                    resource_group_id=(
                        record.resource_group_id or RESOURCE_GROUPS.get(record.resource_id)
                    ),
                ),
            )
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
    return {"bills": bills, "resources": len(RESOURCES), "days": days, "start": start.isoformat()}


def main() -> None:
    parser = argparse.ArgumentParser(description="填充演示账单与资源数据")
    parser.add_argument("--days", type=int, default=90, help="生成最近多少天的账单")
    args = parser.parse_args()
    stats = seed(days=max(31, args.days))
    print(
        f"已写入 {stats['bills']} 条账单 / {stats['resources']} 个资源，"
        f"区间 {stats['start']} 起共 {stats['days']} 天。"
    )


if __name__ == "__main__":
    main()
