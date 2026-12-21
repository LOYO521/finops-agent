"""LLM 与 Embedding 客户端（OpenAI 兼容协议：DashScope 百炼 / DeepSeek 国内版）。

- 对话（complete）：按 `LLM_PROVIDER` 选择百炼或 DeepSeek，Key/BaseURL/模型随提供商切换；
- 向量（embed）：仅百炼提供 embedding 接口，恒用 `DASHSCOPE_API_KEY`；
  选择 DeepSeek 且未配置百炼 Key 时，RAG 自动降级为 HashEmbedder（见 rag/embedder.py）。
"""

from __future__ import annotations

import logging
import time

import httpx

from finops.core import observability
from finops.core.config import DASHSCOPE_BASE_URL, Settings, get_settings
from finops.core.security import mask_secret

logger = logging.getLogger(__name__)

# 兼容旧导入路径（常量已上移到 core.config，与 chat_base_url 共用同一来源）
__all__ = ["DASHSCOPE_BASE_URL", "LLMClient", "LLMError", "get_llm"]


class LLMError(RuntimeError):
    """LLM / Embedding 调用失败。"""


class LLMClient:
    def __init__(self, settings: Settings | None = None, timeout: float = 60.0) -> None:
        self.settings = settings or get_settings()
        self.timeout = timeout

    @property
    def provider(self) -> str:
        return self.settings.llm_provider

    @property
    def configured(self) -> bool:
        """当前提供商是否已配置对话 Key。"""
        return bool(self.settings.chat_api_key)

    def _headers(self) -> dict[str, str]:
        if not self.configured:
            key_name = "DEEPSEEK_API_KEY" if self.provider == "deepseek" else "DASHSCOPE_API_KEY"
            raise LLMError(f"{key_name} 未配置（当前 LLM_PROVIDER={self.provider}）")
        return {
            "Authorization": f"Bearer {self.settings.chat_api_key}",
            "Content-Type": "application/json",
        }

    def _embed_headers(self) -> dict[str, str]:
        if not self.settings.dashscope_api_key:
            raise LLMError(
                "Embedding 需要 DASHSCOPE_API_KEY（阿里云百炼）；DeepSeek 不提供 embedding 接口"
            )
        return {
            "Authorization": f"Bearer {self.settings.dashscope_api_key}",
            "Content-Type": "application/json",
        }

    def _key_info(self, kind: str) -> tuple[str, str | None]:
        """返回 (Key 环境变量名, 掩码 Key)；掩码只保留首尾少量字符，不入指标明文。"""
        if kind == "embedding":
            key_name = "DASHSCOPE_API_KEY"
            raw = self.settings.dashscope_api_key
        else:
            key_name = "DEEPSEEK_API_KEY" if self.provider == "deepseek" else "DASHSCOPE_API_KEY"
            raw = self.settings.chat_api_key
        return key_name, mask_secret(raw) or None

    def _record(
        self,
        *,
        kind: str,
        started: float,
        ok: bool,
        tokens: int | None = None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        error: str | None = None,
    ) -> None:
        """写入进程级观测指标（不泄露 Key 与请求内容）。"""
        model = self.settings.embedding_model if kind == "embedding" else self.settings.chat_model
        key_name, key_masked = self._key_info(kind)
        observability.record_llm_call(
            kind=kind,
            ok=ok,
            latency_ms=(time.perf_counter() - started) * 1000,
            provider=self.provider if kind == "chat" else "dashscope",
            model=model,
            tokens=tokens,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            key_name=key_name,
            key_masked=key_masked,
            error=error,
        )

    async def complete(self, system: str, user: str, temperature: float = 0.2) -> str:
        payload = {
            "model": self.settings.chat_model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "temperature": temperature,
        }
        started = time.perf_counter()
        async with httpx.AsyncClient(
            base_url=self.settings.chat_base_url, timeout=self.timeout
        ) as client:
            try:
                response = await client.post(
                    "/chat/completions", json=payload, headers=self._headers()
                )
                response.raise_for_status()
            except LLMError as exc:
                self._record(kind="chat", started=started, ok=False, error=str(exc))
                raise
            except httpx.HTTPError as exc:
                error = f"LLM 调用失败: {exc}"
                self._record(kind="chat", started=started, ok=False, error=error)
                raise LLMError(error) from exc
        try:
            body = response.json()
            content = body["choices"][0]["message"]["content"]
        except (KeyError, IndexError, ValueError) as exc:
            self._record(kind="chat", started=started, ok=False, error="LLM 响应格式异常")
            raise LLMError("LLM 响应格式异常") from exc
        usage = body.get("usage") or {}
        input_tokens = usage.get("prompt_tokens")
        output_tokens = usage.get("completion_tokens")
        total_tokens = usage.get("total_tokens")
        if total_tokens is None and (input_tokens is not None or output_tokens is not None):
            total_tokens = int(input_tokens or 0) + int(output_tokens or 0)
        self._record(
            kind="chat",
            started=started,
            ok=True,
            tokens=total_tokens,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
        )
        return content

    async def embed(self, texts: list[str]) -> list[list[float]]:
        payload = {
            "model": self.settings.embedding_model,
            "input": texts,
            "dimensions": self.settings.embedding_dim,
            "encoding_format": "float",
        }
        started = time.perf_counter()
        async with httpx.AsyncClient(base_url=DASHSCOPE_BASE_URL, timeout=self.timeout) as client:
            try:
                response = await client.post(
                    "/embeddings", json=payload, headers=self._embed_headers()
                )
                response.raise_for_status()
            except LLMError as exc:
                self._record(kind="embedding", started=started, ok=False, error=str(exc))
                raise
            except httpx.HTTPError as exc:
                error = f"Embedding 调用失败: {exc}"
                self._record(kind="embedding", started=started, ok=False, error=error)
                raise LLMError(error) from exc
        try:
            body = response.json()
            vectors = [item["embedding"] for item in body["data"]]
        except (KeyError, TypeError, ValueError) as exc:
            self._record(
                kind="embedding", started=started, ok=False, error="Embedding 响应格式异常"
            )
            raise LLMError("Embedding 响应格式异常") from exc
        usage = body.get("usage") or {}
        total_tokens = usage.get("total_tokens")
        self._record(
            kind="embedding",
            started=started,
            ok=True,
            tokens=total_tokens,
            input_tokens=total_tokens,
            output_tokens=0 if total_tokens is not None else None,
        )
        return vectors


def get_llm() -> LLMClient:
    return LLMClient()
