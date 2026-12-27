"""官方产品分类目录单测：分类集合、code 映射、名称兜底与未知兜底。"""

from __future__ import annotations

import pytest

from finops.domain.billing.product_categories import (
    OTHER_CATEGORY,
    PRODUCT_CATEGORIES,
    PRODUCT_CATEGORY_BY_CODE,
    PRODUCT_CATEGORY_BY_NAME,
    product_category,
)
from finops.domain.billing.product_names import PRODUCT_NAME_BY_CODE


class TestCatalog:
    def test_official_first_level_categories(self) -> None:
        assert len(PRODUCT_CATEGORIES) == 17
        assert PRODUCT_CATEGORIES[0] == "人工智能与机器学习"
        assert "计算" in PRODUCT_CATEGORIES
        assert "迁移与运维管理" in PRODUCT_CATEGORIES
        assert OTHER_CATEGORY not in PRODUCT_CATEGORIES

    def test_all_mapped_categories_are_official(self) -> None:
        assert set(PRODUCT_CATEGORY_BY_CODE.values()) <= set(PRODUCT_CATEGORIES)
        assert set(PRODUCT_CATEGORY_BY_NAME.values()) <= set(PRODUCT_CATEGORIES)

    def test_covers_all_display_name_codes(self) -> None:
        assert set(PRODUCT_NAME_BY_CODE) <= set(PRODUCT_CATEGORY_BY_CODE)

    def test_code_keys_are_lowercase(self) -> None:
        assert all(key == key.lower() for key in PRODUCT_CATEGORY_BY_CODE)


class TestProductCategory:
    @pytest.mark.parametrize(
        ("code", "expected"),
        [
            ("ecs", "计算"),
            ("fc", "计算"),
            ("oss", "存储"),
            ("sls", "存储"),
            ("rds", "数据库"),
            ("slb", "网络与CDN"),
            ("eip", "网络与CDN"),
            ("dtp", "网络与CDN"),
            ("domain", "域名与网站"),
            ("sfm", "人工智能与机器学习"),
            ("bailian", "人工智能与机器学习"),
            ("agentteams", "人工智能与机器学习"),
            ("agentcore", "人工智能与机器学习"),
            ("lingma", "开发工具"),
            ("mns", "中间件"),
            ("xtrace", "中间件"),
            ("prometheus", "中间件"),
            ("arms", "中间件"),
            ("cms", "迁移与运维管理"),
        ],
    )
    def test_known_codes(self, code: str, expected: str) -> None:
        assert product_category(code) == expected

    def test_code_lookup_is_case_insensitive(self) -> None:
        assert product_category(" Internetbank ") == "企业服务与云通信"

    def test_name_fallback_for_unknown_code(self) -> None:
        assert product_category("unknown-x", "对象存储") == "存储"
        assert product_category("", "云服务器 ECS") == "计算"

    def test_unknown_product_falls_back_to_other(self) -> None:
        assert product_category("brand-new-product") == OTHER_CATEGORY
        assert product_category("brand-new-product", "未知产品名") == OTHER_CATEGORY
        assert product_category("", "") == OTHER_CATEGORY
        assert product_category("", None) == OTHER_CATEGORY
