"""YAML 标签策略来源：读取 settings.tag_policy_path，实现 TagPolicyProviderPort。"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import yaml

from finops.core.config import get_settings
from finops.domain.resource.ports import TagPolicyProviderPort


class YamlTagPolicyProvider(TagPolicyProviderPort):
    """按 settings 路径加载 config/tag_policy.yaml 的 required 段。"""

    def load(self) -> Mapping[str, Any]:
        path = get_settings().tag_policy_path
        if not path.is_file():
            return {}
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return dict(data)


__all__ = ["YamlTagPolicyProvider"]
