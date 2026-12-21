"""进程级观测指标：LLM 与 Milvus 调用埋点（内存环形缓冲，重启清零）。

设计取舍：单实例轻量部署，不引入 Prometheus/OpenTelemetry 栈；
指标通过 `GET /api/v1/monitoring/overview` 暴露，前端定时轮询。
若未来多实例或需要长期留存，再接入外部监控系统。

LLM 用量按 (kind, provider, model) 与 (key_name, key_masked) 两个维度聚合；
费用按 config/llm_pricing.yaml 的单价估算（元 / 千 tokens），未定价模型 cost=None。
"""

from __future__ import annotations

import threading
import time
from collections import deque
from decimal import Decimal
from typing import Any

from finops.core.llm_pricing import PricingTable, load_pricing

MAX_RECENT = 50
MAX_SAMPLES = 200
_BUCKET_FIELDS = ("calls", "success", "failed", "input_tokens", "output_tokens", "total_tokens")

_lock = threading.Lock()
_started_at = time.time()


def _new_bucket() -> dict[str, int]:
    return {field: 0 for field in _BUCKET_FIELDS}


_llm: dict[str, Any] = {
    "calls": 0,
    "success": 0,
    "failed": 0,
    "total_tokens": 0,
    "input_tokens": 0,
    "output_tokens": 0,
    "latencies": deque(maxlen=MAX_SAMPLES),
    "recent": deque(maxlen=MAX_RECENT),
    # (kind, provider, model) -> bucket
    "by_model": {},
    # (key_name, key_masked) -> {"providers": set, "models": {model_key: bucket}, ...bucket}
    "by_key": {},
}

_milvus: dict[str, Any] = {
    "searches": 0,
    "failed": 0,
    "total_hits": 0,
    "latencies": deque(maxlen=MAX_SAMPLES),
    "recent": deque(maxlen=MAX_RECENT),
}


def _now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def _clip(text: str | None, limit: int = 200) -> str | None:
    if text is None:
        return None
    return text if len(text) <= limit else f"{text[:limit]}…"


def _percentile(samples: deque[float], ratio: float) -> float | None:
    if not samples:
        return None
    ordered = sorted(samples)
    index = min(len(ordered) - 1, max(0, int(round((len(ordered) - 1) * ratio))))
    return round(ordered[index], 1)


def _add_to_bucket(
    bucket: dict[str, int], *, ok: bool, input_tokens: int, output_tokens: int, total_tokens: int
) -> None:
    bucket["calls"] += 1
    if ok:
        bucket["success"] += 1
    else:
        bucket["failed"] += 1
    bucket["input_tokens"] += input_tokens
    bucket["output_tokens"] += output_tokens
    bucket["total_tokens"] += total_tokens


def record_llm_call(
    *,
    kind: str,
    ok: bool,
    latency_ms: float,
    provider: str,
    model: str,
    tokens: int | None = None,
    input_tokens: int | None = None,
    output_tokens: int | None = None,
    key_name: str | None = None,
    key_masked: str | None = None,
    error: str | None = None,
) -> None:
    """记录一次 LLM 调用（kind: chat / embedding）。

    - input_tokens / output_tokens 用于费用估算；仅传 tokens 的旧调用方按输入 token 兜底；
    - key_name 为环境变量名（如 DASHSCOPE_API_KEY），key_masked 为掩码后的 Key，绝不传明文。
    """
    if input_tokens is None and output_tokens is None and tokens is not None:
        input_tokens = tokens
    in_tok = int(input_tokens or 0)
    out_tok = int(output_tokens or 0)
    has_tokens = tokens is not None or input_tokens is not None or output_tokens is not None
    total_tok = int(tokens) if tokens is not None else in_tok + out_tok
    entry = {
        "ts": _now_iso(),
        "kind": kind,
        "ok": ok,
        "latency_ms": round(latency_ms, 1),
        "provider": provider,
        "model": model,
        "tokens": total_tok if has_tokens else None,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "key_name": key_name,
        "key_masked": key_masked,
        "error": _clip(error),
    }
    model_key = (kind, provider, model)
    with _lock:
        _llm["calls"] += 1
        if ok:
            _llm["success"] += 1
        else:
            _llm["failed"] += 1
        if total_tok:
            _llm["total_tokens"] += total_tok
        _llm["input_tokens"] += in_tok
        _llm["output_tokens"] += out_tok
        model_bucket = _llm["by_model"].setdefault(model_key, _new_bucket())
        _add_to_bucket(
            model_bucket, ok=ok, input_tokens=in_tok, output_tokens=out_tok, total_tokens=total_tok
        )
        if key_name or key_masked:
            key_id = (key_name or "", key_masked or "")
            key_bucket = _llm["by_key"].setdefault(
                key_id, {"providers": set(), "models": {}, **_new_bucket()}
            )
            key_bucket["providers"].add(provider)
            _add_to_bucket(
                key_bucket,
                ok=ok,
                input_tokens=in_tok,
                output_tokens=out_tok,
                total_tokens=total_tok,
            )
            sub_bucket = key_bucket["models"].setdefault(model_key, _new_bucket())
            _add_to_bucket(
                sub_bucket,
                ok=ok,
                input_tokens=in_tok,
                output_tokens=out_tok,
                total_tokens=total_tok,
            )
        _llm["latencies"].append(round(latency_ms, 1))
        _llm["recent"].appendleft(entry)


