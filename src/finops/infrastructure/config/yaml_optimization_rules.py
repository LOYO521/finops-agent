"""YAML 优化规则来源：读取 settings.idle_rules_path 的 optimization_rules。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

import yaml  # type: ignore[import-untyped]

from finops.core.config import get_settings
from finops.domain.analysis.ports import OptimizationRulesProviderPort


class YamlOptimizationRuleProvider(OptimizationRulesProviderPort):
    """按 settings 路径加载 config/idle_rules.yaml 的 optimization_rules 列表。"""

    def load(self) -> Sequence[Mapping[str, Any]]:
        path = get_settings().idle_rules_path
        if not path.is_file():
            return []
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        rules = data.get("optimization_rules") or []
        return [dict(item) for item in rules if isinstance(item, Mapping)]
