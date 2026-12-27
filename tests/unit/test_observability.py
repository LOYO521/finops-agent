"""进程级观测指标（LLM / Milvus 埋点）与 LLM 消费估算的统计逻辑。"""

from __future__ import annotations

from decimal import Decimal

import pytest

from finops.core import observability
from finops.core.llm_pricing import ModelPrice, PricingTable, load_pricing

_PRICING = PricingTable(
    currency="CNY",
    models={
        "qwen-plus": ModelPrice(Decimal("0.0008"), Decimal("0.002")),
        "text-embedding-v3": ModelPrice(Decimal("0.0005"), Decimal("0")),
    },
)


def setup_function() -> None:
    observability.reset()


def test_llm_stats_after_mixed_calls() -> None:
    observability.record_llm_call(
        kind="chat", ok=True, latency_ms=120.0, provider="dashscope", model="qwen-plus", tokens=42
    )
    observability.record_llm_call(
        kind="embedding", ok=True, latency_ms=80.0, provider="dashscope", model="text-embedding-v3"
    )
    observability.record_llm_call(
        kind="chat",
        ok=False,
        latency_ms=40.0,
        provider="dashscope",
        model="qwen-plus",
        error="boom",
    )

    stats = observability.llm_stats()
    assert stats["calls"] == 3
    assert stats["success"] == 2
    assert stats["failed"] == 1
    assert stats["total_tokens"] == 42
    assert stats["avg_latency_ms"] == 80.0
    assert stats["success_rate"] == round(2 / 3, 4)

    recent = observability.llm_recent()
    assert recent[0]["ok"] is False  # 最新在前
    assert recent[0]["error"] == "boom"


def test_llm_stats_empty() -> None:
    stats = observability.llm_stats()
    assert stats["calls"] == 0
    assert stats["success_rate"] is None
    assert stats["avg_latency_ms"] is None


def test_milvus_stats_and_recent() -> None:
    observability.record_milvus_search(ok=True, latency_ms=12.0, hits=2)
    observability.record_milvus_search(
        ok=False, latency_ms=500.0, error="MilvusUnavailable: timeout"
    )

    stats = observability.milvus_stats()
    assert stats["searches"] == 2
    assert stats["failed"] == 1
    assert stats["avg_hits"] == 2.0

    recent = observability.milvus_recent()
    assert recent[0]["ok"] is False
    assert "MilvusUnavailable" in recent[0]["error"]


def test_error_text_is_clipped() -> None:
    observability.record_milvus_search(ok=False, latency_ms=1.0, error="x" * 500)
    assert len(observability.milvus_recent()[0]["error"]) == 201  # 200 + 省略号


def test_uptime_positive() -> None:
    assert observability.uptime_seconds() >= 0


def test_llm_usage_estimates_cost_by_model_and_key() -> None:
    observability.record_llm_call(
        kind="chat",
        ok=True,
        latency_ms=100.0,
        provider="dashscope",
        model="qwen-plus",
        tokens=1500,
        input_tokens=1000,
        output_tokens=500,
        key_name="DASHSCOPE_API_KEY",
        key_masked="sk-1234…abcd",
    )
    observability.record_llm_call(
        kind="embedding",
        ok=True,
        latency_ms=50.0,
        provider="dashscope",
        model="text-embedding-v3",
        tokens=2000,
        input_tokens=2000,
        output_tokens=0,
        key_name="DASHSCOPE_API_KEY",
        key_masked="sk-1234…abcd",
    )

    stats = observability.llm_stats()
    assert stats["input_tokens"] == 3000
    assert stats["output_tokens"] == 500

    usage = observability.llm_usage(_PRICING)
    assert usage["currency"] == "CNY"
    assert usage["estimated"] is True
    assert usage["complete"] is True
    assert usage["unpriced_models"] == []
    # qwen-plus: 1000/1000*0.0008 + 500/1000*0.002 = 0.0018；embedding: 2000/1000*0.0005 = 0.001
    assert usage["total_cost"] == pytest.approx(0.0028)

    models = {item["model"]: item for item in usage["by_model"]}
    assert models["qwen-plus"]["cost"] == pytest.approx(0.0018)
    assert models["qwen-plus"]["priced"] is True
    assert models["qwen-plus"]["input_tokens"] == 1000
    assert models["qwen-plus"]["output_tokens"] == 500
    assert models["text-embedding-v3"]["cost"] == pytest.approx(0.001)
    # 费用降序
    assert usage["by_model"][0]["model"] == "qwen-plus"

    keys = usage["by_key"]
    assert len(keys) == 1
    assert keys[0]["key_name"] == "DASHSCOPE_API_KEY"
    assert keys[0]["key_masked"] == "sk-1234…abcd"
    assert keys[0]["calls"] == 2
    assert keys[0]["cost"] == pytest.approx(0.0028)
    assert keys[0]["priced"] is True
    assert keys[0]["unpriced_models"] == []
    assert set(keys[0]["models"]) == {"qwen-plus", "text-embedding-v3"}

    recent = observability.llm_recent()
    assert recent[0]["key_masked"] == "sk-1234…abcd"
    assert recent[0]["input_tokens"] == 2000


