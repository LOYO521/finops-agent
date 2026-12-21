"""图谱实体识别：资源 ID / 成本中心 / 账期 / 未打标 / 标签键值。"""

import pytest

from finops.rag.graph_retriever import extract_entities

RESOURCE_ID = "i-2vcerzwurqu57v0dunic"


class TestResourceId:
    def test_extracts_resource_id(self):
        assert extract_entities(f"资源 {RESOURCE_ID} 花了多少钱")["resource_id"] == RESOURCE_ID

    def test_no_resource_id_when_absent(self):
        assert "resource_id" not in extract_entities("ECS 怎么计费")


class TestCostCenter:
    @pytest.mark.parametrize("query", ["成本中心 3126 分到了哪些资源", "成本中心: 3126 的账单"])
    def test_extracts_cost_center(self, query):
        assert extract_entities(query)["cost_center"] == "3126"


class TestPeriod:
    @pytest.mark.parametrize(
        "query,expected",
        [
            ("2026-12 账期各产品成本", "2026-12"),
            ("2026年12月成本", "2026-12"),
            ("2026/1 账单", "2026-01"),
        ],
    )
    def test_extracts_period(self, query, expected):
        assert extract_entities(query)["period"] == expected


class TestUntaggedIntent:
    @pytest.mark.parametrize(
        "query",
        ["哪些资源还没有打标签", "列出未打标的资源", "无标签的实例有哪些"],
    )
    def test_detects_untagged_intent(self, query):
        assert extract_entities(query).get("untagged") is True


class TestTagKeyValue:
    @pytest.mark.parametrize(
        "query",
        [
            "AppCode 是 FDE 的标签是哪几个资源的",
            "AppCode=FDE 的资源",
            "AppCode 为 FDE 有哪些",
        ],
    )
    def test_extracts_tag_key_value(self, query):
        e = extract_entities(query)
        assert (e.get("tag_key"), e.get("tag_value")) == ("AppCode", "FDE")


def test_combined_entities():
    e = extract_entities(f"2026-12 账期成本中心 3126 下资源 {RESOURCE_ID} 的成本")
    assert e["period"] == "2026-12"
    assert e["cost_center"] == "3126"
    assert e["resource_id"] == RESOURCE_ID
