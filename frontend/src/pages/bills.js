/** 账单页：账期汇总、产品构成、实例 Top-N 与自定义区间趋势。 */

import { api, daysAgo, fmtMoney, isoDate, periodDefault } from "../api/client.js";
import { barList, donut, lineChart } from "../components/chart.js";
import { el, panel } from "../components/dom.js";
import { kpiCard } from "../components/kpi.js";
import { emptyState, errorState, loadingState, notice } from "../components/state.js";
import { dataTable } from "../components/table.js";

export const meta = {
  title: "账单",
  subtitle: "账期汇总、产品构成、实例 Top-N 与自定义区间趋势",
};

function summaryView(summary, top) {
  const products = summary.by_product || [];
  const topCost = (top.items || []).reduce(
    (max, item) => Math.max(max, Number(item.cost) || 0),
    0,
  );

  const kpis = el(
    "div",
    { className: "grid kpis" },
    kpiCard({ label: `${summary.period} 总成本`, value: fmtMoney(summary.total), unit: "元" }),
    kpiCard({ label: "产品数量", value: String(products.length), unit: "个" }),
    kpiCard({
      label: `${top.order === "asc" ? "最低" : "最高"}实例成本`,
      value: fmtMoney(topCost.toFixed(2)),
      unit: "元",
    }),
    kpiCard({ label: "币种", value: summary.currency, unit: "" }),
  );

  const composition = panel(
    "产品构成",
    { actions: el("span", { className: "muted small", text: summary.period }) },
    products.length
      ? donut(
          products.map((item) => ({
            label: item.product_name || item.product_code,
            value: Number(item.cost),
            display: `¥${fmtMoney(item.cost)}`,
          })),
        )
      : emptyState("该账期暂无产品成本"),
  );

  const categoryTotals = new Map();
  for (const item of products) {
    const category = item.product_category || "其他";
    categoryTotals.set(category, (categoryTotals.get(category) || 0) + (Number(item.cost) || 0));
  }
  const categories = [...categoryTotals.entries()]
    .sort((a, b) => b[1] - a[1])
    .map(([label, value]) => ({ label, value, display: `¥${fmtMoney(value)}` }));
  const categoryPanel = panel(
    "产品分类（阿里云官方分类）",
    { actions: el("span", { className: "muted small", text: `${categories.length} 个分类` }) },
    barList(categories, { empty: "该账期暂无产品分类数据" }),
  );

  const productTable = panel(
    "产品明细与分类",
    { actions: el("span", { className: "muted small", text: `${products.length} 个产品` }) },
    dataTable({
      columns: [
        {
          key: "product_name",
          label: "产品",
          render: (row) => {
            const name = row.product_name || row.product_code;
            return el("span", { className: "cell-wrap", text: name, title: name });
          },
        },
        {
          key: "product_category",
          label: "产品分类",
          render: (row) =>
            el("span", { className: "chip", text: row.product_category || "其他" }),
        },
        {
          key: "cost",
          label: "成本（元）",
          align: "num",
          render: (row) => fmtMoney(row.cost),
        },
        {
          key: "share",
          label: "占比",
          align: "num",
          render: (row) => `${row.share}%`,
        },
      ],
      rows: products,
      empty: "该账期暂无产品成本",
    }),
  );

  const topTable = panel(
    "成本最高的实例",
    {
      actions: el("span", {
        className: "muted small",
        text: top.order === "asc" ? "升序" : "降序",
      }),
    },
    dataTable({
      columns: [
        {
          key: "instance_id",
          label: "实例 ID",
          render: (row) =>
            el("span", {
              className: "mono cell-ellipsis",
              text: row.instance_id,
              title: row.instance_id,
            }),
        },
        {
          key: "product_name",
          label: "产品",
          render: (row) => {
            const name = row.product_name || row.product_code;
            return el("span", { className: "cell-wrap", text: name, title: name });
          },
        },
        {
          key: "product_category",
          label: "产品分类",
          render: (row) =>
            el("span", { className: "chip", text: row.product_category || "其他" }),
        },
        {
          key: "cost",
          label: "成本（元）",
          align: "num",
          render: (row) => fmtMoney(row.cost),
        },
      ],
      rows: top.items || [],
      empty: "暂无实例成本数据",
    }),
  );

  return el(
    "div",
    { style: { display: "grid", gap: "16px" } },
    kpis,
    el("div", { className: "grid two" }, composition, categoryPanel),
    productTable,
    topTable,
  );
}

