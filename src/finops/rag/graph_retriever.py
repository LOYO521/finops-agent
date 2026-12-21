"""图谱检索：把 Neo4j 里的归属关系转成「检索路」，与向量路用 RRF 融合。

设计要点（面试可讲）：
1. 图谱路不替代向量路 —— 向量路解决「文档语义相似」，图谱路解决「实体关系多跳」，
   两类问题的召回方式完全不同，RRF 是融合它们的标准做法（k=60）。
2. 图谱查询必须走白名单模板（neo4j_gateway.TEMPLATES），不接受拼接 Cypher。
3. 图谱不可用时自动降级为纯向量路，不影响主链路（degraded 标记透出）。
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

from finops.domain.graph.ports import GraphUnavailable
from finops.infrastructure.gateway.graph.neo4j_gateway import Neo4jGraphGateway

RRF_K = 60


def _rrf(rank: int, k: int = RRF_K) -> float:
    return 1.0 / (k + rank)


# 实体识别：资源实例 ID（i-xxx）、成本中心（纯数字 4-6 位）、账期（YYYY-MM）
RESOURCE_ID_RE = re.compile(r"\bi-[0-9a-z]{8,}\b")
COST_CENTER_RE = re.compile(r"成本中心\s*[:：]?\s*(\d{3,6})")
# 注意：尾部不能用 \b —— 「2026年12月成本」中「月」与「成」都是词字符，
# 中间没有边界，\b 会让整条正则匹配失败；改用 (?![0-9]) 排除更长数字串。
PERIOD_RE = re.compile(r"(20\d{2})[-/年](\d{1,2})月?(?![0-9])")
# 未打标意图：覆盖「未打标 / 没有标签 / 没打标签 / 无标签」等问法
UNTAGGED_RE = re.compile(r"(未打标|没有?打?标签|没打标|未配置标签|缺少标签|无标签)")
# 标签键值：AppCode=FDE / AppCode 是 FDE
TAG_KV_RE = re.compile(
    r"([A-Za-z][A-Za-z0-9_:]{1,24})\s*(?:=|是|为)\s*"
    r"([A-Za-z0-9_:\u4e00-\u9fa5.\-]{1,40})"
)


def extract_entities(query: str) -> dict[str, Any]:
    """从自然语言里抽图谱实体：资源 ID / 成本中心 / 账期。"""
    entities: dict[str, Any] = {}
    rid = RESOURCE_ID_RE.search(query)
    if rid:
        entities["resource_id"] = rid.group(0)
    cc = COST_CENTER_RE.search(query)
    if cc:
        entities["cost_center"] = cc.group(1)
    period = PERIOD_RE.search(query)
    if period:
        entities["period"] = f"{period.group(1)}-{int(period.group(2)):02d}"
    if UNTAGGED_RE.search(query):
        entities["untagged"] = True
    kv = TAG_KV_RE.search(query)
    if kv:
        entities["tag_key"] = kv.group(1)
        entities["tag_value"] = kv.group(2)
    return entities


def _snippet_from_chain(row: dict[str, Any]) -> str:
    """把图谱查询结果渲染成一句可读的「事实」，供 LLM 当上下文。"""
    parts = [f"资源 {row.get('resource')}"]
    if row.get("product"):
        parts.append(f"属于产品 {row['product']}")
    if row.get("period"):
        parts.append(f"账期 {row['period']} 账单 ¥{row.get('cost', 0):.2f}")
    centers = row.get("cost_centers") or []
    if centers:
        names = "、".join(str(c.get("cost_center")) for c in centers)
        parts.append(f"分账到成本中心 {names}")
    return "，".join(parts) + "。"


class GraphRetriever:
    """图谱检索器：实体识别 → 走白名单模板 → 输出统一 hit 结构。"""

    def __init__(self, gateway: Neo4jGraphGateway | None = None) -> None:
        self._gateway = gateway or Neo4jGraphGateway()

    async def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """返回同向量路一致的 hit 结构，便于 RRF 融合。

        任何图谱异常都退回空列表（不抛），由调用方决定是否降级。
        """
        entities = extract_entities(query)
        hits: list[dict[str, Any]] = []
        try:
            if "resource_id" in entities:
                rows = await asyncio.to_thread(
                    self._gateway.resource_chain, entities["resource_id"]
                )
                for index, row in enumerate(rows[:top_k], start=1):
                    text = _snippet_from_chain(row)
                    hits.append({
                        "chunk_id": f"graph:resource:{row.get('resource')}",
                        "score": _rrf(index),
                        "source": "graph/resource_chain",
                        "title": f"图谱 · {row.get('resource')} 的归属链",
                        "url": "",
                        "text": text,
                        "graph": True,
                        "entity": entities,
                    })
            if entities.get("untagged"):
                stats = await asyncio.to_thread(self._gateway.untagged_resources, top_k)
                total = int(stats.get("total") or 0)
                resources = int(stats.get("resources") or 0)
                billing_items = int(stats.get("billing_items") or 0)
                samples = "、".join(stats.get("sample") or [])
                sample_txt = f"，例如 {samples}" if samples else ""
                if total:
                    text = f"共有 {total} 个资源未打标（没有任何标签），需要补充标签{sample_txt}。"
                elif resources:
                    text = (
                        f"当前 {resources} 个云资源全部已打标，没有未打标资源；"
                        f"另有 {billing_items} 个账单计费项（BillingItem）不打标，"
                        f"属于分账粒度而非标签治理问题。"
                    )
                else:
                    text = ""
                if text:
                    hits.append({
                        "chunk_id": "graph:untagged:summary",
                        "score": _rrf(1),
                        "source": "graph/untagged_resources",
                        "title": "图谱 · 未打标资源",
                        "url": "",
                        "text": text,
                        "graph": True,
                        "entity": entities,
                    })
            if entities.get("tag_key") and entities.get("tag_value"):
                rows = await asyncio.to_thread(
                    self._gateway.resources_by_tag, entities["tag_key"], entities["tag_value"]
                )
                for index, row in enumerate(rows[:top_k], start=1):
                    hits.append({
                        "chunk_id": (
                            f"graph:tag:{entities['tag_key']}:"
                            f"{entities['tag_value']}:{row.get('resource')}"
                        ),
                        "score": _rrf(index),
                        "source": "graph/tag_resources",
                        "title": f"图谱 · 标签 {entities['tag_key']}={entities['tag_value']}",
                        "url": "",
                        "text": (f"标签 {entities['tag_key']}={entities['tag_value']} 打在资源 "
                                 f"{row.get('resource')}（产品 {row.get('product') or '未知'}）。"),
                        "graph": True,
                        "entity": entities,
                    })
            if "cost_center" in entities or "period" in entities:
                rows = await asyncio.to_thread(
                    self._gateway.cost_center_allocation, entities.get("period")
                )
                rows = [r for r in rows if not entities.get("cost_center")
                        or str(r.get("cost_center")) == str(entities["cost_center"])]
                for index, row in enumerate(rows[:top_k], start=1):
                    text = (
                        f"成本中心 {row.get('cost_center')} 在账期 {row.get('period')} "
                        f"分账 ¥{float(row.get('cost') or 0):.2f}（标签 {row.get('tag_key')}）。"
                    )
                    hits.append({
                        "chunk_id": (
                            f"graph:cost_center:{row.get('cost_center')}:"
                            f"{row.get('period')}"
                        ),
                        "score": _rrf(index),
                        "source": "graph/cost_center_allocation",
                        "title": f"图谱 · 成本中心 {row.get('cost_center')} 分账",
                        "url": "",
                        "text": text,
                        "graph": True,
                        "entity": entities,
                    })
        except GraphUnavailable:
            return []
        except Exception:  # noqa: BLE001 - 图谱路失败不能拖垮检索主链路
            return []
        return hits


def fuse_rrf(*ranked_lists: list[dict[str, Any]], top_k: int = 5) -> list[dict[str, Any]]:
    """Reciprocal Rank Fusion：多路召回按名次融合。

    每路按 (position) 计 1/(k+rank)，chunk_id 去重累加。
    """
    scores: dict[str, float] = {}
    payloads: dict[str, dict[str, Any]] = {}
    for ranked in ranked_lists:
        for rank, hit in enumerate(ranked, start=1):
            key = str(hit.get("chunk_id") or f"anon:{rank}")
            scores[key] = scores.get(key, 0.0) + _rrf(rank)
            # 保留首次出现的 payload，但补 tag 标记来源路数
            entry = payloads.setdefault(key, {**hit, "_routes": []})
            entry["_routes"].append("graph" if hit.get("graph") else "vector")

    merged = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:top_k]
    result = []
    for index, (key, score) in enumerate(merged, start=1):
        payload = payloads[key]
        payload["rrf_score"] = round(score, 6)
        payload["rrf_rank"] = index
        result.append(payload)
    return result
