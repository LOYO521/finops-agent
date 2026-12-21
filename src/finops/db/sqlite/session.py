"""SQLite 会话管理：懒初始化引擎，支持测试时通过环境变量覆盖路径。"""

from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from finops.core.config import get_settings
from finops.db.sqlite.models import Base

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_engine(
            get_settings().sqlite_uri,
            future=True,
            connect_args={"check_same_thread": False},
        )

        @event.listens_for(_engine, "connect")
        def _set_pragma(dbapi_connection, _record) -> None:  # noqa: ANN001 - DBAPI 原生连接
            cursor = dbapi_connection.cursor()
            # WAL 允许 SSE 读取与 Agent 写入并发；busy_timeout 避免瞬时锁冲突
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return _engine


def get_session_factory() -> sessionmaker[Session]:
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(bind=get_engine(), autoflush=False, expire_on_commit=False)
    return _session_factory


def init_db() -> None:
    """建表（幂等）。生产迁移由 Alembic 接管（见 migrations/）。"""
    from finops.db.sqlite.migrations import ensure_schema

    engine = get_engine()
    Base.metadata.create_all(engine)
    ensure_schema(engine)


def reset_state() -> None:
    """仅供测试：丢弃引擎与会话工厂缓存。"""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


def db_session() -> Iterator[Session]:
    """FastAPI 依赖：请求级会话，异常时回滚。"""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
