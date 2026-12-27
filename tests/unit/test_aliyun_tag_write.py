"""阿里云写云打标单测：指数退避重试、QPS≤5 限流与凭证/资源类型校验（全 fake，不访问网络）。"""

from __future__ import annotations

from typing import Any

import pytest

from finops.core.config import get_settings
from finops.db.sqlite import session as db_session
from finops.infrastructure.gateway.aliyun import client as client_mod
from finops.infrastructure.gateway.aliyun.client import AliyunClientError, AliyunCloudClient


class FakeClock:
    """可控单调时钟：记录 sleep 调用并推进时间。"""

    def __init__(self, now: float = 100.0) -> None:
        self.now = now
        self.sleeps: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(round(seconds, 6))
        self.now += seconds


class FakeEcsClient:
    """假 ECS SDK 客户端：前 failures 次调用抛错，之后成功并保留请求对象。"""

    def __init__(self, failures: int = 0, error: str = "Throttling") -> None:
        self.failures = failures
        self.error = error
        self.tag_calls = 0
        self.untag_calls = 0
        self.tag_requests: list[Any] = []
        self.untag_requests: list[Any] = []

    def tag_resources(self, request: Any) -> str:
        self.tag_calls += 1
        self.tag_requests.append(request)
        if self.tag_calls <= self.failures:
            raise RuntimeError(self.error)
        return "ok"

    def untag_resources(self, request: Any) -> str:
        self.untag_calls += 1
        self.untag_requests.append(request)
        if self.untag_calls <= self.failures:
            raise RuntimeError(self.error)
        return "ok"


def _setup_client(
    monkeypatch: pytest.MonkeyPatch,
    fake: FakeEcsClient,
    clock: FakeClock | None = None,
) -> tuple[AliyunCloudClient, FakeClock]:
    active_clock = clock or FakeClock()
    monkeypatch.setattr(client_mod, "time", active_clock)
    monkeypatch.setattr(client_mod, "_last_tag_write_at", 0.0)
    monkeypatch.setattr(AliyunCloudClient, "_ecs_client", lambda self, region: fake)
    return AliyunCloudClient(), active_clock


def test_tag_resources_retries_with_exponential_backoff(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeEcsClient(failures=2)
    client, clock = _setup_client(monkeypatch, fake)
    throttle_times: list[float] = []
    original_throttle = client_mod._throttle_tag_write

    def spy_throttle() -> None:
        throttle_times.append(clock.now)
        original_throttle()

    monkeypatch.setattr(client_mod, "_throttle_tag_write", spy_throttle)

    client.tag_resources("cn-hangzhou", "ecs", ["i-1", "i-2"], {"BU": "CD"})

    assert fake.tag_calls == 3
    assert len(throttle_times) == 3
    assert clock.sleeps == pytest.approx([0.2, 0.4])
    assert fake.tag_requests[0].to_map() == {
        "RegionId": "cn-hangzhou",
        "ResourceId": ["i-1", "i-2"],
        "ResourceType": "instance",
        "Tag": [{"Key": "BU", "Value": "CD"}],
    }


def test_tag_resources_exhausts_retries_and_raises(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeEcsClient(failures=99, error="Forbidden.RAM: no permission")
    client, clock = _setup_client(monkeypatch, fake)

    with pytest.raises(AliyunClientError) as excinfo:
        client.tag_resources("cn-hangzhou", "ecs", ["i-1"], {"BU": "CD"})

    message = str(excinfo.value)
    assert "TagResources" in message
    assert "Forbidden.RAM" in message
    assert fake.tag_calls == 3
    assert clock.sleeps == pytest.approx([0.2, 0.4])


def test_untag_resources_retries_and_maps_request(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeEcsClient(failures=1)
    client, clock = _setup_client(monkeypatch, fake)

    client.untag_resources("cn-beijing", "ecs", ["i-1"], ["owner"])

    assert fake.untag_calls == 2
    assert clock.sleeps == pytest.approx([0.2])
    assert fake.untag_requests[0].to_map() == {
        "RegionId": "cn-beijing",
        "ResourceId": ["i-1"],
        "ResourceType": "instance",
        "TagKey": ["owner"],
    }


def test_untag_resources_exhausts_retries_and_raises(
    app_env, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = FakeEcsClient(failures=99, error="Forbidden.RAM")
    client, clock = _setup_client(monkeypatch, fake)

    with pytest.raises(AliyunClientError) as excinfo:
        client.untag_resources("cn-beijing", "ecs", ["i-1"], ["owner"])

    assert "UntagResources" in str(excinfo.value)
    assert fake.untag_calls == 3
    assert clock.sleeps == pytest.approx([0.2, 0.4])


def test_throttle_tag_write_enforces_qps_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = FakeClock(100.0)
    monkeypatch.setattr(client_mod, "time", clock)
    monkeypatch.setattr(client_mod, "_last_tag_write_at", 0.0)

    client_mod._throttle_tag_write()
    assert clock.sleeps == []
    assert client_mod._last_tag_write_at == pytest.approx(100.0)

    clock.now = 100.05
    client_mod._throttle_tag_write()
    assert clock.sleeps == [pytest.approx(0.15)]
    assert clock.now == pytest.approx(100.2)
    assert client_mod._last_tag_write_at == pytest.approx(100.2)

    clock.now = 101.5
    client_mod._throttle_tag_write()
    assert len(clock.sleeps) == 1
    assert client_mod._last_tag_write_at == pytest.approx(101.5)


@pytest.mark.parametrize("resource_type", ["oss", "rds", "slb"])
def test_tag_write_rejects_unsupported_resource_type(
    app_env, resource_type: str
) -> None:
    client = AliyunCloudClient()
    with pytest.raises(AliyunClientError) as excinfo:
        client.tag_resources("cn-hangzhou", resource_type, ["r-1"], {"BU": "CD"})
    assert "暂不支持资源类型" in str(excinfo.value)
    with pytest.raises(AliyunClientError) as excinfo:
        client.untag_resources("cn-hangzhou", resource_type, ["r-1"], ["BU"])
    assert "暂不支持资源类型" in str(excinfo.value)


def test_tag_write_requires_credentials(app_env, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALIBABA_CLOUD_ACCESS_KEY_ID", "")
    monkeypatch.setenv("ALIBABA_CLOUD_ACCESS_KEY_SECRET", "")
    get_settings.cache_clear()
    db_session.reset_state()
    client = AliyunCloudClient()

    with pytest.raises(AliyunClientError) as excinfo:
        client._require_credentials()
    assert "未配置 ALIBABA_CLOUD_ACCESS_KEY_ID" in str(excinfo.value)

    with pytest.raises(AliyunClientError) as excinfo:
        client.tag_resources("cn-hangzhou", "ecs", ["i-1"], {"BU": "CD"})
    assert "未配置 ALIBABA_CLOUD_ACCESS_KEY_ID" in str(excinfo.value)

    with pytest.raises(AliyunClientError) as excinfo:
        client.untag_resources("cn-hangzhou", "ecs", ["i-1"], ["BU"])
    assert "未配置 ALIBABA_CLOUD_ACCESS_KEY_ID" in str(excinfo.value)
