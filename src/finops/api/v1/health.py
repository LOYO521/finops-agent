"""依赖健康检查。"""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import text

from finops.core.config import get_settings
from finops.db.milvus.client import is_available as milvus_available
from finops.db.sqlite.session import get_session_factory

router = APIRouter(tags=["health"])


def _sqlite_ok() -> bool:
    session = get_session_factory()()
    try:
        session.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001 - 健康检查不抛异常
        return False
    finally:
        session.close()


@router.get("/health/deps")
async def deps_health() -> dict[str, str]:
    settings = get_settings()
    return {
        "sqlite": "ok" if _sqlite_ok() else "error",
        "milvus": "ok" if milvus_available() else "unavailable",
        "llm": "configured" if settings.chat_api_key else "missing",
    }
