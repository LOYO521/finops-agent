"""阿里云客户端纯函数测试：账单 Tag/产品名解析与 ECS 创建时间解析。"""

from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace

from finops.domain.shared.period import Period
from finops.infrastructure.gateway.aliyun.client import (
    AliyunCloudClient,
    _parse_creation_time,
    _parse_tags,
)


def test_parse_tags_empty() -> None:
    assert _parse_tags(None) == {}
    assert _parse_tags("") == {}
    assert _parse_tags("   ") == {}


def test_parse_tags_colon_and_comma() -> None:
    assert _parse_tags("department:data,env:prod") == {"department": "data", "env": "prod"}


def test_parse_tags_equals_and_semicolon() -> None:
    assert _parse_tags("department=data; env=prod") == {"department": "data", "env": "prod"}


def test_parse_tags_ignores_malformed() -> None:
    assert _parse_tags("no-separator, department:data") == {"department": "data"}


def test_parse_tags_bss_key_value_format() -> None:
    raw = "key:CostCenter value:3126;key:AppCode value:FDE"
    assert _parse_tags(raw) == {"CostCenter": "3126", "AppCode": "FDE"}


def test_parse_tags_bss_allows_colon_in_key_and_value() -> None:
    raw = "key:acs:cms:workspace value:agentcore-ws:prod"
    assert _parse_tags(raw) == {"acs:cms:workspace": "agentcore-ws:prod"}


def test_parse_tags_bss_keeps_spaces_in_value() -> None:
    raw = "key:AppName value:智能体 构建;key:CostCenter value:3126"
    assert _parse_tags(raw) == {"AppName": "智能体 构建", "CostCenter": "3126"}


def test_parse_creation_time_iso8601_utc() -> None:
    moment = _parse_creation_time("2026-12-01T10:20Z")
    assert moment is not None
    assert (moment.year, moment.month, moment.day) == (2026, 12, 1)
    assert (moment.hour, moment.minute) == (10, 20)
    assert moment.utcoffset() == timedelta(0)


def test_parse_creation_time_invalid_returns_none() -> None:
    assert _parse_creation_time(None) is None
    assert _parse_creation_time("") is None
    assert _parse_creation_time("  ") is None
    assert _parse_creation_time("not-a-time") is None


def test_query_instance_bill_reads_product_name(app_env, monkeypatch) -> None:
    item = SimpleNamespace(
        billing_date="2026-11-03",
        product_code="agentteams",
        product_name="智能体构建和治理平台 AgentCore",
        instance_id="inst-1",
        pretax_amount="1.20",
        currency="CNY",
        tag="team:core",
    )
    response = SimpleNamespace(
        body=SimpleNamespace(data=SimpleNamespace(items=[item], next_token=None))
    )

    class FakeBssClient:
        def describe_instance_bill(self, request: object) -> object:
            return response

    client = AliyunCloudClient()
    monkeypatch.setattr(client, "_bss_client", lambda: FakeBssClient())
    records = client.query_instance_bill(Period.parse("2026-11"))

    assert len(records) == 1
    assert records[0].product_code == "agentteams"
    assert records[0].product_name == "智能体构建和治理平台 AgentCore"
    assert records[0].tags == {"team": "core"}
    assert str(records[0].cost) == "1.20"


def test_query_instance_bill_parses_bss_tags(app_env, monkeypatch) -> None:
    item = SimpleNamespace(
        billing_date="2026-12-02",
        product_code="ecs",
        product_name="云服务器 ECS",
        instance_id="i-2vcerzwurqu57v0dunic",
        pretax_amount="99.00",
        currency="CNY",
        tag="key:CostCenter value:3126;key:AppCode value:FDE",
    )
    response = SimpleNamespace(
        body=SimpleNamespace(data=SimpleNamespace(items=[item], next_token=None))
    )

    class FakeBssClient:
        def describe_instance_bill(self, request: object) -> object:
            return response

    client = AliyunCloudClient()
    monkeypatch.setattr(client, "_bss_client", lambda: FakeBssClient())
    records = client.query_instance_bill(Period.parse("2026-12"))

    assert records[0].tags == {"CostCenter": "3126", "AppCode": "FDE"}
    assert records[0].instance_id == "i-2vcerzwurqu57v0dunic"
    assert str(records[0].cost) == "99.00"


