"""标签键归一化与匹配（纯计算，零 IO）：忽略大小写与分隔符差异。

阿里云资源标签常用 PascalCase（CostCenter / AppCode），账单分账标签与
历史配置常用 snake_case（cost_center / app_code）。归集时统一经本模块
归一化匹配，避免「同一标签键三种写法互不识别」。
"""

from __future__ import annotations

from collections.abc import Mapping


def normalize_tag_key(key: str) -> str:
    """归一化标签键：仅保留字母数字（含中文）并转小写。

    CostCenter / cost_center / cost-center / costcenter 均归一化为 costcenter。
    """
    return "".join(ch for ch in str(key or "").strip().lower() if ch.isalnum())


def is_system_tag_key(key: str) -> bool:
    """阿里云系统保留标签（acs: 前缀，如 acs:tag:createdby）不参与分账维度发现。"""
    return str(key or "").strip().lower().startswith("acs:")


def lookup_tag(tags: Mapping[str, str] | None, key: str) -> str | None:
    """按归一化键读取标签值：精确键优先，其次大小写/分隔符不敏感；空值视为缺失。"""
    if not tags:
        return None
    exact = tags.get(key)
    if exact is not None and str(exact).strip():
        return str(exact).strip()
    target = normalize_tag_key(key)
    if not target:
        return None
    for candidate, value in tags.items():
        if normalize_tag_key(candidate) != target:
            continue
        text = str(value or "").strip()
        if text:
            return text
    return None


__all__ = ["is_system_tag_key", "lookup_tag", "normalize_tag_key"]
