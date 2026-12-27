/** KPI 卡片：值 + 单位 + 环比。成本上升记为不利（红），下降记为有利（绿）。 */

import { fmtMoney, fmtPct } from "../api/client.js";
import { el } from "./dom.js";

export function kpiCard(item) {
  const delta = Number(item.delta_pct);
  const hasValue = item.value !== null && item.value !== undefined && item.value !== "";
  const rawValue = hasValue ? String(item.value) : "-";
  const isMoneyUnit = item.unit === "元" || item.unit === "CNY";
  const displayValue =
    isMoneyUnit && hasValue && Number.isFinite(Number(rawValue)) ? fmtMoney(rawValue) : rawValue;
  const unitText = !hasValue ? "" : item.unit === "CNY" ? "元" : item.unit || "";
  let deltaNode = null;
  if (item.delta_pct !== null && item.delta_pct !== undefined && Number.isFinite(delta)) {
    const direction = delta > 0 ? "up" : delta < 0 ? "down" : "";
    const arrow = delta > 0 ? "↑" : delta < 0 ? "↓" : "→";
    deltaNode = el(
      "div",
      { className: `kpi-delta ${direction}`.trim() },
      `${arrow} ${fmtPct(Math.abs(delta))} 环比`,
    );
  }
  return el(
    "div",
    { className: "kpi" },
    el("div", { className: "kpi-label", text: item.label }),
    el(
      "div",
      { className: "kpi-value" },
      displayValue,
      unitText ? el("small", { text: unitText }) : null,
    ),
    deltaNode,
    item.hint ? el("div", { className: "kpi-hint", text: item.hint }) : null,
  );
}

export function kpiGrid(items) {
  return el("div", { className: "grid kpis" }, items.map(kpiCard));
}
