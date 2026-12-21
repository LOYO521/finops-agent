"""YAML 闲置规则来源：读取 settings.idle_rules_path，实现 IdleRulesProviderPort。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import yaml

from finops.core.config import get_settings
from finops.domain.resource.ports import IdleRulesProviderPort


class YamlIdleRuleProvider(IdleRulesProviderPort):
    """按 settings 路径加载 config/idle_rules.yaml 的 rules 列表。"""

    def load(self) -> Sequence[Mapping[str, Any]]:
        path = get_settings().idle_rules_path
        if not path.is_file():
            return []
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        return list(data.get("rules") or [])
