"""知识图谱应用服务：把端口异常翻译为 HTTP 503，组装响应 schema。"""

from __future__ import annotations

from finops.core.errors import AppError
from finops.domain.graph.ports import GraphPort, GraphUnavailable
from finops.schemas.graph import (
    CostCenterAllocationOut,
    GraphHealthOut,
    ResourceChainOut,
    ResourceTagsOut,
    UntaggedOut,
)


def _unavailable(exc: Exception) -> AppError:
    return AppError("GRAPH_UNAVAILABLE", f"知识图谱暂不可用（{exc}），请检查 Neo4j 是否启动", 503)


class GraphService:
    def __init__(self, port: GraphPort) -> None:
        self._port = port

    def health(self) -> GraphHealthOut:
        try:
            h = self._port.health()
        except GraphUnavailable as exc:
            raise _unavailable(exc) from exc
        return GraphHealthOut(ok=bool(h.get("ok")), node_count=int(h.get("node_count", 0)),
                              rel_count=int(h.get("rel_count", 0)))

    def resource_tags(self, resource_id: str) -> ResourceTagsOut:
        try:
            rows = self._port.resource_tags(resource_id)
        except GraphUnavailable as exc:
            raise _unavailable(exc) from exc
        return ResourceTagsOut(resource_id=resource_id,
                               tags=[{"key": r["key"], "value": r["value"]} for r in rows])

    def cost_center_allocation(self, period: str | None = None) -> CostCenterAllocationOut:
        try:
            rows = self._port.cost_center_allocation(period)
        except GraphUnavailable as exc:
            raise _unavailable(exc) from exc

        items = [
            {
                "tag_key": r["tag_key"],
                "cost_center": r["cost_center"],
                "period": r["period"],
                "cost": float(r["cost"]),
            }
            for r in rows
        ]

        # 同一资源可能被多个标签维度（AppCode / CostCenter）各分一次账，
        # 直接对 items 求和会把同一笔钱算两遍 —— 这里只按 cost_center 去重汇总，
        # 每个成本中心取「该中心出现的最大金额」而不是累加。
        totals: dict[str, float] = {}
        for row in items:
            key = f"{row['cost_center']}@{row['period']}"
            totals[key] = max(totals.get(key, 0.0), row["cost"])
        total_rows = [
            {"cost_center": key.split("@")[0], "period": key.split("@")[1], "cost": cost}
            for key, cost in sorted(totals.items(), key=lambda kv: kv[1], reverse=True)
        ]

        # 同一账期出现多条标签维度（AppCode / CostCenter）时，items 里同一笔钱会出现两次；
        # 真正安全的合计必须按「金额去重」而不是按 cost_center 去重。
        distinct_amounts = {(row["period"], round(row["cost"], 6)) for row in items}
        note = ""
        if len(distinct_amounts) < len(items):
            note = (
                "同一资源被多个标签维度各分了一次账（同一金额出现多次）；"
                "勿对 items 直接求和，请用 totals 或按金额去重"
            )

        return CostCenterAllocationOut(
            items=items, period=period, totals=total_rows, note=note,
        )

    def resource_chain(self, resource_id: str) -> ResourceChainOut:
        try:
            rows = self._port.resource_chain(resource_id)
        except GraphUnavailable as exc:
            raise _unavailable(exc) from exc
        return ResourceChainOut(resource_id=resource_id, chain=[
            {"resource": r.get("resource"), "product": r.get("product"),
             "period": r.get("period"), "cost": float(r.get("cost") or 0),
             "cost_centers": [
                 {"tag_key": c.get("tag_key"), "tag_value": c.get("tag_value"),
                  "cost_center": c.get("cost_center"), "cost": float(c.get("cost") or 0)}
                 for c in (r.get("cost_centers") or []) if c.get("cost_center")
             ]} for r in rows
        ])

    def untagged_resources(self, limit: int = 10) -> UntaggedOut:
        try:
            d = self._port.untagged_resources(limit)
        except GraphUnavailable as exc:
            raise _unavailable(exc) from exc
        return UntaggedOut(
            total=int(d.get("total", 0)),
            sample=list(d.get("sample", [])),
            resources=int(d.get("resources", 0)),
            billing_items=int(d.get("billing_items", 0)),
        )
