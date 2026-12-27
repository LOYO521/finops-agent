"""SQLite 轻量迁移：create_all 不会给既有表补列，这里做幂等 ALTER TABLE。

生产环境迁移由 Alembic 接管；当前兼容既有演示库（make seed 生成的 finops.db）与真实库。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, inspect, text

from finops.db.sqlite.models import (
    Base,
    Budget,
    BudgetAlert,
    KnowledgeDocument,
    KnowledgeTask,
    OptimizationTask,
)
from finops.domain.billing.product_names import PRODUCT_NAME_BY_CODE

# 资源表新增列：name -> SQLite 类型
_RESOURCE_NEW_COLUMNS = {
    "created_at": "DATETIME",
    "first_seen_at": "DATETIME",
    "account_id": "VARCHAR(64)",
    "resource_group_id": "VARCHAR(128)",
}

# 账单表新增列：name -> SQLite 类型
_BILL_NEW_COLUMNS = {
    "product_name": "VARCHAR(128)",
    "charge_type": "VARCHAR(32) DEFAULT 'postpaid'",
}

# 新增表（create_all 只补缺失表；旧库若已有同名表缺列则补列）
_NEW_TABLES: tuple[Any, ...] = (
    OptimizationTask.__table__,
    Budget.__table__,
    BudgetAlert.__table__,
    KnowledgeDocument.__table__,
    KnowledgeTask.__table__,
)
_NEW_TABLE_COLUMNS: dict[str, dict[str, str]] = {
    "optimization_tasks": {
        "task_id": "VARCHAR(36)",
        "rule_code": "VARCHAR(64)",
        "resource_id": "VARCHAR(128)",
        "resource_type": "VARCHAR(32)",
        "period": "VARCHAR(7)",
        "problem": "TEXT",
        "recommendation": "TEXT",
        "impact_amount": "NUMERIC(18, 6)",
        "currency": "VARCHAR(8) DEFAULT 'CNY'",
        "risk_level": "VARCHAR(16) DEFAULT 'low'",
        "doc_id": "VARCHAR(64)",
        "owner": "VARCHAR(128)",
        "status": "VARCHAR(16) DEFAULT 'pending'",
        "ignore_reason": "TEXT",
        "evidence": "JSON DEFAULT '{}'",
        "created_at": "DATETIME",
        "updated_at": "DATETIME",
    },
    "budgets": {
        "budget_id": "VARCHAR(36)",
        "scope_type": "VARCHAR(32)",
        "scope_value": "VARCHAR(128)",
        "period": "VARCHAR(7)",
        "amount": "NUMERIC(18, 6)",
        "currency": "VARCHAR(8) DEFAULT 'CNY'",
        "owner": "VARCHAR(128) DEFAULT ''",
        "thresholds": "JSON DEFAULT '[50, 80, 100]'",
        "created_at": "DATETIME",
        "updated_at": "DATETIME",
    },
    "budget_alerts": {
        "alert_id": "VARCHAR(36)",
        "budget_id": "VARCHAR(36)",
        "period": "VARCHAR(7)",
        "threshold_pct": "INTEGER",
        "level": "VARCHAR(16)",
        "spent": "NUMERIC(18, 6)",
        "amount": "NUMERIC(18, 6)",
        "usage_pct": "NUMERIC(18, 6)",
        "message": "TEXT",
        "channels": "JSON DEFAULT '[]'",
        "notified_at": "DATETIME",
        "created_at": "DATETIME",
    },
    "knowledge_documents": {
        "doc_id": "VARCHAR(64)",
        "source": "VARCHAR(512)",
        "name": "VARCHAR(256)",
        "title": "VARCHAR(512)",
        "url": "VARCHAR(1024)",
        "kind": "VARCHAR(16)",
        "size_bytes": "INTEGER",
        "category": "VARCHAR(64)",
        "product": "VARCHAR(64)",
        "phase": "VARCHAR(32)",
        "tags": "JSON",
        "status": "VARCHAR(16)",
        "failure_reason": "TEXT",
        "chunk_count": "INTEGER",
        "created_at": "DATETIME",
        "updated_at": "DATETIME",
        "indexed_at": "DATETIME",
    },
    "knowledge_tasks": {
        "task_id": "VARCHAR(36)",
        "status": "VARCHAR(16)",
        "total_files": "INTEGER",
        "processed_files": "INTEGER",
        "indexed_files": "INTEGER",
        "failed_files": "INTEGER",
        "total_chunks": "INTEGER",
        "detail": "TEXT",
        "created_at": "DATETIME",
        "updated_at": "DATETIME",
    },
}


def ensure_schema(engine: Engine) -> None:
    """对既有库补齐新增列/新表，并回填历史数据（幂等，可重复执行）。"""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "resources" in tables:
        _ensure_resources(engine, inspector)
    if "bills" in tables:
        _ensure_bills(engine, inspector)
    _ensure_new_tables(engine, inspector)


def _ensure_resources(engine: Engine, inspector: object) -> None:
    """补齐 resources 表的新列，并把老数据的 first_seen_at 回填为 snapshot_at。"""
    existing = {column["name"] for column in inspector.get_columns("resources")}  # type: ignore[attr-defined]
    missing = {name: ddl for name, ddl in _RESOURCE_NEW_COLUMNS.items() if name not in existing}
    if not missing:
        return
    with engine.begin() as connection:
        for name, ddl_type in missing.items():
            connection.execute(text(f"ALTER TABLE resources ADD COLUMN {name} {ddl_type}"))
        if "first_seen_at" in missing:
            connection.execute(
                text("UPDATE resources SET first_seen_at = snapshot_at WHERE first_seen_at IS NULL")
            )


def _ensure_bills(engine: Engine, inspector: object) -> None:
    """补齐 bills.product_name / charge_type，并幂等回填历史账单。"""
    existing = {column["name"] for column in inspector.get_columns("bills")}  # type: ignore[attr-defined]
    with engine.begin() as connection:
        for column_name, ddl_type in _BILL_NEW_COLUMNS.items():
            if column_name not in existing:
                connection.execute(
                    text(f"ALTER TABLE bills ADD COLUMN {column_name} {ddl_type}")
                )
        rows = connection.execute(
            text(
                "SELECT DISTINCT product_code FROM bills "
                "WHERE product_name IS NULL OR product_name = ''"
            )
        ).all()
        for (product_code,) in rows:
            product_name = PRODUCT_NAME_BY_CODE.get(product_code)
            if not product_name:
                continue
            connection.execute(
                text(
                    "UPDATE bills SET product_name = :name "
                    "WHERE product_code = :code AND (product_name IS NULL OR product_name = '')"
                ),
                {"name": product_name, "code": product_code},
            )
        # 旧数据计费方式统一回填为按量付费（幂等）
        connection.execute(
            text(
                "UPDATE bills SET charge_type = 'postpaid' "
                "WHERE charge_type IS NULL OR charge_type = ''"
            )
        )


def _ensure_new_tables(engine: Engine, inspector: object) -> None:
    """幂等创建新表；若旧库已有同名表则补加缺失列。"""
    Base.metadata.create_all(engine, tables=list(_NEW_TABLES), checkfirst=True)
    tables = set(inspector.get_table_names())  # type: ignore[attr-defined]
    for table_name, columns in _NEW_TABLE_COLUMNS.items():
        if table_name not in tables:
            continue
        existing = {column["name"] for column in inspector.get_columns(table_name)}  # type: ignore[attr-defined]
        missing = {name: ddl for name, ddl in columns.items() if name not in existing}
        if not missing:
            continue
        with engine.begin() as connection:
            for name, ddl_type in missing.items():
                connection.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {name} {ddl_type}"))


__all__ = ["ensure_schema"]
