"""结论组装：只使用工具返回值拼装 Markdown，保证金额可追溯（见 specs/004 §5）。"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Any

from finops.agent.memory import RunMemory
from finops.agent.schemas import AgentResult
from finops.domain.billing.product_names import product_display_name

MAX_TABLE_ROWS = 8
MAX_IDLE_ROWS = 3
MAX_ANOMALY_ROWS = 3


def _decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def fmt_amount(value: Any) -> str:
    """千分位 + 两位小数；非数字原样返回。"""
    number = _decimal(value)
    if number is None:
        return str(value)
    return f"{number:,.2f}"


def _summary_lines(memory: RunMemory) -> list[str]:
    lines: list[str] = []
    summary = memory.last_ok("summarize_cost")
    if summary:
        period = summary.get("period") or memory.period
        line = f"{period} 总成本 **{fmt_amount(summary.get('total'))} 元**"
        by_product = summary.get("by_product") or []
        if by_product:
            top = by_product[0]
            line += f"，其中 {top.get('product_code')} 占比 {top.get('share')}%"
        lines.append(line + "。")

    bill = memory.last_ok("query_bill")
    if bill:
        items = bill.get("items") or []
        lines.append(
            f"账单明细共 {len(items)} 行，合计 **{fmt_amount(bill.get('total_cost'))} 元**。"
        )

    audit = memory.last_ok("tag_audit")
    if audit:
        window = audit.get("window") or "近期"
        total = audit.get("total") or 0
        if not total:
            lines.append(f"{window} 未发现新增资源，无标签待检查项。")
        else:
            lines.append(
                f"{window} 新增资源 {total} 个，标签合规 {audit.get('compliant') or 0} 个"
                f"（缺失 {audit.get('missing_count') or 0}，非法 {audit.get('invalid_count') or 0}）"
                + ("，**存在不合规项**。" if audit.get("alert") else "。")
            )

    allocation = memory.last_ok("allocate_cost")
    if allocation:
        unallocated = _decimal(allocation.get("unallocated_cost")) or Decimal("0")
        total = _decimal(allocation.get("total")) or Decimal("0")
        share = (unallocated / total * 100) if total else Decimal("0")
        if unallocated > 0:
            lines.append(
                f"按 `{allocation.get('tag_key')}` 归集后，未分配成本 "
                f"{fmt_amount(unallocated)} 元（占 {share.quantize(Decimal('0.01'))}%）。"
            )
        else:
            lines.append(f"按 `{allocation.get('tag_key')}` 归集后，全部成本均已分配。")

    idle = memory.last_ok("idle_detection")
    if idle is not None:
        lines.append(f"识别疑似闲置资源 {len(idle.get('items') or [])} 个。")

    anomaly = memory.last_ok("detect_anomaly")
    if anomaly is not None:
        lines.append(f"检测到成本异常 {len(anomaly.get('anomalies') or [])} 项。")

    if not lines:
        if not memory.results:
            lines.append(
                "这个问题不在 FinOps 成本分析范围内，我可以回答账单成本、标签合规、"
                "闲置资源、成本异常与分账归集等问题。"
            )
        else:
            lines.append(
                "已调用的工具未返回可用数据，请确认账期是否已同步账单与资源（`make sync`）。"
            )
    return lines


def _table_rows(memory: RunMemory) -> list[tuple[str, str, str]]:
    rows: list[tuple[str, str, str]] = []

    summary = memory.last_ok("summarize_cost")
    if summary:
        rows.append(("账期总成本", f"{fmt_amount(summary.get('total'))} 元", "summarize_cost"))
        for item in (summary.get("by_product") or [])[:3]:
            rows.append(
                (
                    f"{product_display_name(item.get('product_code') or '', item.get('product_name'))} 成本",
                    f"{fmt_amount(item.get('cost'))} 元（{item.get('share')}%）",
                    "summarize_cost",
                )
            )

    bill = memory.last_ok("query_bill")
    if bill:
        rows.append(
            (
                f"账单明细（{len(bill.get('items') or [])} 行）",
                f"{fmt_amount(bill.get('total_cost'))} 元",
                "query_bill",
            )
        )

    allocation = memory.last_ok("allocate_cost")
    if allocation:
        for item in (allocation.get("items") or [])[:MAX_TABLE_ROWS]:
            rows.append(
                (
                    f"分账 · {item.get('business_unit')}",
                    f"{fmt_amount(item.get('cost'))} 元（{item.get('share')}%）",
                    "allocate_cost",
                )
            )

    idle = memory.last_ok("idle_detection")
    if idle:
        for item in (idle.get("items") or [])[:MAX_IDLE_ROWS]:
            rows.append(
                (f"闲置 · {item.get('resource_id')}", str(item.get("reason")), "idle_detection")
            )

    anomaly = memory.last_ok("detect_anomaly")
    if anomaly:
        for item in (anomaly.get("anomalies") or [])[:MAX_ANOMALY_ROWS]:
            rows.append(
                (
                    f"异常 · {item.get('key')}",
                    f"实际 {fmt_amount(item.get('actual'))} 元 / 基线 "
                    f"{fmt_amount(item.get('expected'))} 元（{item.get('sigma')}σ）",
                    "detect_anomaly",
                )
            )

    resources = memory.last_ok("list_resources")
    if resources:
        rows.append(("资源总数", str(resources.get("total")), "list_resources"))

    return rows[:MAX_TABLE_ROWS]


def _action_lines(memory: RunMemory) -> list[str]:
    recommendations = memory.last_ok("recommendations")
    if not recommendations:
        return []
    actions = recommendations.get("actions") or []
    lines: list[str] = []
    for index, action in enumerate(actions, start=1):
        detail = [
            f"影响：{action.get('impact')}",
            f"投入：{action.get('effort')}",
        ]
        if action.get("impact_amount"):
            detail.append(f"影响金额：{fmt_amount(action.get('impact_amount'))} 元")
        if action.get("risk_level"):
            detail.append(f"风险：{action.get('risk_level')}")
        detail.append(f"依据：`{action.get('evidence_ref')}`")
        line = f"{index}. **{action.get('title')}**（{'；'.join(detail)}）"
        if action.get("doc_id"):
            line = f"{line} [引用:{action.get('doc_id')}]"
        lines.append(line)
    return lines


def _citation_lines(memory: RunMemory) -> list[str]:
    lines: list[str] = []
    for index, item in enumerate(memory.citations, start=1):
        line = f"[{index}] {item.get('title') or '未命名章节'}（{item.get('source')}）"
        if item.get("doc_id"):
            line = f"{line} [引用:{item.get('doc_id')}]"
        url = item.get("url")
        if url:
            line = f"{line} [查看出处]({url})"
        lines.append(line)
    return lines


def _footer_lines(memory: RunMemory) -> list[str]:
    failed = memory.failures
    lines = [
        f"- 账期：{memory.period}；口径：账单原价（`pretax_amount`）。",
        f"- 工具调用：{memory.calls} 次（成功 {memory.calls - len(failed)}，失败 {len(failed)}）。",
    ]
    if failed:
        detail = "、".join(
            f"`{item.skill}`（{item.error_code or 'ERROR'}：{item.error}）" for item in failed[:4]
        )
        lines.append(f"- 失败工具：{detail}。")
    if memory.exhausted:
        lines.append(f"- 分析未完全覆盖：已达到 {memory.budget} 次工具调用上限。")
    return lines


def compose(question: str, memory: RunMemory) -> AgentResult:
    """把记忆中的工具结果组装为最终结论。"""
    sections: list[str] = ["## 结论摘要", "\n".join(_summary_lines(memory))]

    rows = _table_rows(memory)
    if rows:
        table = ["| 项目 | 数值 | 来源 |", "|------|------|------|"]
        table.extend(f"| {name} | {value} | {source} |" for name, value, source in rows)
        sections.extend(["## 数据依据", "\n".join(table)])

    actions = _action_lines(memory)
    if actions:
        sections.extend(["## 优化建议", "\n".join(actions)])

    citations = _citation_lines(memory)
    if citations:
        sections.extend(["## 参考资料", "\n".join(citations)])

    footer = _footer_lines(memory)
    if memory.exhausted or memory.failures:
        footer.append("- 结论基于已成功返回的数据，未覆盖部分请补齐数据后重试。")
    sections.extend(["## 数据说明", "\n".join(footer)])

    warnings: list[str] = []
    if memory.exhausted:
        warnings.append(f"已达到 {memory.budget} 次工具调用上限，分析未完全覆盖。")
    for item in memory.failures:
        warnings.append(f"{item.skill} 失败：{item.error_code} {item.error}")

    evidence = [
        {
            "skill": result.skill,
            "params": result.input,
            "status": "ok" if result.ok else "error",
            "elapsed_ms": result.elapsed_ms,
        }
        for result in memory.results
    ]
    return AgentResult(
        answer_markdown="\n\n".join(sections),
        evidence=evidence,
        citations=list(memory.citations),
        tool_calls=memory.calls,
        status="done",
        warnings=warnings,
    )
