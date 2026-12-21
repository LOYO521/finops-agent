/** 总览页：KPI、近 30 天趋势、Top 产品、闲置资源。 */

import { api, fmtMoney, periodDefault } from "../api/client.js";
import { barList, lineChart } from "../components/chart.js";
import { el, panel } from "../components/dom.js";
import { kpiGrid } from "../components/kpi.js";
import { errorState, loadingState, notice } from "../components/state.js";
import { dataTable } from "../components/table.js";

export const meta = {
  title: "总览",
  subtitle: "成本 KPI、近 30 天趋势、Top 产品与闲置资源",
};

function idlePanel(idle) {
  const items = idle?.items ?? [];
  const table = dataTable({
    columns: [
      {
        key: "resource_id",
        label: "资源 ID",
        render: (row) => el("span", { className: "mono", text: row.resource_id }),
      },
      { key: "resource_type", label: "类型" },
      { key: "reason", label: "命中原因" },
      {
        key: "evidence",
        label: "证据",
        render: (row) => {
          const evidence = row.evidence || {};
          const threshold = evidence.threshold;
          const suffix =
            typeof threshold === "boolean" ? `应为 ${threshold}` : `阈值 ${threshold ?? "-"}`;
          return el("span", {
            className: "muted small",
            text: `${evidence.field ?? "-"} = ${evidence.value ?? "-"}（${suffix}）`,
          });
        },
      },
    ],
    rows: items,
    empty: "未发现疑似闲置资源",
  });

  const applied = idle?.rules_applied ?? 0;
  return panel(
    "资源与闲置识别",
    {
      actions: el("span", {
        className: "muted small",
        text: `规则 ${applied} 条 · 命中 ${items.length} 个`,
      }),
    },
    table,
  );
}

function buildOverview(overview, idle) {
  const nodes = [];
  if (!overview.synced) {
    nodes.push(
      notice("当前账期尚未同步账单，KPI 与趋势为空。可执行 make seed 生成演示数据，或 make sync 拉取阿里云账单。"),
    );
  }

  nodes.push(kpiGrid(overview.kpis));

  const trend = panel(
    "近 30 天成本趋势",
    { actions: el("span", { className: "muted small", text: overview.period }) },
    lineChart(overview.trend, { label: "近 30 天成本趋势" }),
  );

  const top = panel(
    "Top 产品（按成本）",
    { actions: el("span", { className: "muted small", text: "单位：元" }) },
    barList(
      (overview.top_products || []).map((item) => ({
        label: item.product_name || item.product_code,
        note: item.product_category || "其他",
        value: Number(item.cost),
        display: `¥${fmtMoney(item.cost)}`,
      })),
      { empty: "暂无产品数据" },
    ),
    el(
      "p",
      { className: "muted small" },
      "占比基于账期总成本，明细可在「账单」页查看。",
    ),
  );

  nodes.push(el("div", { className: "grid two" }, trend, top));
  nodes.push(idlePanel(idle));
  return nodes;
}

export async function render(view) {
  const period = { value: periodDefault() };

  const monthInput = el("input", {
    type: "month",
    value: period.value,
    "aria-label": "账期",
    onChange: (event) => {
      period.value = event.target.value || period.value;
      load();
    },
  });

  const refresh = el("button", { className: "btn", type: "button", onClick: () => load() }, "刷新");

  const body = el("div", { className: "page-body", style: { display: "grid", gap: "16px" } });

  const toolbarPanel = panel(
    "查询条件",
    {
      actions: el(
        "div",
        { className: "chip-row" },
        el("a", { className: "btn small", href: "#/bills" }, "查看账单"),
        el("a", { className: "btn small", href: "#/analysis" }, "Agent 分析"),
      ),
    },
    el(
      "div",
      { className: "toolbar" },
      el("label", {}, "账期", monthInput),
      refresh,
      el("span", { className: "muted small", text: "默认展示上一自然月，与后端 previous_month() 一致。" }),
    ),
  );

  view.append(toolbarPanel, body);

  async function load() {
    body.replaceChildren(loadingState());
    try {
      const [overview, idle] = await Promise.all([
        api("/dashboard/overview", { query: { period: period.value } }),
        api("/resources/idle").catch(() => null),
      ]);
      body.replaceChildren(...buildOverview(overview, idle));
    } catch (error) {
      body.replaceChildren(errorState(error, load));
    }
  }

  await load();
}
