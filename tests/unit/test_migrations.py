"""SQLite 幂等迁移单测：bills.product_name 补列与兜底回填。"""

from __future__ import annotations

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError

from finops.db.sqlite.migrations import ensure_schema
from finops.db.sqlite.models import Base


def test_ensure_schema_adds_and_backfills_product_name(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE bills (id INTEGER PRIMARY KEY, product_code VARCHAR(64), "
                "cost NUMERIC(18,6))"
            )
        )
        connection.execute(
            text("INSERT INTO bills (product_code, cost) VALUES ('ecs', 1), ('custom-x', 2)")
        )

    ensure_schema(engine)
    ensure_schema(engine)  # 幂等：重复执行不报错、不覆盖已有值

    columns = {column["name"] for column in inspect(engine).get_columns("bills")}
    assert "product_name" in columns
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT product_code, product_name FROM bills ORDER BY id")
        ).all()
    assert rows == [("ecs", "云服务器 ECS"), ("custom-x", None)]


def test_ensure_bills_keeps_existing_product_name(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE bills (id INTEGER PRIMARY KEY, product_code VARCHAR(64), "
                "cost NUMERIC(18,6), product_name VARCHAR(128))"
            )
        )
        connection.execute(
            text(
                "INSERT INTO bills (product_code, cost, product_name) "
                "VALUES ('sfm', 1, '云端自定义百炼名'), ('ecs', 2, NULL)"
            )
        )

    ensure_schema(engine)

    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT product_code, product_name FROM bills ORDER BY id")
        ).all()
    assert rows == [("sfm", "云端自定义百炼名"), ("ecs", "云服务器 ECS")]


def test_ensure_schema_upgrades_legacy_knowledge_tables(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE knowledge_documents (doc_id VARCHAR(64) PRIMARY KEY, "
                "source VARCHAR(512), status VARCHAR(16))"
            )
        )
        connection.execute(
            text(
                "INSERT INTO knowledge_documents (doc_id, source, status) "
                "VALUES ('d1', 'uploads/a.md', 'indexed')"
            )
        )

    ensure_schema(engine)
    ensure_schema(engine)  # 幂等

    inspector = inspect(engine)
    doc_columns = {column["name"] for column in inspector.get_columns("knowledge_documents")}
    assert {
        "doc_id",
        "source",
        "category",
        "status",
        "chunk_count",
        "failure_reason",
        "indexed_at",
    } <= doc_columns
    assert "knowledge_tasks" in inspector.get_table_names()
    task_columns = {column["name"] for column in inspector.get_columns("knowledge_tasks")}
    assert {
        "task_id",
        "status",
        "total_files",
        "processed_files",
        "indexed_files",
        "failed_files",
        "total_chunks",
        "detail",
    } <= task_columns


def test_ensure_schema_adds_and_backfills_charge_type(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE bills (id INTEGER PRIMARY KEY, product_code VARCHAR(64), "
                "cost NUMERIC(18,6))"
            )
        )
        connection.execute(
            text("INSERT INTO bills (product_code, cost) VALUES ('ecs', 1), ('rds', 2)")
        )

    ensure_schema(engine)
    ensure_schema(engine)  # 幂等

    columns = {column["name"] for column in inspect(engine).get_columns("bills")}
    assert "charge_type" in columns
    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT product_code, charge_type FROM bills ORDER BY id")
        ).all()
    assert rows == [("ecs", "postpaid"), ("rds", "postpaid")]


def test_ensure_bills_backfills_blank_charge_type_and_keeps_explicit(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE bills (id INTEGER PRIMARY KEY, product_code VARCHAR(64), "
                "cost NUMERIC(18,6), product_name VARCHAR(128), charge_type VARCHAR(32))"
            )
        )
        connection.execute(
            text(
                "INSERT INTO bills (product_code, cost, charge_type) VALUES "
                "('ecs', 1, 'prepaid'), ('rds', 2, 'spot'), ('oss', 3, NULL), ('slb', 4, '')"
            )
        )

    ensure_schema(engine)
    ensure_schema(engine)

    with engine.connect() as connection:
        rows = connection.execute(
            text("SELECT product_code, charge_type FROM bills ORDER BY id")
        ).all()
    assert rows == [
        ("ecs", "prepaid"),
        ("rds", "spot"),
        ("oss", "postpaid"),
        ("slb", "postpaid"),
    ]


