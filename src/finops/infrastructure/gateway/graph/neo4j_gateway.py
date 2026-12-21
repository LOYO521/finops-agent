"""Neo4j 图谱网关：实现 domain/graph/ports.py 的 GraphPort。

连接通过环境变量 NEO4J_URI / NEO4J_USER / NEO4J_PASSWORD（存在则连，不可用抛 GraphUnavailable）。
3 个 Cypher 模板集中在 TEMPLATES（面试可讲的模板化查询）。
"""

from __future__ import annotations

import logging
import os
from typing import Any

from finops.domain.graph.ports import GraphUnavailable

log = logging.getLogger(__name__)

# 白名单 Cypher 模板：key -> cypher（参数用 $name）
TEMPLATES: dict[str, str] = {
    # 资源 → 标签（1 跳）
    "resource_tags": """
        MATCH (r:Resource {id: $resource_id})-[:TAGGED_AS]->(tv:TagValue)
        RETURN tv.key AS key, tv.value AS value
    """,
    # 成本中心分账（1 跳 + 边属性）
    "cost_center_allocation": """
        MATCH (tv:TagValue)-[a:ALLOCATED_TO]->(cc:CostCenter)
        WHERE $period IS NULL OR a.period = $period
        RETURN cc.tag_key AS tag_key, cc.name AS cost_center,
               a.period AS period, a.cost AS cost
        ORDER BY a.cost DESC
    """,
    # 资源 → 产品 → 账期 → 成本中心（2 跳 + 标签分账）
    "resource_chain": """
        MATCH (r:Resource {id: $resource_id})
        OPTIONAL MATCH (r)-[:INSTANCE_OF]->(p:Product)
        OPTIONAL MATCH (r)-[b:BILLED_IN]->(per:Period)
        OPTIONAL MATCH (r)-[:TAGGED_AS]->(tv:TagValue)-[a:ALLOCATED_TO]->(cc:CostCenter)
        WHERE a.period = per.code OR per.code IS NULL
        RETURN r.id AS resource, p.code AS product, b.period AS period, b.cost AS cost,
               collect(DISTINCT {tag_key: tv.key, tag_value: tv.value,
                                 cost_center: cc.name, cost: a.cost}) AS cost_centers
    """,
    # 按标签键值反查资源（含所属产品）
    "tag_resources": """
        MATCH (r:Resource)-[:TAGGED_AS]->(tv:TagValue {key: $key, value: $value})
        OPTIONAL MATCH (r)-[:INSTANCE_OF]->(p:Product)
        RETURN r.id AS resource, p.code AS product
        LIMIT $limit
    """,
    # 未打标资源（反向匹配，只看真实 Resource，不含计费项 BillingItem）
    "untagged_resources": """
        MATCH (r:Resource)
        WHERE NOT (r)-[:TAGGED_AS]->(:TagValue)
        RETURN count(r) AS total
    """,
    # 本体计数：Resource / BillingItem 各多少个（评测与健康检查用）
    "ontology_counts": """
        MATCH (n)
        WHERE n:Resource OR n:BillingItem
        RETURN sum(CASE WHEN n:Resource THEN 1 ELSE 0 END) AS resources,
               sum(CASE WHEN n:BillingItem THEN 1 ELSE 0 END) AS billing_items
    """,
}


class Neo4jGraphGateway:
    """Neo4j 实现（延迟连接；不可用时抛 GraphUnavailable）。"""

    def __init__(self) -> None:
        self._driver = None
        self._uri = os.environ.get("NEO4J_URI", "")
        self._user = os.environ.get("NEO4J_USER", "neo4j")
        self._password = os.environ.get("NEO4J_PASSWORD", "")

    def _get_driver(self):
        if self._driver is not None:
            return self._driver
        if not self._uri:
            raise GraphUnavailable("NEO4J_URI 未配置")
        try:
            from neo4j import GraphDatabase  # 延迟导入，缺包也不影响其他功能

            self._driver = GraphDatabase.driver(self._uri, auth=(self._user, self._password))
            self._driver.verify_connectivity()
            return self._driver
        except Exception as exc:  # noqa: BLE001
            raise GraphUnavailable(f"Neo4j 连接失败: {exc}") from exc

    def _query(self, cypher: str, **params: Any) -> list[dict[str, Any]]:
        driver = self._get_driver()
        with driver.session() as session:
            return [dict(r) for r in session.run(cypher, **params)]

    def resource_tags(self, resource_id: str) -> list[dict[str, Any]]:
        return self._query(TEMPLATES["resource_tags"], resource_id=resource_id)

    def cost_center_allocation(self, period: str | None = None) -> list[dict[str, Any]]:
        return self._query(TEMPLATES["cost_center_allocation"], period=period)

    def resource_chain(self, resource_id: str) -> list[dict[str, Any]]:
        return self._query(TEMPLATES["resource_chain"], resource_id=resource_id)

    def resources_by_tag(self, key: str, value: str, limit: int = 10) -> list[dict[str, Any]]:
        return self._query(TEMPLATES["tag_resources"], key=key, value=value, limit=limit)

    def untagged_resources(self, limit: int = 10) -> dict[str, Any]:
        rows = self._query(TEMPLATES["untagged_resources"])
        total = rows[0]["total"] if rows else 0
        samples = self._query(
            "MATCH (r:Resource) WHERE NOT (r)-[:TAGGED_AS]->(:TagValue) RETURN r.id AS id LIMIT $n",
            n=limit,
        )
        counts = self._query(TEMPLATES["ontology_counts"])
        row = counts[0] if counts else {}
        return {
            "total": total,
            "sample": [s["id"] for s in samples],
            "resources": int(row.get("resources") or 0),
            "billing_items": int(row.get("billing_items") or 0),
        }

    def health(self) -> dict[str, Any]:
        try:
            # ⚠️ 不能用 `MATCH (n) OPTIONAL MATCH ()-[r]->() RETURN count(r)`:
            # 那是笛卡尔积，rel 会被放大成 节点数×关系数（56×93=5208）。
            # 必须分两条查询各算各的。
            nodes = self._query("MATCH (n) RETURN count(n) AS c")
            rels = self._query("MATCH ()-[r]->() RETURN count(r) AS c")
            node_count = int((nodes[0] or {}).get("c") or 0) if nodes else 0
            rel_count = int((rels[0] or {}).get("c") or 0) if rels else 0
            return {"ok": True, "node_count": node_count, "rel_count": rel_count}
        except GraphUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001
            raise GraphUnavailable(str(exc)) from exc
