/**
 * 手写 SVG 图表：折线面积图 / 横向条形 / 环形占比。
 * 不依赖 ECharts 或构建工具，viewBox 自适应容器宽度。
 */

import { fmtMoney } from "../api/client.js";
import { el, svgEl } from "./dom.js";

const WIDTH = 760;
const PALETTE = ["#2563eb", "#0ea5e9", "#14b8a6", "#f59e0b", "#ef4444", "#8b5cf6"];

function compactMoney(value) {
  const number = Number(value) || 0;
  if (Math.abs(number) >= 10000) return `${(number / 10000).toFixed(number % 10000 === 0 ? 0 : 1)}万`;
  if (Math.abs(number) >= 1000) return `${(number / 1000).toFixed(1)}k`;
  return number.toFixed(0);
}

export function lineChart(points, { height = 240, label = "成本趋势", budgetLine = null } = {}) {
  const series = (points || []).map((point) => ({
    date: point.date,
    label: point.label || String(point.date ?? "").slice(5),
    value: Number(point.cost) || 0,
  }));
  if (!series.length) {
    return el("div", { className: "state", text: "暂无趋势数据" });
  }

  const rawBudget =
    budgetLine === null || budgetLine === undefined || budgetLine === ""
      ? NaN
      : Number(budgetLine);
  const budget = Number.isFinite(rawBudget) && rawBudget > 0 ? rawBudget : null;

  const pad = { top: 14, right: 30, bottom: 26, left: 52 };
  const maxValue = Math.max(...series.map((point) => point.value), budget ?? 0, 1) * 1.08;
  const innerWidth = WIDTH - pad.left - pad.right;
  const innerHeight = height - pad.top - pad.bottom;
  const lastIndex = Math.max(series.length - 1, 1);
  const xAt = (index) => pad.left + (index / lastIndex) * innerWidth;
  const yAt = (value) => pad.top + (1 - value / maxValue) * innerHeight;

  const root = svgEl("svg", {
    className: "chart",
    viewBox: `0 0 ${WIDTH} ${height}`,
    role: "img",
    "aria-label": label,
  });

  const ticks = 4;
  for (let index = 0; index <= ticks; index += 1) {
    const value = (maxValue / ticks) * index;
    const y = yAt(value);
    root.append(
      svgEl("line", { className: "axis", x1: pad.left, y1: y, x2: WIDTH - pad.right, y2: y }),
      svgEl(
        "text",
        { className: "axis-label", x: pad.left - 8, y: y + 3, "text-anchor": "end" },
        compactMoney(value),
      ),
    );
  }

  const step = Math.max(Math.ceil(series.length / 6), 1);
  series.forEach((point, index) => {
    if (index % step !== 0 && index !== series.length - 1) return;
    root.append(
      svgEl(
        "text",
        {
          className: "axis-label",
          x: xAt(index),
          y: height - 8,
          "text-anchor": "middle",
        },
        point.label,
      ),
    );
  });

  const linePath = series
    .map((point, index) => `${index === 0 ? "M" : "L"}${xAt(index).toFixed(1)},${yAt(point.value).toFixed(1)}`)
    .join(" ");
  const areaPath = `${linePath} L${xAt(lastIndex).toFixed(1)},${(pad.top + innerHeight).toFixed(1)} L${pad.left},${(pad.top + innerHeight).toFixed(1)} Z`;

  root.append(
    svgEl("path", { className: "area", d: areaPath }),
    svgEl("path", { className: "line", d: linePath }),
  );

  series.forEach((point, index) => {
    if (index % step !== 0 && index !== series.length - 1) return;
    root.append(
      svgEl(
        "circle",
        { cx: xAt(index), cy: yAt(point.value), r: 2.5, fill: "#2563eb" },
        svgEl("title", {}, `${point.label}：¥${point.value.toFixed(2)}`),
      ),
    );
  });

  if (budget === null) return root;

  const budgetY = yAt(budget);
  root.append(
    svgEl("line", {
      className: "budget-line",
      x1: pad.left,
      y1: budgetY,
      x2: WIDTH - pad.right,
      y2: budgetY,
    }),
    svgEl(
      "text",
      {
        className: "budget-label",
        x: WIDTH - pad.right,
        y: budgetY - 4,
        "text-anchor": "end",
      },
      `预算线 ¥${fmtMoney(budget)}`,
    ),
  );

  const legend = el(
    "div",
    { className: "chart-legend" },
    el(
      "span",
      { className: "legend-item" },
      el("span", { className: "legend-line actual" }),
      el("span", { className: "muted small", text: "实际成本" }),
    ),
    el(
      "span",
      { className: "legend-item" },
      el("span", { className: "legend-line dashed" }),
      el("span", { className: "muted small", text: `预算线 ¥${fmtMoney(budget)}` }),
    ),
  );
  return el("div", { className: "chart-wrap" }, root, legend);
}

export function barList(items, { formatter = (value) => String(value), empty = "暂无数据" } = {}) {
  const rows = (items || []).filter((item) => Number(item.value) > 0);
  if (!rows.length) return el("div", { className: "state", text: empty });
  const max = Math.max(...rows.map((item) => Number(item.value)), 1);
  return el(
    "div",
    { className: "bars" },
    rows.map((item) => {
      const width = Math.max((Number(item.value) / max) * 100, 1.5);
      return el(
        "div",
        { className: "bar-row" },
        el(
          "span",
          {
            className: "bar-label muted small",
            title: item.note ? `${item.label} · ${item.note}` : item.label,
          },
          el("span", { text: item.label }),
          item.note ? el("span", { className: "bar-note", text: item.note }) : null,
        ),
        el(
          "div",
          { className: "bar-track" },
          el("div", { className: "bar-fill", style: { width: `${width}%` } }),
        ),
        el("span", { className: "bar-value", text: item.display ?? formatter(item.value) }),
      );
    }),
  );
}

export function donut(items, { size = 176, formatter = (value) => String(value) } = {}) {
  const rows = (items || []).filter((item) => Number(item.value) > 0);
  if (!rows.length) return el("div", { className: "state", text: "暂无构成数据" });

  const total = rows.reduce((sum, item) => sum + Number(item.value), 0) || 1;
  const radius = 54;
  const stroke = 18;
  const center = size / 2;
  const circumference = 2 * Math.PI * radius;
  let offset = 0;

  const chart = svgEl("svg", {
    viewBox: `0 0 ${size} ${size}`,
    width: size,
    height: size,
    role: "img",
    "aria-label": "构成占比",
  });

  rows.forEach((item, index) => {
    const share = Number(item.value) / total;
    const dash = share * circumference;
    chart.append(
      svgEl("circle", {
        cx: center,
        cy: center,
        r: radius,
        fill: "none",
        stroke: PALETTE[index % PALETTE.length],
        "stroke-width": stroke,
        "stroke-dasharray": `${dash} ${circumference - dash}`,
        "stroke-dashoffset": -offset,
        transform: `rotate(-90 ${center} ${center})`,
      }),
    );
    offset += dash;
  });

  const legend = el(
    "div",
    { className: "legend" },
    rows.map((item, index) =>
      el(
        "div",
        { className: "legend-item" },
        el("span", {
          className: "legend-swatch",
          style: { background: PALETTE[index % PALETTE.length] },
        }),
        el("span", { className: "muted small", text: item.label }),
        el("span", {
          className: "small mono",
          text: `${item.display ?? formatter(item.value)} · ${((Number(item.value) / total) * 100).toFixed(1)}%`,
        }),
      ),
    ),
  );

  return el("div", { className: "donut" }, chart, legend);
}