def test_ensure_resources_backfills_first_seen_at_from_snapshot_at(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE resources (resource_id VARCHAR(128) PRIMARY KEY, "
                "resource_type VARCHAR(32), region_id VARCHAR(64), status VARCHAR(32), "
                "tags JSON, metrics JSON, snapshot_at DATETIME)"
            )
        )
        connection.execute(
            text(
                "INSERT INTO resources (resource_id, resource_type, region_id, status, "
                "tags, metrics, snapshot_at) VALUES ('i-1', 'ecs', 'cn-hangzhou', 'Running', "
                "'{}', '{}', '2026-11-05 08:00:00')"
            )
        )

    ensure_schema(engine)
    ensure_schema(engine)

    columns = {column["name"] for column in inspect(engine).get_columns("resources")}
    assert {"created_at", "first_seen_at", "account_id", "resource_group_id"} <= columns
    with engine.connect() as connection:
        row = connection.execute(
            text("SELECT first_seen_at, snapshot_at FROM resources")
        ).one()
    assert str(row[0]) == str(row[1]) == "2026-11-05 08:00:00"


def test_ensure_schema_upgrades_legacy_optimization_and_budget_tables(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'legacy.db'}")
    with engine.begin() as connection:
        for table, pk in (
            ("optimization_tasks", "task_id"),
            ("budgets", "budget_id"),
            ("budget_alerts", "alert_id"),
        ):
            connection.execute(
                text(f"CREATE TABLE {table} ({pk} VARCHAR(36) PRIMARY KEY)")
            )

    ensure_schema(engine)
    ensure_schema(engine)  # 幂等

    inspector = inspect(engine)
    assert {
        "task_id",
        "rule_code",
        "resource_id",
        "resource_type",
        "period",
        "problem",
        "recommendation",
        "impact_amount",
        "currency",
        "risk_level",
        "doc_id",
        "owner",
        "status",
        "ignore_reason",
        "evidence",
        "created_at",
        "updated_at",
    } <= {column["name"] for column in inspector.get_columns("optimization_tasks")}
    assert {
        "budget_id",
        "scope_type",
        "scope_value",
        "period",
        "amount",
        "currency",
        "owner",
        "thresholds",
        "created_at",
        "updated_at",
    } <= {column["name"] for column in inspector.get_columns("budgets")}
    assert {
        "alert_id",
        "budget_id",
        "period",
        "threshold_pct",
        "level",
        "spent",
        "amount",
        "usage_pct",
        "message",
        "channels",
        "notified_at",
        "created_at",
    } <= {column["name"] for column in inspector.get_columns("budget_alerts")}


def test_fresh_schema_keeps_bill_unique_key_and_new_table_constraints(tmp_path) -> None:
    engine = create_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    Base.metadata.create_all(engine)
    ensure_schema(engine)
    ensure_schema(engine)  # 幂等

    inspector = inspect(engine)
    assert {"optimization_tasks", "budgets", "budget_alerts"} <= set(
        inspector.get_table_names()
    )
    for table, constraint in (
        ("bills", "uq_bills_key"),
        ("optimization_tasks", "uq_optimization_tasks_key"),
        ("budgets", "uq_budgets_scope"),
        ("budget_alerts", "uq_budget_alerts_key"),
    ):
        names = {item.get("name") for item in inspector.get_unique_constraints(table)}
        assert constraint in names, f"{table} 缺少唯一约束 {constraint}: {names}"

    insert_bill = text(
        "INSERT INTO bills (bill_date, product_code, product_name, instance_id, cost, "
        "currency, charge_type, tags, synced_at) VALUES ("
        "'2026-11-01', 'ecs', '云服务器 ECS', 'i-dup', 1.5, 'CNY', 'postpaid', '{}', "
        "'2026-12-01 00:00:00')"
    )
    with engine.begin() as connection:
        connection.execute(insert_bill)
    with pytest.raises(IntegrityError):
        with engine.begin() as connection:
            connection.execute(insert_bill)