def _install_bss(monkeypatch, client: AliyunCloudClient, items: list[SimpleNamespace]) -> None:
    response = SimpleNamespace(
        body=SimpleNamespace(data=SimpleNamespace(items=items, next_token=None))
    )

    class FakeBssClient:
        def describe_instance_bill(self, request: object) -> object:
            return response

    monkeypatch.setattr(client, "_bss_client", lambda: FakeBssClient())


def test_query_instance_bill_normalizes_charge_type(app_env, monkeypatch) -> None:
    items = [
        SimpleNamespace(
            billing_date="2026-11-01",
            product_code="ecs",
            product_name="云服务器 ECS",
            instance_id="i-prepaid",
            pretax_amount="10.00",
            currency="CNY",
            tag="",
            instance_charge_type="PrePaid",
            charge_type="PayAsYouGo",
        ),
        SimpleNamespace(
            billing_date="2026-11-01",
            product_code="ecs",
            product_name="云服务器 ECS",
            instance_id="i-spot",
            pretax_amount="2.00",
            currency="CNY",
            tag="",
            charge_type="Spot",
        ),
        SimpleNamespace(
            billing_date="2026-11-01",
            product_code="oss",
            product_name="对象存储 OSS",
            instance_id="oss-1",
            pretax_amount="1.00",
            currency="CNY",
            tag="",
        ),
    ]
    client = AliyunCloudClient()
    _install_bss(monkeypatch, client, items)
    records = {
        record.instance_id: record for record in client.query_instance_bill(Period.parse("2026-11"))
    }

    # instance_charge_type 优先于 charge_type；缺省回退按量付费
    assert records["i-prepaid"].charge_type == "prepaid"
    assert records["i-spot"].charge_type == "spot"
    assert records["oss-1"].charge_type == "postpaid"


def test_query_instance_bill_merges_charge_type_costs_and_tags(app_env, monkeypatch) -> None:
    items = [
        SimpleNamespace(
            billing_date="2026-11-02",
            product_code="ecs",
            product_name="",
            instance_id="i-merge",
            pretax_amount="1.25",
            currency="CNY",
            tag="env:prod",
            charge_type="PayAsYouGo",
        ),
        SimpleNamespace(
            billing_date="2026-11-02",
            product_code="ecs",
            product_name="云服务器 ECS",
            instance_id="i-merge",
            pretax_amount="2.75",
            currency="CNY",
            tag="key:AppCode value:FDE",
            instance_charge_type="Subscription",
        ),
        SimpleNamespace(
            billing_date="2026-11-02",
            product_code="ecs",
            product_name="云服务器 ECS",
            instance_id="i-spot",
            pretax_amount="5.00",
            currency="CNY",
            tag="",
            charge_type="Spot",
        ),
        SimpleNamespace(
            billing_date="2026-11-02",
            product_code="ecs",
            product_name="云服务器 ECS",
            instance_id="i-spot",
            pretax_amount="1.00",
            currency="CNY",
            tag="",
            charge_type="PayAsYouGo",
        ),
        SimpleNamespace(
            billing_date="2026-11-02",
            product_code="ecs",
            product_name="云服务器 ECS",
            instance_id="i-upgrade",
            pretax_amount="3.00",
            currency="CNY",
            tag="",
            charge_type="PayAsYouGo",
        ),
        SimpleNamespace(
            billing_date="2026-11-02",
            product_code="ecs",
            product_name="云服务器 ECS",
            instance_id="i-upgrade",
            pretax_amount="4.00",
            currency="CNY",
            tag="",
            instance_charge_type="Spot",
        ),
    ]
    client = AliyunCloudClient()
    _install_bss(monkeypatch, client, items)
    records = {
        record.instance_id: record for record in client.query_instance_bill(Period.parse("2026-11"))
    }

    merged = records["i-merge"]
    assert merged.cost == Decimal("4.00")
    assert merged.charge_type == "prepaid"  # postpaid 可被非按量覆盖
    assert merged.tags == {"env": "prod", "AppCode": "FDE"}
    assert merged.product_name == "云服务器 ECS"

    spot = records["i-spot"]
    assert spot.cost == Decimal("6.00")
    assert spot.charge_type == "spot"  # 已有非 postpaid 不被后续按量覆盖

    upgraded = records["i-upgrade"]
    assert upgraded.cost == Decimal("7.00")
    assert upgraded.charge_type == "spot"
