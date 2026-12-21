"""Embedding 提供方：DashScope 在线 / Hash 离线兜底。"""

from __future__ import annotations

import hashlib
import math

from finops.core.config import get_settings
from finops.integrations.llm.client import LLMClient

# 百炼 text-embedding-v3 单次请求最多 10 条文本（超过会返回 400 InvalidParameter）
BATCH_SIZE = 10


def _tokens(text: str) -> list[str]:
    cleaned = "".join(text.split())
    if len(cleaned) < 2:
        return [cleaned] if cleaned else []
    return [cleaned[index : index + 2] for index in range(len(cleaned) - 1)]


class HashEmbedder:
    """离线确定性向量：仅用于本地演示与测试，不具备真实语义能力。"""

    def __init__(self, dim: int | None = None) -> None:
        self.dim = dim or get_settings().embedding_dim

    async def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(text) for text in texts]

    def _embed_one(self, text: str) -> list[float]:
        vector = [0.0] * self.dim
        for token in _tokens(text):
            digest = hashlib.sha1(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self.dim
            vector[index] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class DashScopeEmbedder:
    def __init__(self, client: LLMClient | None = None) -> None:
        self.client = client or LLMClient()

    async def embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), BATCH_SIZE):
            vectors.extend(await self.client.embed(texts[start : start + BATCH_SIZE]))
        return vectors


def get_embedder() -> HashEmbedder | DashScopeEmbedder:
    if get_settings().dashscope_api_key:
        return DashScopeEmbedder()
    return HashEmbedder()
