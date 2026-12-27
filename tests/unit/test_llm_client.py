"""LLM 客户端提供商切换（DashScope 百炼 / DeepSeek 国内版）与 Embedding 约束。"""

from __future__ import annotations

import pytest

from finops.core.config import DASHSCOPE_BASE_URL, DEEPSEEK_BASE_URL, Settings
from finops.integrations.llm.client import LLMClient, LLMError


def _settings(**overrides: object) -> Settings:
    base: dict[str, object] = {
        "llm_provider": "dashscope",
        "dashscope_api_key": "",
        "llm_model": "qwen-plus",
        "deepseek_api_key": "",
        "deepseek_model": "deepseek-chat",
        "embedding_model": "text-embedding-v3",
    }
    base.update(overrides)
    return Settings(_env_file=None, **base)  # type: ignore[arg-type]


def test_dashscope_is_default_provider() -> None:
    settings = _settings(dashscope_api_key="sk-bailian")
    client = LLMClient(settings)
    assert client.configured
    assert settings.chat_base_url == DASHSCOPE_BASE_URL
    assert settings.chat_model == "qwen-plus"
    assert client._headers()["Authorization"] == "Bearer sk-bailian"


def test_deepseek_provider_switches_endpoint_key_and_model() -> None:
    settings = _settings(llm_provider="DeepSeek", deepseek_api_key="sk-deepseek")
    client = LLMClient(settings)
    assert settings.llm_provider == "deepseek"  # 大小写归一
    assert client.configured
    assert settings.chat_base_url == DEEPSEEK_BASE_URL
    assert settings.chat_model == "deepseek-chat"
    assert client._headers()["Authorization"] == "Bearer sk-deepseek"


def test_deepseek_does_not_fall_back_to_dashscope_key() -> None:
    client = LLMClient(_settings(llm_provider="deepseek", dashscope_api_key="sk-bailian"))
    assert not client.configured
    with pytest.raises(LLMError, match="DEEPSEEK_API_KEY"):
        client._headers()


def test_unknown_provider_rejected() -> None:
    with pytest.raises(ValueError, match="LLM_PROVIDER"):
        _settings(llm_provider="openai")


async def test_embed_requires_dashscope_key_even_on_deepseek() -> None:
    client = LLMClient(_settings(llm_provider="deepseek", deepseek_api_key="sk-deepseek"))
    with pytest.raises(LLMError, match="DASHSCOPE_API_KEY"):
        await client.embed(["成本优化"])


def test_health_reports_llm_configured_for_deepseek(app_env, monkeypatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "deepseek")
    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-deepseek")
    from finops.core.config import get_settings

    get_settings.cache_clear()
    assert bool(get_settings().chat_api_key)


def test_mask_secret_keeps_edges_and_hides_middle() -> None:
    from finops.core.security import mask_secret

    assert mask_secret("") == ""
    assert mask_secret(None) == ""
    assert mask_secret("sk-short") == "***"
    masked = mask_secret("sk-1234567890abcdef")
    assert masked == "sk-1234…cdef"
    assert "567890" not in masked


def test_llm_client_key_info_names_and_mask() -> None:
    settings = _settings(llm_provider="deepseek", deepseek_api_key="sk-deepseek-1234567890")
    client = LLMClient(settings)
    key_name, key_masked = client._key_info("chat")
    assert key_name == "DEEPSEEK_API_KEY"
    assert key_masked == "sk-deep…7890"
    key_name, key_masked = client._key_info("embedding")
    assert key_name == "DASHSCOPE_API_KEY"
    assert key_masked is None  # 未配置百炼 Key