export async function render(view) {
  const state = {
    period: periodDefault(),
    n: 10,
    order: "desc",
    start: daysAgo(29),
    end: isoDate(),
  };

  const summarySlot = el("div", { style: { display: "grid", gap: "16px" } });
  const trendSlot = el("div");

  const periodInput = el("input", {
    type: "month",
    value: state.period,
    "aria-label": "账期",
    onChange: (event) => {
      state.period = event.target.value || state.period;
    },
  });

  const topSelect = el(
    "select",
    { "aria-label": "TopN", onChange: (event) => (state.n = Number(event.target.value)) },
    [10, 20, 50].map((value) =>
      el("option", { value: String(value), selected: value === state.n }, `Top ${value}`),
    ),
  );

  const orderSelect = el(
    "select",
    { "aria-label": "排序", onChange: (event) => (state.order = event.target.value) },
    el("option", { value: "desc", selected: true }, "成本降序"),
    el("option", { value: "asc" }, "成本升序"),
  );

  const applyButton = el(
    "button",
    { className: "btn primary", type: "button", onClick: () => loadSummary() },
    "查询账期",
  );

  const loadSummary = async () => {
    summarySlot.replaceChildren(loadingState());
    try {
      const [summary, top] = await Promise.all([
        api("/bills/summary", { query: { period: state.period } }),
        api("/bills/top-instances", { query: { period: state.period, n: state.n, order: state.order } }),
      ]);
      summarySlot.replaceChildren(summaryView(summary, top));
    } catch (error) {
      summarySlot.replaceChildren(errorState(error, loadSummary));
    }
  };

  const startInput = el("input", {
    type: "date",
    value: state.start,
    max: isoDate(),
    "aria-label": "起始日期",
  });
  const endInput = el("input", {
    type: "date",
    value: state.end,
    max: isoDate(),
    "aria-label": "结束日期",
  });
  const rangeStatus = el("span", { className: "muted small" });

  const loadTrend = async () => {
    state.start = startInput.value || state.start;
    state.end = endInput.value || state.end;
    if (state.start > state.end) {
      trendSlot.replaceChildren(notice("起始日期不能晚于结束日期。"));
      return;
    }
    trendSlot.replaceChildren(loadingState());
    rangeStatus.textContent = "查询中…";
    try {
      const data = await api("/bills/trend", { query: { start: state.start, end: state.end } });
      const total = (data.series || []).reduce((sum, point) => sum + Number(point.cost), 0);
      trendSlot.replaceChildren(lineChart(data.series, { label: "区间成本趋势" }));
      rangeStatus.textContent = `${data.start} ~ ${data.end} · 合计 ¥${fmtMoney(total)} · ${data.series.length} 天`;
    } catch (error) {
      rangeStatus.textContent = "";
      trendSlot.replaceChildren(errorState(error, loadTrend));
    }
  };

  view.append(
    panel(
      "账期概览",
      {
        actions: el(
          "span",
          { className: "muted small" },
          "数据来源：bills 表（已同步账单），金额由后端 Decimal 计算",
        ),
      },
      el(
        "div",
        { className: "toolbar", style: { marginBottom: "14px" } },
        el("label", {}, "账期", periodInput),
        el("label", {}, "实例数量", topSelect),
        el("label", {}, "排序", orderSelect),
        applyButton,
      ),
      summarySlot,
    ),
    panel(
      "成本趋势（自定义区间，最长 366 天）",
      {
        actions: el(
          "div",
          { className: "chip-row" },
          el(
            "button",
            {
              className: "btn small",
              type: "button",
              onClick: () => {
                startInput.value = daysAgo(6);
                endInput.value = isoDate();
                loadTrend();
              },
            },
            "近 7 天",
          ),
          el(
            "button",
            {
              className: "btn small",
              type: "button",
              onClick: () => {
                startInput.value = daysAgo(29);
                endInput.value = isoDate();
                loadTrend();
              },
            },
            "近 30 天",
          ),
        ),
      },
      el(
        "div",
        { className: "toolbar", style: { marginBottom: "14px" } },
        el("label", {}, "开始", startInput),
        el("label", {}, "结束", endInput),
        el("button", { className: "btn", type: "button", onClick: loadTrend }, "查询趋势"),
        rangeStatus,
      ),
      trendSlot,
    ),
  );

  await Promise.all([loadSummary(), loadTrend()]);
}
