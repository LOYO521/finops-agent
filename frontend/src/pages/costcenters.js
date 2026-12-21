/** 成本中心页：CostCenter → AppCode → 产品，当天与当月消费。 */

import { api, currentPeriod, fmtMoney, fmtPct, isoDate } from "../api/client.js";
import { donut } from "../components/chart.js";
import { el, panel } from "../components/dom.js";
import { kpiCard } from "../components/kpi.js";
import { emptyState, errorState, loadingState, notice } from "../components/state.js";
import { dataTable } from "../components/table.js";

export const meta = {
  title: "成本中心",
  subtitle: "按 CostCenter → AppCode → 产品 拆分账单，查看当天与当月消费与未分配成本治理",
};

const UNALLOCATED = "__UNALLOCATED__";

const PRODUCT_LABELS = {
  ecs: "云服务器 ECS",
  bailian: "大模型服务平台百炼",
  sfm: "大模型服务平台百炼",
  rds: "云数据库 RDS",
  oss: "对象存储",
  eip: "弹性公网 IP",
  slb: "负载均衡 SLB",
  sls: "日志服务",
  xtrace: "应用实时监控服务",
  agentteams: "智能体构建和治理平台 AgentCore",
  lingma: "Qoder CN",
};

function productLabel(code) {
  return PRODUCT_LABELS[code] || code;
}

function productChips(codes, names = [], categories = []) {
  if (!codes?.length) return el("span", { className: "muted small", text: "-" });
  return el(
    "div",
    { className: "chip-row" },
    codes.map((code, index) =>
      el("span", {
        className: "chip",
        text: names[index] || productLabel(code),
        title: `产品分类：${categories[index] || "其他"}`,
      }),
    ),
  );
}

function centerLabel(value) {
  return value === UNALLOCATED ? "未分配" : value;
}

function snapshotChip(inSnapshot) {
  return inSnapshot
    ? el("span", { className: "chip ok", text: "在资源快照中 · 可治理" })
    : el("span", { className: "chip warn", text: "无资源快照" });
}

function unallocatedTable(items) {
  if (!items?.length) return null;
  return dataTable({
    columns: [
      {
        key: "product_name",
        label: "产品",
        render: (row) =>
          el("span", { className: "chip", text: row.product_name || productLabel(row.product_code) }),
      },
      {
        key: "product_category",
        label: "产品分类",
        render: (row) => el("span", { className: "chip", text: row.product_category || "其他" }),
      },
      {
        key: "instance_id",
        label: "实例",
        render: (row) =>
          row.instance_id
            ? el("span", { className: "mono", text: row.instance_id })
            : el("span", { className: "muted small", text: "账户级（无实例）" }),
      },
      {
        key: "day_cost",
        label: "当天消费（元）",
        align: "num",
        render: (row) => fmtMoney(row.day_cost),
      },
      {
        key: "month_cost",
        label: "当月消费（元）",
        align: "num",
        render: (row) => fmtMoney(row.month_cost),
      },
      { key: "share", label: "占当月总成本", align: "num", render: (row) => fmtPct(row.share, 1) },
      { key: "in_snapshot", label: "治理入口", render: (row) => snapshotChip(row.in_snapshot) },
    ],
    rows: items,
    empty: "本月暂无未分配成本",
  });
}

