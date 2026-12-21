"""系统监控：LLM / Milvus 运行指标与连通性测试。

指标为进程级内存数据（见 core/observability.py），重启清零；
Milvus 可用性用短超时 TCP 探测 + 集合统计，避免阻塞接口。
"""

from __future__ import annotations

import socket
import time
from typing import Any

from fastapi import APIRouter

from finops.core import observability
from finops.core.config import get_settings
from finops.core.llm_pricing import load_pricing
from finops.core.security import mask_secret
from finops.db.milvus.client import get_collection
from finops.integrations.llm.client import LLMClient, LLMError

router = APIRouter(tags=["monitoring"])


def _probe_tcp(host: str, port: int, timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


def _milvus_snapshot() -> dict[str, Any]:
    settings = get_settings()
    snapshot: dict[str, Any] = {
        "host": settings.milvus_host,
        "port": settings.milvus_port,
        "collection": settings.milvus_collection,
        "available": False,
        "row_count": None,
        "error": None,
    }
    if not _probe_tcp(settings.milvus_host, settings.milvus_port):
        snapshot["error"] = f"TCP 不可达 {settings.milvus_host}:{settings.milvus_port}"
        return snapshot
    try:
        collection = get_collection(create=False)
        snapshot["row_count"] = int(collection.num_entities)
        snapshot["available"] = True
    except Exception as exc:  # noqa: BLE001 - 监控接口不抛异常
        snapshot["error"] = f"{type(exc).__name__}: {exc}"[:300]
    return snapshot


@router.get("/monitoring/overview")
async def monitoring_overview() -> dict[str, Any]:
    settings = get_settings()
    llm = LLMClient()
    chat_key_name = "DEEPSEEK_API_KEY" if llm.provider == "deepseek" else "DASHSCOPE_API_KEY"
    return {
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "uptime_seconds": observability.uptime_seconds(),
        "llm": {
            "provider": llm.provider,
            "model": settings.chat_model,
            "base_url": settings.chat_base_url,
            "configured": llm.configured,
            "key_name": chat_key_name,
            "key_masked": mask_secret(settings.chat_api_key) or None,
            "embedding": {
                "model": settings.embedding_model,
                "dim": settings.embedding_dim,
                "configured": bool(settings.dashscope_api_key),
                "degraded": not bool(settings.dashscope_api_key),
                "key_name": "DASHSCOPE_API_KEY",
                "key_masked": mask_secret(settings.dashscope_api_key) or None,
            },
            "stats": observability.llm_stats(),
            "usage": observability.llm_usage(load_pricing()),
            "recent": observability.llm_recent(),
        },
        "milvus": {
            **_milvus_snapshot(),
            "stats": observability.milvus_stats(),
            "recent": observability.milvus_recent(),
        },
    }


@router.post("/monitoring/llm/ping")
async def ping_llm() -> dict[str, Any]:
    """主动发起一次最小对话请求，验证 Key 与网络（会消耗少量 token）。"""
    llm = LLMClient()
    if not llm.configured:
        return {"ok": False, "latency_ms": None, "error": "当前提供商未配置对话 Key"}
    started = time.perf_counter()
    try:
        reply = await llm.complete(system="连通性测试", user="请只回复：OK", temperature=0.0)
    except LLMError as exc:
        return {
            "ok": False,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "error": str(exc)[:300],
        }
    return {
        "ok": True,
        "latency_ms": round((time.perf_counter() - started) * 1000, 1),
        "reply": reply.strip()[:50],
    }