def record_milvus_search(
    *, ok: bool, latency_ms: float, hits: int = 0, error: str | None = None
) -> None:
    """记录一次 Milvus 向量检索。"""
    entry = {
        "ts": _now_iso(),
        "ok": ok,
        "latency_ms": round(latency_ms, 1),
        "hits": hits,
        "error": _clip(error),
    }
    with _lock:
        _milvus["searches"] += 1
        if ok:
            _milvus["total_hits"] += hits
        else:
            _milvus["failed"] += 1
        _milvus["latencies"].append(round(latency_ms, 1))
        _milvus["recent"].appendleft(entry)


def llm_stats() -> dict[str, Any]:
    with _lock:
        calls = _llm["calls"]
        success = _llm["success"]
        latencies = deque(_llm["latencies"])
        total_tokens = _llm["total_tokens"]
        input_tokens = _llm["input_tokens"]
        output_tokens = _llm["output_tokens"]
    return {
        "calls": calls,
        "success": success,
        "failed": calls - success,
        "success_rate": round(success / calls, 4) if calls else None,
        "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else None,
        "p95_latency_ms": _percentile(latencies, 0.95),
        "total_tokens": total_tokens,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
    }


def _unit_price_out(pricing: PricingTable, model: str) -> dict[str, float] | None:
    price = pricing.price_for(model)
    if price is None:
        return None
    return {
        "input_per_1k": float(price.input_per_1k),
        "output_per_1k": float(price.output_per_1k),
    }


def llm_usage(pricing: PricingTable | None = None) -> dict[str, Any]:
    """按模型与按 API Key 聚合用量并估算费用（pricing 缺省读取 config/llm_pricing.yaml）。"""
    table = pricing or load_pricing()
    with _lock:
        model_items = [(key, dict(bucket)) for key, bucket in _llm["by_model"].items()]
        key_items = [
            (
                key,
                {
                    "providers": sorted(value["providers"]),
                    "bucket": {field: value[field] for field in _BUCKET_FIELDS},
                    "models": [(mk, dict(mb)) for mk, mb in value["models"].items()],
                },
            )
            for key, value in _llm["by_key"].items()
        ]

    by_model: list[dict[str, Any]] = []
    total_cost = Decimal("0")
    unpriced: set[str] = set()
    for (kind, provider, model), bucket in model_items:
        price = table.price_for(model)
        if price is None:
            cost: Decimal | None = None
            unpriced.add(model)
        else:
            cost = price.estimate(bucket["input_tokens"], bucket["output_tokens"])
            total_cost += cost
        by_model.append(
            {
                "kind": kind,
                "provider": provider,
                "model": model,
                **{field: bucket[field] for field in _BUCKET_FIELDS},
                "unit_price": _unit_price_out(table, model),
                "cost": float(cost) if cost is not None else None,
                "priced": cost is not None,
            }
        )
    by_model.sort(key=lambda item: (-(item["cost"] or 0.0), -item["calls"], item["model"]))

    by_key: list[dict[str, Any]] = []
    for (key_name, key_masked), snapshot in key_items:
        bucket = snapshot["bucket"]
        key_cost = Decimal("0")
        key_priced = False
        key_unpriced: set[str] = set()
        models: list[str] = []
        for (_kind, _provider, model), sub in snapshot["models"]:
            if model not in models:
                models.append(model)
            price = table.price_for(model)
            if price is None:
                key_unpriced.add(model)
                continue
            key_priced = True
            key_cost += price.estimate(sub["input_tokens"], sub["output_tokens"])
        by_key.append(
            {
                "key_name": key_name or None,
                "key_masked": key_masked or None,
                "providers": snapshot["providers"],
                "models": models,
                **bucket,
                "cost": float(key_cost) if key_priced else None,
                "priced": key_priced and not key_unpriced,
                "unpriced_models": sorted(key_unpriced),
            }
        )
    by_key.sort(key=lambda item: (-(item["cost"] or 0.0), -item["calls"], item["key_name"] or ""))

    return {
        "currency": table.currency,
        "estimated": True,
        "total_cost": float(total_cost),
        "complete": not unpriced,
        "unpriced_models": sorted(unpriced),
        "by_model": by_model,
        "by_key": by_key,
    }


def llm_recent(limit: int = 20) -> list[dict[str, Any]]:
    with _lock:
        return list(_llm["recent"])[:limit]


def milvus_stats() -> dict[str, Any]:
    with _lock:
        searches = _milvus["searches"]
        failed = _milvus["failed"]
        latencies = deque(_milvus["latencies"])
        total_hits = _milvus["total_hits"]
    return {
        "searches": searches,
        "failed": failed,
        "success_rate": round((searches - failed) / searches, 4) if searches else None,
        "avg_latency_ms": round(sum(latencies) / len(latencies), 1) if latencies else None,
        "p95_latency_ms": _percentile(latencies, 0.95),
        "avg_hits": round(total_hits / (searches - failed), 2) if searches > failed else None,
    }


def milvus_recent(limit: int = 20) -> list[dict[str, Any]]:
    with _lock:
        return list(_milvus["recent"])[:limit]


def uptime_seconds() -> float:
    return round(time.time() - _started_at, 1)


def reset() -> None:
    """清空所有指标（仅测试使用）。"""
    with _lock:
        _llm.update(
            calls=0,
            success=0,
            failed=0,
            total_tokens=0,
            input_tokens=0,
            output_tokens=0,
            latencies=deque(maxlen=MAX_SAMPLES),
            recent=deque(maxlen=MAX_RECENT),
            by_model={},
            by_key={},
        )
        _milvus.update(
            searches=0,
            failed=0,
            total_hits=0,
            latencies=deque(maxlen=MAX_SAMPLES),
            recent=deque(maxlen=MAX_RECENT),
        )