function buildView(data) {
  const centers = data.cost_centers || [];
  const named = centers.filter((item) => item.cost_center !== UNALLOCATED);
  const appCount = named.reduce((sum, item) => sum + item.app_code_count, 0);
  const unallocatedMonth = Number(data.unallocated_month) || 0;
  const unallocatedDay = Number(data.unallocated_day) || 0;

  const kpis = el(
    "div",
    { className: "grid kpis" },
    kpiCard({ label: "成本中心", value: String(named.length), unit: "个" }),
    kpiCard({ label: "AppCode", value: String(appCount), unit: "个" }),
    kpiCard({ label: `${data.date} 当天消费`, value: fmtMoney(data.total_day), unit: "元" }),
    kpiCard({ label: `${data.period} 当月消费`, value: fmtMoney(data.total_month), unit: "元" }),
  );

  const donutView = named.length
    ? donut(
        named.map((item) => ({
          label: centerLabel(item.cost_center),
          value: Number(item.month_cost),
          display: `¥${fmtMoney(item.month_cost)}`,
        })),
      )
    : emptyState("本月暂无已打 CostCenter 标签的账单");

  const overview = dataTable({
    columns: [
      {
        key: "cost_center",
        label: "成本中心",
        render: (row) => el("span", { className: "mono", text: centerLabel(row.cost_center) }),
      },
      { key: "app_code_count", label: "AppCode 数", align: "num" },
      {
        key: "products",
        label: "涉及产品",
        render: (row) => productChips(row.products, row.product_names, row.product_categories),
      },
      {
        key: "day_cost",
        label: "当天消费（元）",
        align: "num",
        render: (row) => fmtMoney(row.day_cost),
      },
      {
        key: "month_cost",
        label: "当月消费（元）",
        align: "num",
        render: (row) => fmtMoney(row.month_cost),
      },
    ],
    rows: centers,
    empty: "该账期没有可归集的成本数据",
  });

  const detailRows = [];
  for (const center of centers) {
    for (const app of center.app_codes || []) {
      for (const product of app.products || []) {
        detailRows.push({
          cost_center: center.cost_center,
          app_code: app.app_code,
          app_day_cost: app.day_cost,
          app_month_cost: app.month_cost,
          product_code: product.product_code,
          product_name: product.product_name || productLabel(product.product_code),
          product_category: product.product_category || "其他",
          day_cost: product.day_cost,
          month_cost: product.month_cost,
          share: product.share,
        });
      }
    }
  }

  const detail = dataTable({
    columns: [
      {
        key: "cost_center",
        label: "成本中心",
        render: (row) => el("span", { className: "mono", text: centerLabel(row.cost_center) }),
      },
      {
        key: "app_code",
        label: "AppCode",
        render: (row) =>
          el(
            "span",
            {},
            el("strong", { text: row.app_code === UNALLOCATED ? "未分配" : row.app_code }),
            el("span", {
              className: "muted small",
              text: `  ¥${fmtMoney(row.app_month_cost)}`,
              style: { marginLeft: "8px" },
            }),
          ),
      },
      {
        key: "product_name",
        label: "产品",
        render: (row) => el("span", { className: "chip", text: row.product_name }),
      },
      {
        key: "product_category",
        label: "产品分类",
        render: (row) => el("span", { className: "chip", text: row.product_category }),
      },
      {
        key: "day_cost",
        label: "当天消费（元）",
        align: "num",
        render: (row) => fmtMoney(row.day_cost),
      },
      {
        key: "month_cost",
        label: "当月消费（元）",
        align: "num",
        render: (row) => fmtMoney(row.month_cost),
      },
      {
        key: "share",
        label: "占 AppCode 比例",
        align: "num",
        render: (row) => fmtPct(row.share, 1),
      },
    ],
    rows: detailRows,
    empty: "暂无 AppCode 产品明细",
  });

  const unallocatedItems = data.unallocated_items || [];
  const hasUnallocated = unallocatedMonth > 0 || unallocatedDay > 0;
  const unallocatedPanel = panel(
    "未分配与计算口径",
    {
      actions: hasUnallocated
        ? el("a", { className: "btn small", href: "#/resources" }, "去资源标签页治理")
        : null,
    },
    notice(
      hasUnallocated
        ? `有 ¥${fmtMoney(unallocatedMonth)}（当天 ¥${fmtMoney(unallocatedDay)}）的账单未携带 ` +
            `CostCenter/AppCode 分账标签且资源快照也无法补全，已归入「未分配」。` +
            `「在资源快照中」的条目可在资源标签页选中对应实例补齐 CostCenter / AppCode 标签，` +
            `修复本地快照后本页立即生效；其余条目需在阿里云控制台打标签后重新同步账单。`
        : "所有账单均已携带 CostCenter/AppCode 标签（含资源快照标签兜底），无未分配成本。",
    ),
    unallocatedTable(unallocatedItems),
    el(
      "ul",
      { className: "muted small" },
      el("li", {
        text: "成本中心与 AppCode 优先取账单分账标签；账单缺失时按 instance_id 用资源快照标签自动兜底，标签键大小写/下划线不敏感（cost_center 命中 CostCenter）。",
      }),
      el("li", {
        text: "仍未带上 CostCenter 标签的账单进入「未分配」并按产品/实例拆解，资源标签页修复本地快照后本页立即生效。",
      }),
      el("li", { text: "当天消费 = 统计日期所在日账单；当月消费 = 整个账期账单。" }),
      el("li", {
        text: "产品分类按阿里云帮助中心「官方文档 → 全部产品文档」一级分类映射，未收录产品归入「其他」。",
      }),
      el("li", { text: "金额由后端 Decimal 聚合，与 bills/summary 总额严格一致。" }),
    ),
  );

  return el(
    "div",
    { style: { display: "grid", gap: "16px" } },
    kpis,
    el(
      "div",
      { className: "grid two" },
      panel("成本中心当月构成", {}, donutView),
      unallocatedPanel,
    ),
    panel(
      "成本中心总览（按当月消费降序）",
      { actions: el("span", { className: "muted small", text: `${data.period} · ${data.date}` }) },
      overview,
    ),
    panel(
      "AppCode 产品明细（当天 / 当月）",
      {
        actions: el("span", {
          className: "muted small",
          text: `维度：${data.cost_center_key} → ${data.app_code_key} → 产品`,
        }),
      },
      detail,
    ),
  );
}

