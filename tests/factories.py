"""测试数据工厂：复用演示数据脚本，保证与 make seed 口径一致。"""

from __future__ import annotations

from datetime import date

from scripts.seed_demo_data import seed


def seed_demo(days: int = 60, today: date | None = None) -> dict[str, int]:
    return seed(days=days, today=today)
