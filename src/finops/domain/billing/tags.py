"""账单标签补齐（纯计算，零 IO）。

阿里云账单只有在「分账标签」开启后才携带对应标签；资源上往往已有完整标签。
归集前按 instance_id 用资源快照标签兜底：账单自带标签优先，资源标签只补缺。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from finops.domain.billing.model import BillRecord
from finops.domain.shared.tags import normalize_tag_key


def apply_resource_tags(
    records: Sequence[BillRecord],
    resource_tags: Mapping[str, Mapping[str, str]] | None,
) -> list[BillRecord]:
    """用资源快照标签为账单标签兜底，返回新列表（不修改原始记录）。

    - 资源标签作为底、账单标签覆盖（账单是计费口径，优先级更高）；
    - 归一化键相同但写法不同（CostCenter vs cost_center）时以账单为准，丢弃资源写法，
      保证同一维度无论用哪种键名查询都得到一致结果；
    - 按 `instance_id == resource_id` 匹配；账户级账单（instance_id 为空）不兜底。
    """
    if not resource_tags:
        return list(records)
    enriched: list[BillRecord] = []
    for record in records:
        snapshot = resource_tags.get(record.instance_id) if record.instance_id else None
        if not snapshot:
            enriched.append(record)
            continue
        bill_tags = dict(record.tags or {})
        overridden = {
            normalize_tag_key(key)
            for key, value in bill_tags.items()
            if str(value or "").strip()
        }
        merged: dict[str, str] = {
            key: value
            for key, value in snapshot.items()
            if normalize_tag_key(key) not in overridden
        }
        merged.update(bill_tags)
        enriched.append(replace(record, tags=merged))
    return enriched


__all__ = ["apply_resource_tags"]