export async function render(view) {
  const state = {
    period: currentPeriod(),
    day: isoDate(),
    costCenterKey: "cost_center",
    appCodeKey: "app_code",
  };

  const body = el("div", { style: { display: "grid", gap: "16px" } });
  const status = el("span", { className: "muted small" });

  const periodInput = el("input", {
    type: "month",
    value: state.period,
    "aria-label": "账期",
    onChange: (event) => {
      state.period = event.target.value || state.period;
    },
  });

  const dayInput = el("input", {
    type: "date",
    value: state.day,
    "aria-label": "统计日期",
    onChange: (event) => {
      state.day = event.target.value || state.day;
    },
  });

  const costCenterKeyInput = el("input", {
    type: "text",
    value: state.costCenterKey,
    "aria-label": "成本中心标签键",
    title: "默认 cost_center，大小写/下划线不敏感，自动匹配 CostCenter 等写法",
    style: { width: "130px" },
    onChange: (event) => {
      state.costCenterKey = event.target.value.trim() || "cost_center";
    },
  });

  const appCodeKeyInput = el("input", {
    type: "text",
    value: state.appCodeKey,
    "aria-label": "AppCode 标签键",
    title: "默认 app_code，大小写/下划线不敏感，自动匹配 AppCode 等写法",
    style: { width: "120px" },
    onChange: (event) => {
      state.appCodeKey = event.target.value.trim() || "app_code";
    },
  });

  async function load() {
    body.replaceChildren(loadingState());
    try {
      const data = await api("/tags/cost-centers", {
        query: {
          period: state.period,
          day: state.day,
          cost_center_key: state.costCenterKey,
          app_code_key: state.appCodeKey,
        },
      });
      body.replaceChildren(buildView(data));
      status.textContent = `${data.period} · 当天 ${data.date}`;
    } catch (error) {
      body.replaceChildren(errorState(error, load));
      status.textContent = "";
    }
  }

  view.append(
    panel(
      "查询条件",
      {
        actions: el(
          "span",
          { className: "muted small" },
          "计算口径：账单标签优先，缺失时用资源快照标签兜底；标签键大小写/下划线不敏感",
        ),
      },
      el(
        "div",
        { className: "toolbar" },
        el("label", {}, "账期", periodInput),
        el("label", {}, "统计日期", dayInput),
        el("label", {}, "成本中心标签键", costCenterKeyInput),
        el("label", {}, "AppCode 标签键", appCodeKeyInput),
        el("button", { className: "btn primary", type: "button", onClick: load }, "查询成本中心"),
        status,
      ),
    ),
    body,
  );

  await load();
}
