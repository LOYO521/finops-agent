/** 总览页：8 项 KPI、日/周/月趋势与预算线、四维 TopN、成本结构与闲置识别。 */

import { api, fmtMoney, fmtPct, periodDefault } from "../api/client.js";
import { barList, donut, lineChart } from "../components/chart.js";
import { el, panel } from "../components/dom.js";
import { kpiGrid } from "../components/kpi.js";
import { errorState, loadingState, notice } from "../components/state.js";
import { dataTable } from "../components/table.js";

export const meta = {
  title: "总览",
  subtitle: "成本 KPI、日/周/月趋势与预算线、TopN 排名、成本结构与闲置识别（账单 T+1）",
};

const GRANULARITY_LABELS = { day: "按日", week: "按周", month: "按月" };
const DIMENSION_LABELS = {
  product: "产品",
  cost_center: "成本中心",
  tag: "标签",
  region: "地域",
};

function field(label, control, title = "") {
  return el(
    "div",
    { className: "field", title: title || undefined },
    el("span", { text: label }),
    control,
  );
}

function idlePanel(idle) {
  const items = idle?.items ?? [];
  const table = dataTable({
    columns: [
      {
        key: "resource_id",
        label: "资源 ID",
        render: (row) =>
          el("span", {
            className: "mono cell-ellipsis",
            title: row.resource_id || "",
            text: row.resource_id || "-",
          }),
      },
      { key: "resource_type", label: "类型" },
      {
        key: "reason",
        label: "命中原因",
        render: (row) =>
          el("span", { className: "cell-wrap", title: row.reason || "", text: row.reason || "-" }),
      },
      {
        key: "evidence",
        label: "证据",
        render: (row) => {
          const evidence = row.evidence || {};
          const threshold = evidence.threshold;
          const suffix =
            typeof threshold === "boolean" ? `应为 ${threshold}` : `阈值 ${threshold ?? "-"}`;
          return el("span", {
            className: "muted small cell-wrap",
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

function topItems(overview) {
  const items = overview.top_items || [];
  if (items.length) return items;
  return (overview.top_products || []).map((item) => ({
    key: item.product_code,
    label: item.product_name || item.product_code,
    cost: item.cost,
    share: item.share,
  }));
}

function buildOverview(overview, idle, state) {
  const nodes = [];
  const cutoffText = overview.data_cutoff
    ? `数据截止 ${overview.data_cutoff}（账单 T+1）`
    : "暂无账单数据";

  if (!overview.synced) {
    nodes.push(
      notice(
        "当前账期尚未同步账单，KPI 与趋势为空。可执行 make seed 生成演示数据，或 make sync 拉取阿里云账单。",
      ),
    );
  }

  nodes.push(kpiGrid(overview.kpis));

  const granularityLabel = GRANULARITY_LABELS[overview.granularity] || "按日";
  const trendTitle = `${granularityLabel}成本趋势`;
  const budgetNote = overview.budget_line
    ? el(
        "div",
        {
          className: "muted small",
          text: `预算线 = 当前粒度单桶预算 ¥${fmtMoney(overview.budget_line)}（按成本中心月预算折算；可在 Agent 分析页「预算与告警」配置）`,
        },
      )
    : el(
        "div",
        {
          className: "muted small",
          text: "未设置成本中心预算，未绘制预算线；可在 Agent 分析页「预算与告警」中配置。",
        },
      );
  const trend = panel(
    trendTitle,
    {
      actions: el("span", { className: "muted small", text: `${overview.period} · ${cutoffText}` }),
    },
    lineChart(overview.trend, { label: trendTitle, budgetLine: overview.budget_line }),
    budgetNote,
  );

  const structureRows = (overview.cost_structure || []).map((item) => ({
    label: item.label || item.charge_type,
    value: Number(item.cost),
    display: `¥${fmtMoney(item.cost)}`,
  }));
  const structure = panel(
    "成本结构（按付费方式）",
    { actions: el("span", { className: "muted small", text: "按量 / 包年包月 / 抢占式" }) },
    donut(structureRows),
    el("p", {
      className: "muted small",
      text: "占比按账期总成本计算；种子数据以按量付费为主，真实账单计费方式以云上返回为准。",
    }),
  );

  nodes.push(el("div", { className: "grid two" }, trend, structure));

  const dimension = overview.dimension || state.dimension;
  const dimensionLabel = DIMENSION_LABELS[dimension] || dimension;
  const topTitle =
    dimension === "tag"
      ? `Top${state.n} 标签（标签键 ${state.tagKey}）`
      : `Top${state.n} ${dimensionLabel}（按成本）`;
  const top = panel(
    topTitle,
    { actions: el("span", { className: "muted small", text: "单位：元" }) },
    barList(
      topItems(overview).map((item) => ({
        label: item.label || item.key,
        note: `占比 ${fmtPct(item.share)}`,
        value: Number(item.cost),
        display: `¥${fmtMoney(item.cost)}`,
      })),
      { empty: `暂无${dimensionLabel}数据` },
    ),
    el("p", {
      className: "muted small",
      text:
        dimension === "tag"
          ? `标签维度按标签键 ${state.tagKey} 归集，缺失该标签的成本归入「未分配」。`
          : "占比基于账期总成本，明细可在「账单」页查看，按成本中心下钻可到「成本中心」页。",
    }),
  );
  nodes.push(top);

  nodes.push(idlePanel(idle));
  return nodes;
}

export async function render(view) {
  const state = {
    period: periodDefault(),
    granularity: "day",
    dimension: "product",
    tagKey: "department",
    n: 5,
  };

  const status = el("span", { className: "muted small" });
  const body = el("div", { className: "page-body", style: { display: "grid", gap: "16px" } });

  const monthInput = el("input", {
    type: "month",
    value: state.period,
    "aria-label": "账期",
    onChange: (event) => {
      state.period = event.target.value || state.period;
      load();
    },
  });

  const granularitySelect = el(
    "select",
    {
      "aria-label": "趋势粒度",
      onChange: (event) => {
        state.granularity = event.target.value || "day";
        load();
      },
    },
    el("option", { value: "day", text: "按日" }),
    el("option", { value: "week", text: "按周" }),
    el("option", { value: "month", text: "按月" }),
  );
  granularitySelect.value = state.granularity;

  const dimensionSelect = el(
    "select",
    {
      "aria-label": "TopN 维度",
      onChange: (event) => {
        state.dimension = event.target.value || "product";
        load();
      },
    },
    el("option", { value: "product", text: "产品" }),
    el("option", { value: "cost_center", text: "成本中心" }),
    el("option", { value: "tag", text: "标签" }),
    el("option", { value: "region", text: "地域" }),
  );
  dimensionSelect.value = state.dimension;

  const tagKeyInput = el("input", {
    type: "text",
    value: state.tagKey,
    "aria-label": "标签键",
    title: "仅 TopN 维度为「标签」时生效；缺失该标签的成本归入未分配",
    style: { width: "130px" },
    onChange: (event) => {
      state.tagKey = event.target.value.trim() || "department";
      tagKeyInput.value = state.tagKey;
      if (state.dimension === "tag") load();
    },
  });

  const topNSelect = el(
    "select",
    {
      "aria-label": "TopN 数量",
      onChange: (event) => {
        state.n = Number(event.target.value) || 5;
        load();
      },
    },
    el("option", { value: "5", text: "Top 5" }),
    el("option", { value: "10", text: "Top 10" }),
    el("option", { value: "20", text: "Top 20" }),
  );
  topNSelect.value = String(state.n);

  const refresh = el("button", { className: "btn", type: "button", onClick: () => load() }, "刷新");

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
      field("账期", monthInput),
      field("趋势粒度", granularitySelect),
      field("TopN 维度", dimensionSelect),
      field("标签键", tagKeyInput, "仅 TopN 维度为标签时生效"),
      field("TopN 数量", topNSelect),
      refresh,
      status,
      el("span", {
        className: "muted small",
        text: "默认展示上一自然月；账单 T+1，页面标注最近账单日期。",
      }),
    ),
  );

  view.append(toolbarPanel, body);

  async function load() {
    body.replaceChildren(loadingState());
    status.textContent = "";
    try {
      const [overview, idle] = await Promise.all([
        api("/dashboard/overview", {
          query: {
            period: state.period,
            granularity: state.granularity,
            dimension: state.dimension,
            tag_key: state.tagKey,
            n: state.n,
          },
        }),
        api("/resources/idle").catch(() => null),
      ]);
      body.replaceChildren(...buildOverview(overview, idle, state));
      status.textContent = overview.data_cutoff
        ? `数据截止 ${overview.data_cutoff}（账单 T+1）`
        : "暂无账单数据";
    } catch (error) {
      status.textContent = "";
      body.replaceChildren(errorState(error, load));
    }
  }

  await load();
}
