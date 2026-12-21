"""SQLite 轻量迁移：create_all 不会给既有表补列，这里做幂等 ALTER TABLE。

生产环境迁移由 Alembic 接管；当前兼容既有演示库（make seed 生成的 finops.db）与真实库。
"""

from __future__ import annotations

from sqlalchemy import Engine, inspect, text

from finops.domain.billing.product_names import PRODUCT_NAME_BY_CODE

# 资源表新增列：name -> SQLite 类型
_RESOURCE_NEW_COLUMNS = {
    "created_at": "DATETIME",
    "first_seen_at": "DATETIME",
}

# 账单表新增列：name -> SQLite 类型
_BILL_NEW_COLUMNS = {
    "product_name": "VARCHAR(128)",
}


def ensure_schema(engine: Engine) -> None:
    """对既有库补齐新增列，并回填历史数据（幂等，可重复执行）。"""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    if "resources" in tables:
        _ensure_resources(engine, inspector)
    if "bills" in tables:
        _ensure_bills(engine, inspector)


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
    """补齐 bills.product_name，并按兜底映射回填历史账单的产品中文名。"""
    existing = {column["name"] for column in inspector.get_columns("bills")}  # type: ignore[attr-defined]
    with engine.begin() as connection:
        for name, ddl_type in _BILL_NEW_COLUMNS.items():
            if name not in existing:
                connection.execute(text(f"ALTER TABLE bills ADD COLUMN {name} {ddl_type}"))
        rows = connection.execute(
            text(
                "SELECT DISTINCT product_code FROM bills "
                "WHERE product_name IS NULL OR product_name = ''"
            )
        ).all()
        for (product_code,) in rows:
            name = PRODUCT_NAME_BY_CODE.get(product_code)
            if not name:
                continue
            connection.execute(
                text(
                    "UPDATE bills SET product_name = :name "
                    "WHERE product_code = :code AND (product_name IS NULL OR product_name = '')"
                ),
                {"name": name, "code": product_code},
            )


__all__ = ["ensure_schema"]
