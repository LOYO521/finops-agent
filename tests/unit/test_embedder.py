"""Embedding 分批单测：DashScope text-embedding-v3 单次最多 10 条。"""

from __future__ import annotations

from finops.rag import embedder


class _RecordingClient:
    def __init__(self) -> None:
        self.batches: list[list[str]] = []

    async def embed(self, texts: list[str]) -> list[list[float]]:
        self.batches.append(list(texts))
        return [[float(index)] for index, _ in enumerate(texts)]


async def test_dashscope_embedder_batches_at_most_ten() -> None:
    client = _RecordingClient()
    model = embedder.DashScopeEmbedder(client=client)
    vectors = await model.embed([f"text-{index}" for index in range(23)])

    assert [len(batch) for batch in client.batches] == [10, 10, 3]
    assert len(vectors) == 23
    assert client.batches[0][0] == "text-0"
    assert client.batches[-1][-1] == "text-22"


async def test_dashscope_embedder_single_short_batch() -> None:
    client = _RecordingClient()
    model = embedder.DashScopeEmbedder(client=client)
    vectors = await model.embed(["only-one"])

    assert [len(batch) for batch in client.batches] == [1]
    assert vectors == [[0.0]]


async def test_hash_embedder_is_deterministic_and_normalized() -> None:
    model = embedder.HashEmbedder(dim=1024)
    first, second = await model.embed(["标签分账", "标签分账"])
    other = (await model.embed(["闲置资源治理"]))[0]

    assert len(first) == 1024
    assert first == second
    assert first != other
    assert abs(sum(value * value for value in first) ** 0.5 - 1.0) < 1e-9
    empty = (await model.embed([""]))[0]
    assert len(empty) == 1024
    assert all(value == 0.0 for value in empty)


async def test_get_embedder_falls_back_to_hash_without_key(app_env) -> None:
    model = embedder.get_embedder()
    assert isinstance(model, embedder.HashEmbedder)
    assert model.dim == 1024


async def test_get_embedder_uses_dashscope_when_key_present(app_env, monkeypatch) -> None:
    from finops.core.config import get_settings

    monkeypatch.setenv("DASHSCOPE_API_KEY", "test-dummy-key")
    get_settings.cache_clear()
    model = embedder.get_embedder()
    assert isinstance(model, embedder.DashScopeEmbedder)
