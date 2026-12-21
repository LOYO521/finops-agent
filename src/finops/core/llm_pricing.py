"""LLM 调用费用估算：读取 config/llm_pricing.yaml 的单价表（元 / 千 tokens）。

费用为进程内估算值，实际扣费以云厂商账单为准；未列入单价表的模型只统计 tokens、不做估算。
每次调用时加载，修改配置后无需重启。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from typing import Any

import yaml

from finops.core.config import get_settings

_COST_QUANT = Decimal("0.000001")
_THOUSAND = Decimal(1000)


@dataclass(frozen=True)
class ModelPrice:
    """单模型单价：元 / 千 tokens。"""

    input_per_1k: Decimal
    output_per_1k: Decimal

    def estimate(self, input_tokens: int, output_tokens: int) -> Decimal:
        raw = (
            Decimal(input_tokens) * self.input_per_1k
            + Decimal(output_tokens) * self.output_per_1k
        ) / _THOUSAND
        return raw.quantize(_COST_QUANT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class PricingTable:
    """单价表：currency + 模型 → 单价。"""

    currency: str = "CNY"
    models: Mapping[str, ModelPrice] = field(default_factory=dict)

    def price_for(self, model: str) -> ModelPrice | None:
        return self.models.get(model)

    def estimate(self, model: str, input_tokens: int, output_tokens: int) -> Decimal | None:
        price = self.price_for(model)
        if price is None:
            return None
        return price.estimate(input_tokens, output_tokens)


def _to_decimal(value: Any) -> Decimal:
    return Decimal(str(value if value is not None else 0))


def load_pricing(path: Path | None = None) -> PricingTable:
    """读取单价 YAML；文件缺失或格式异常时返回空表（全部模型视为未定价）。"""
    target = path or get_settings().llm_pricing_path
    if not target.is_file():
        return PricingTable()
    try:
        data = yaml.safe_load(target.read_text(encoding="utf-8")) or {}
    except Exception:  # noqa: BLE001 - 估算配置容错，不影响监控主链路
        return PricingTable()
    if not isinstance(data, Mapping):
        return PricingTable()
    currency = str(data.get("currency") or "CNY")
    raw_models = data.get("models") or {}
    models: dict[str, ModelPrice] = {}
    if isinstance(raw_models, Mapping):
        for name, spec in raw_models.items():
            if not isinstance(spec, Mapping):
                continue
            models[str(name)] = ModelPrice(
                input_per_1k=_to_decimal(spec.get("input_per_1k")),
                output_per_1k=_to_decimal(spec.get("output_per_1k")),
            )
    return PricingTable(currency=currency, models=models)


__all__ = ["ModelPrice", "PricingTable", "load_pricing"]