def test_llm_usage_marks_unpriced_models() -> None:
    observability.record_llm_call(
        kind="chat",
        ok=True,
        latency_ms=10.0,
        provider="deepseek",
        model="deepseek-v4-pro",
        tokens=900,
        input_tokens=600,
        output_tokens=300,
        key_name="DEEPSEEK_API_KEY",
        key_masked="sk-xxx…yyyy",
    )
    observability.record_llm_call(
        kind="chat",
        ok=True,
        latency_ms=10.0,
        provider="dashscope",
        model="qwen-plus",
        tokens=1500,
        input_tokens=1000,
        output_tokens=500,
        key_name="DASHSCOPE_API_KEY",
        key_masked="sk-aaa…bbbb",
    )

    usage = observability.llm_usage(_PRICING)
    assert usage["complete"] is False
    assert usage["unpriced_models"] == ["deepseek-v4-pro"]
    assert usage["total_cost"] == pytest.approx(0.0018)

    models = {item["model"]: item for item in usage["by_model"]}
    assert models["deepseek-v4-pro"]["cost"] is None
    assert models["deepseek-v4-pro"]["priced"] is False
    assert models["deepseek-v4-pro"]["unit_price"] is None

    keys = {item["key_name"]: item for item in usage["by_key"]}
    assert keys["DEEPSEEK_API_KEY"]["cost"] is None
    assert keys["DEEPSEEK_API_KEY"]["priced"] is False
    assert keys["DEEPSEEK_API_KEY"]["unpriced_models"] == ["deepseek-v4-pro"]
    assert keys["DASHSCOPE_API_KEY"]["cost"] == pytest.approx(0.0018)
    assert keys["DASHSCOPE_API_KEY"]["priced"] is True


def test_llm_usage_empty_and_legacy_tokens_fallback() -> None:
    usage = observability.llm_usage(_PRICING)
    assert usage["total_cost"] == 0.0
    assert usage["complete"] is True
    assert usage["by_model"] == []
    assert usage["by_key"] == []

    # 旧调用方只传 tokens：按输入 token 兜底计入费用
    observability.record_llm_call(
        kind="chat", ok=True, latency_ms=5.0, provider="dashscope", model="qwen-plus", tokens=1000
    )
    usage = observability.llm_usage(_PRICING)
    assert usage["by_model"][0]["input_tokens"] == 1000
    assert usage["total_cost"] == pytest.approx(0.0008)
    assert usage["by_key"] == []  # 未提供 Key 信息时不入 by_key


def test_load_pricing_reads_repo_yaml() -> None:
    pricing = load_pricing()
    assert pricing.currency == "CNY"
    price = pricing.price_for("qwen-plus")
    assert price is not None
    assert price.estimate(1000, 0) == Decimal("0.0008")
    assert pricing.estimate("not-a-model", 1000, 1000) is None
