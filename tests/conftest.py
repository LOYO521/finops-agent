"""测试夹具：每个测试独立的 SQLite 文件、API Key 与离线依赖。"""

from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

API_KEY = "test-key"


def _neutralize_pymilvus_dotenv() -> None:
    """pymilvus.settings 导入时会 load_dotenv() 把真实 .env 注入 os.environ。

    若不在测试早期中和，后续 `Settings()` 会读到真实配置（如 DEEPSEEK_MODEL），
    破坏夹具隔离并造成跨测试污染。这里预先触发导入并移除本次新增的环境变量。
    """
    before = set(os.environ)
    try:
        import pymilvus  # noqa: F401  # 触发其内置的 load_dotenv()
    except ImportError:  # pragma: no cover - 依赖缺失场景
        return
    for key in set(os.environ) - before:
        os.environ.pop(key, None)


_neutralize_pymilvus_dotenv()


def _reset_caches() -> None:
    from finops.core import config
    from finops.db.sqlite import session as db_session
    from finops.rag import sag2

    config.get_settings.cache_clear()
    db_session.reset_state()
    sag2.reset_state()


@pytest.fixture()
def app_env(tmp_path, monkeypatch) -> Iterator[None]:
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("API_KEY", API_KEY)
    monkeypatch.setenv("LLM_PROVIDER", "dashscope")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "")
    monkeypatch.setenv("MILVUS_HOST", "127.0.0.1")
    monkeypatch.setenv("MILVUS_PORT", "19530")
    monkeypatch.setenv("KNOWLEDGE_DIR", str(tmp_path / "knowledge"))
    monkeypatch.setenv("KNOWLEDGE_UPLOAD_MAX_MB", "20")
    # 检索引擎默认固定为 milvus，避免本机 .env 的 RAG_ENGINE/SAG2 配置污染测试
    monkeypatch.setenv("RAG_ENGINE", "milvus")
    monkeypatch.setenv("SAG2_MODE", "fast")
    monkeypatch.setenv("SAG2_COMMAND", "sag")
    monkeypatch.setenv("SAG2_TIMEOUT", "30")
    monkeypatch.setenv("SAG2_DATA_DIR", "")
    # 通知通道默认清空，防止测试触发真实外发
    monkeypatch.setenv("NOTIFY_DINGTALK_WEBHOOK", "")
    monkeypatch.setenv("NOTIFY_WEBHOOK_URL", "")
    monkeypatch.setenv("NOTIFY_WEBHOOK_TOKEN", "")
    monkeypatch.setenv("NOTIFY_SMTP_HOST", "")
    monkeypatch.setenv("NOTIFY_SMTP_PORT", "465")
    monkeypatch.setenv("NOTIFY_SMTP_USER", "")
    monkeypatch.setenv("NOTIFY_SMTP_PASSWORD", "")
    monkeypatch.setenv("NOTIFY_SMTP_USE_TLS", "true")
    monkeypatch.setenv("NOTIFY_EMAIL_FROM", "")
    monkeypatch.setenv("NOTIFY_EMAIL_TO", "")
    _reset_caches()
    yield
    _reset_caches()


@pytest.fixture()
def client(app_env) -> Iterator[TestClient]:
    from finops.main import create_app

    with TestClient(create_app()) as test_client:
        test_client.headers.update({"X-API-Key": API_KEY})
        yield test_client


@pytest.fixture()
def seeded_client(client: TestClient) -> TestClient:
    from tests.factories import seed_demo

    seed_demo(days=60)
    return client
