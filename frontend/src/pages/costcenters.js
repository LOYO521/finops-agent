/** 成本中心页：五级下钻（成本中心 → 项目 → 应用 → 环境 → 实例），左树右表 + 面包屑。 */

import { api, currentPeriod, fmtMoney, fmtPct, isoDate } from "../api/client.js";
import { donut } from "../components/chart.js";
import { el, panel } from "../components/dom.js";
import { kpiCard } from "../components/kpi.js";
import { emptyState, errorState, loadingState, notice } from "../components/state.js";
import { dataTable } from "../components/table.js";

export const meta = {
  title: "成本中心",
  subtitle:
    "五级下钻：成本中心 → 项目 → 应用 → 环境 → 实例，查看本月/环比/同比/预算达成率/资源数与利用率",
};

const UNALLOCATED = "__UNALLOCATED__";

const LEVEL_LABELS = {
  cost_center: "成本中心",
  project: "项目",
  app: "应用",
  env: "环境",
  instance: "实例",
};

const LEVEL_SHORT = {
  cost_center: "成本",
  project: "项目",
  app: "应用",
  env: "环境",
  instance: "实例",
};

const CHARGE_TYPE_LABELS = {
  postpaid: "按量付费",
  prepaid: "包年包月",
  spot: "抢占式",
};

const PRODUCT_LABELS = {
  agentteams: "智能体构建和治理平台 AgentCore",
  sfm: "大模型服务平台百炼",
  bailian: "大模型服务平台百炼",
  sls: "日志服务",
  xtrace: "应用实时监控服务",
  oss: "对象存储",
  ecs: "云服务器 ECS",
  lingma: "Qoder CN",
  cms: "云监控",
  prometheus: "云监控",
  fc: "函数计算",
  mns: "云消息队列 MQ",
  domain: "域名与网站",
  cdt: "云数据传输",
  rds: "云数据库 RDS",
  eip: "弹性公网 IP",
  slb: "负载均衡 SLB",
};

function productLabel(code, name) {
  const cloudName = String(name || "").trim();
  if (cloudName) return cloudName;
  if (!code) return "未知产品";
  return PRODUCT_LABELS[code] || code;
}

function chargeLabel(code) {
  return CHARGE_TYPE_LABELS[code] || code || "-";
}

function pctOrDash(value, digits = 1) {
  if (value === null || value === undefined || value === "") return "-";
  return fmtPct(value, digits);
}

function pctVariant(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "muted-tag";
  if (number >= 100) return "bad";
  if (number >= 80) return "warn";
  return "ok";
}

function lastDayOf(period) {
  const [year, month] = String(period).split("-").map(Number);
  const last = new Date(year, month, 0).getDate();
  return `${period}-${`${last}`.padStart(2, "0")}`;
}

function field(label, control) {
  return el("div", { className: "field" }, el("span", { text: label }), control);
}

function centerLabel(value) {
  return value === UNALLOCATED ? "未分配" : value;
}

function nodeLabel(node) {
  if (node.level === "instance") {
    return node.instance_id || "账户级（无实例）";
  }
  return node.key === UNALLOCATED ? "未分配" : node.name || node.key || "-";
}

function nodePath(node, parentPath) {
  return parentPath
    ? `${parentPath}/${node.level}:${node.key}`
    : `${node.level}:${node.key}`;
}

function buildIndex(roots) {
  const map = new Map();
  function walk(node, parentPath, ancestors) {
    const path = nodePath(node, parentPath);
    map.set(path, { node, path, parentPath, ancestors });
    for (const child of node.children || []) {
      walk(child, path, [...ancestors, path]);
    }
  }
  for (const root of roots || []) walk(root, "", []);
  return map;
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

function snapshotChip(inSnapshot) {
  return inSnapshot
    ? el("span", { className: "chip ok", text: "在资源快照中 · 可治理" })
    : el("span", { className: "chip warn", text: "无资源快照" });
}

function unallocatedTable(items) {
  if (!items?.length) return null;
  return dataTable({
    className: "unallocated-table",
    columns: [
      {
        key: "product_name",
        label: "产品",
        render: (row) =>
          el("span", {
            className: "chip",
            text: row.product_name || productLabel(row.product_code),
          }),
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
            ? el("span", {
                className: "mono cell-ellipsis wide",
                title: row.instance_id,
                text: row.instance_id,
              })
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

function buildView(data, state) {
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
    kpiCard({ label: `${data.date} 当天消费`, value: data.total_day, unit: "元" }),
    kpiCard({ label: `${data.period} 当月消费`, value: data.total_month, unit: "元" }),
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
        ? `有 ¥${fmtMoney(unallocatedMonth)}（当天 ¥${fmtMoney(unallocatedDay)}）的账单缺少分账标签且资源快照也无法补全，已归入「未分配」。` +
            `「在资源快照中」的条目可在资源标签页选中对应实例补齐 CostCenter / Project / AppCode / Environment 标签，` +
            `修复本地快照后本页立即生效；其余条目需在阿里云控制台打标签后重新同步账单。`
        : "所有账单均已携带分账标签（含资源快照标签兜底），无未分配成本。",
    ),
    unallocatedTable(unallocatedItems),
    el(
      "ul",
      { className: "muted small" },
      el("li", {
        text: "五级下钻路径：成本中心（cost_center）→ 项目（project）→ 应用（app_code）→ 环境（env）→ 实例；各层级缺失标签分别归入「未分配」。",
      }),
      el("li", {
        text: "成本中心与 AppCode 等标签优先取账单分账标签；账单缺失时按 instance_id 用资源快照标签自动兜底，标签键大小写/下划线不敏感。",
      }),
      el("li", {
        text: "预算达成率仅在成本中心 / 项目层级按预算（scope_type + scope_value + 当前账期）匹配；资源数为子树命中资源快照的实例数，利用率为其 cpu_avg_pct 均值，无指标显示「-」。",
      }),
      el("li", { text: "当天消费 = 统计日期所在日账单；当月消费 = 整个账期账单。" }),
      el("li", { text: "金额由后端 Decimal 聚合，与 bills/summary 总额严格一致。" }),
    ),
  );

  /* ---------------- 五级下钻树与详情 ---------------- */
  const roots = data.tree || [];
  const index = buildIndex(roots);

  if (!state.selectedPath || !index.has(state.selectedPath)) {
    state.selectedPath = roots.length ? nodePath(roots[0], "") : "";
  }
  const selectedEntry = index.get(state.selectedPath);
  if (selectedEntry) {
    for (const ancestor of selectedEntry.ancestors) state.expanded.add(ancestor);
    state.expanded.add(state.selectedPath);
  }

  const treeSlot = el("div", { className: "tree tree-drill" });
  const detailSlot = el("div", { className: "cc-detail" });

  function toggleExpand(path) {
    if (state.expanded.has(path)) state.expanded.delete(path);
    else state.expanded.add(path);
    renderTree();
  }

  function selectNode(path) {
    if (!index.has(path)) return;
    state.selectedPath = path;
    const entry = index.get(path);
    for (const ancestor of entry.ancestors) state.expanded.add(ancestor);
    if ((entry.node.children || []).length) state.expanded.add(path);
    renderTree();
    renderDetail();
  }

  function renderTree() {
    treeSlot.replaceChildren();
    if (!roots.length) {
      treeSlot.append(emptyState("该账期暂无可下钻的成本树数据"));
      return;
    }
    function renderNode(node, parentPath) {
      const path = nodePath(node, parentPath);
      const hasChildren = (node.children || []).length > 0;
      const expanded = state.expanded.has(path);
      const selected = state.selectedPath === path;
      const toggle = hasChildren
        ? el(
            "button",
            {
              className: "tree-toggle",
              type: "button",
              title: expanded ? "收起" : "展开",
              "aria-label": expanded ? "收起" : "展开",
              onClick: (event) => {
                event.stopPropagation();
                toggleExpand(path);
              },
            },
            expanded ? "▾" : "▸",
          )
        : el("span", { className: "tree-toggle placeholder", text: "▸" });
      const row = el(
        "div",
        {
          className: `tree-row${selected ? " selected" : ""}`,
          dataset: { path },
          title: `${LEVEL_LABELS[node.level] || node.level} · ${nodeLabel(node)} · 本月 ¥${fmtMoney(node.month_cost)}`,
          onClick: () => selectNode(path),
        },
        toggle,
        el("span", {
          className: `tree-level lv-${node.level}`,
          title: LEVEL_LABELS[node.level] || node.level,
          text: LEVEL_SHORT[node.level] || node.level,
        }),
        el("span", { className: "tree-label", text: nodeLabel(node) }),
        el("span", { className: "tree-cost", text: `¥${fmtMoney(node.month_cost)}` }),
      );
      const wrap = el("div", { className: "tree-node" }, row);
      if (hasChildren && expanded) {
        const childrenBox = el("div", { className: "tree-children" });
        for (const child of node.children) {
          childrenBox.append(renderNode(child, path));
        }
        wrap.append(childrenBox);
      }
      return wrap;
    }
    for (const root of roots) treeSlot.append(renderNode(root, ""));
  }

  function metricCard(label, value, hint = "") {
    return el(
      "div",
      { className: "mini-card" },
      el("div", { className: "kpi-label", text: label }),
      el("div", { className: "mini-value", text: value }),
      hint ? el("div", { className: "mini-hint", text: hint }) : null,
    );
  }

  function renderDetail() {
    const entry = index.get(state.selectedPath);
    if (!entry) {
      detailSlot.replaceChildren(emptyState("请在左侧树中选择一个节点"));
      return;
    }
    const { node, path, ancestors } = entry;

    const crumbs = [];
    for (const ancestorPath of ancestors) {
      const ancestorEntry = index.get(ancestorPath);
      if (!ancestorEntry) continue;
      crumbs.push(
        el(
          "button",
          {
            className: "crumb-btn",
            type: "button",
            title: `${LEVEL_LABELS[ancestorEntry.node.level] || ancestorEntry.node.level} · ${nodeLabel(ancestorEntry.node)}`,
            onClick: () => selectNode(ancestorPath),
          },
          `${LEVEL_LABELS[ancestorEntry.node.level] || ancestorEntry.node.level}：${nodeLabel(ancestorEntry.node)}`,
        ),
        el("span", { className: "crumb-sep", text: "›", "aria-hidden": "true" }),
      );
    }
    crumbs.push(
      el("span", {
        className: "crumb-current",
        text: `${LEVEL_LABELS[node.level] || node.level}：${nodeLabel(node)}`,
      }),
    );
    const breadcrumb = el("div", { className: "breadcrumb", "aria-label": "下钻路径" }, crumbs);

    const headerBits = [
      el("span", { className: "tag tech", text: LEVEL_LABELS[node.level] || node.level }),
      el("strong", { className: "cc-node-name", text: nodeLabel(node) }),
    ];
    if (node.level === "instance") {
      headerBits.push(
        el("span", { className: "chip", text: productLabel(node.product_code, node.product_name) }),
      );
      if (node.charge_type) {
        headerBits.push(el("span", { className: "chip", text: chargeLabel(node.charge_type) }));
      }
      if (node.instance_id) {
        headerBits.push(
          el("span", {
            className: "mono cell-ellipsis wide",
            title: node.instance_id,
            text: node.instance_id,
          }),
        );
      } else {
        headerBits.push(el("span", { className: "muted small", text: "账户级（无实例）" }));
      }
    }
    const header = el("div", { className: "cc-node-head" }, headerBits);

    const budgetHint = node.budget_amount
      ? `预算 ¥${fmtMoney(node.budget_amount)}`
      : "未设置预算（仅成本中心/项目）";
    const hasBudgetUsage =
      node.budget_usage_pct !== null &&
      node.budget_usage_pct !== undefined &&
      node.budget_usage_pct !== "";
    const budgetCard = el(
      "div",
      { className: "mini-card" },
      el("div", { className: "kpi-label", text: "预算达成率" }),
      el(
        "div",
        { className: "mini-value" },
        hasBudgetUsage
          ? el("span", {
              className: `tag ${pctVariant(node.budget_usage_pct)}`,
              text: pctOrDash(node.budget_usage_pct),
            })
          : el("span", { className: "muted small", text: "-" }),
      ),
      el("div", { className: "mini-hint", text: budgetHint }),
    );

    const metrics = el(
      "div",
      { className: "mini-grid" },
      metricCard("本月成本", `¥${fmtMoney(node.month_cost)}`, `上月 ¥${fmtMoney(node.prev_month_cost)}`),
      metricCard("当日成本", `¥${fmtMoney(node.day_cost)}`, `统计日期 ${data.date}`),
      metricCard("上月成本", `¥${fmtMoney(node.prev_month_cost)}`, `环比 ${pctOrDash(node.mom_pct)}`),
      metricCard("去年同月", `¥${fmtMoney(node.last_year_cost)}`, `同比 ${pctOrDash(node.yoy_pct)}`),
      metricCard("环比", pctOrDash(node.mom_pct), "相对上一自然月"),
      metricCard("同比", pctOrDash(node.yoy_pct), "相对去年同月"),
      budgetCard,
      metricCard(
        "资源数与利用率",
        `${node.resource_count ?? 0} 个`,
        `平均利用率 ${pctOrDash(node.utilization_pct)}`,
      ),
    );

    const children = node.children || [];
    let childrenNode;
    if (children.length) {
      childrenNode = dataTable({
        className: "cc-children",
        columns: [
          {
            key: "child",
            label: "子节点",
            render: (row) => {
              const childPath = nodePath(row, path);
              const nameNode =
                row.level === "instance"
                  ? el("span", {
                      className: "mono cell-ellipsis",
                      title: nodeLabel(row),
                      text: nodeLabel(row),
                    })
                  : el(
                      "button",
                      {
                        className: "link-btn",
                        type: "button",
                        title: `下钻到 ${LEVEL_LABELS[row.level] || row.level}：${nodeLabel(row)}`,
                        onClick: () => selectNode(childPath),
                      },
                      nodeLabel(row),
                    );
              const lines = [
                el(
                  "div",
                  { className: "cc-child-main" },
                  el("span", {
                    className: "tag tech",
                    text: LEVEL_LABELS[row.level] || row.level,
                  }),
                  nameNode,
                ),
              ];
              if (row.level === "instance") {
                const meta = [productLabel(row.product_code, row.product_name)];
                if (row.charge_type) meta.push(chargeLabel(row.charge_type));
                lines.push(el("div", { className: "muted small", text: meta.join(" · ") }));
              }
              return el("div", { className: "cc-child-cell" }, lines);
            },
          },
          {
            key: "month_cost",
            label: "本月成本",
            align: "num",
            render: (row) => `¥${fmtMoney(row.month_cost)}`,
          },
          {
            key: "day_cost",
            label: "当日成本",
            align: "num",
            render: (row) => `¥${fmtMoney(row.day_cost)}`,
          },
          {
            key: "mom_pct",
            label: "环比",
            align: "num",
            render: (row) => pctOrDash(row.mom_pct),
          },
          {
            key: "yoy_pct",
            label: "同比",
            align: "num",
            render: (row) => pctOrDash(row.yoy_pct),
          },
          {
            key: "budget_usage_pct",
            label: "预算达成率",
            align: "num",
            render: (row) => {
              const hasValue =
                row.budget_usage_pct !== null &&
                row.budget_usage_pct !== undefined &&
                row.budget_usage_pct !== "";
              if (!hasValue) return el("span", { className: "muted small", text: "-" });
              return el("span", {
                className: `tag ${pctVariant(row.budget_usage_pct)}`,
                text: pctOrDash(row.budget_usage_pct),
                title: row.budget_amount
                  ? `预算 ¥${fmtMoney(row.budget_amount)}`
                  : undefined,
              });
            },
          },
          {
            key: "resource_count",
            label: "资源数",
            align: "num",
            render: (row) => String(row.resource_count ?? 0),
          },
          {
            key: "utilization_pct",
            label: "利用率",
            align: "num",
            render: (row) => pctOrDash(row.utilization_pct),
          },
        ],
        rows: children,
        empty: "暂无下级节点",
      });
    } else {
      childrenNode = emptyState(
        node.level === "instance" ? "该节点为实例级，无下级明细" : "该节点暂无下级明细",
      );
    }

    detailSlot.replaceChildren(
      breadcrumb,
      header,
      metrics,
      el("div", { className: "subsection-title", text: "下级节点（按本月成本降序）" }),
      childrenNode,
    );
  }

  renderTree();
  renderDetail();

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
      "五级成本下钻（成本中心 → 项目 → 应用 → 环境 → 实例）",
      {
        actions: el("span", {
          className: "muted small",
          text: `${data.period} · 统计日期 ${data.date}`,
        }),
      },
      el(
        "div",
        { className: "grid split cc-drill" },
        el("div", { className: "cc-tree-pane" }, treeSlot),
        detailSlot,
      ),
      el("p", {
        className: "muted small",
        text: "左树右表：点击左侧节点更新右侧 8 项指标与子节点明细；实例 ID 过长时自动截断，悬停查看完整值。",
      }),
    ),
    el(
      "details",
      { className: "details-box" },
      el("summary", { text: "兼容视图：成本中心 / AppCode / 产品明细（旧两级口径）" }),
      el(
        "div",
        { className: "stack-gap", style: { marginTop: "10px" } },
        panel("成本中心总览（按当月消费降序）", {}, overview),
        panel("AppCode 产品明细（当天 / 当月）", {}, detail),
      ),
    ),
  );
}

export async function render(view) {
  const initialPeriod = currentPeriod();
  const today = isoDate();
  const state = {
    period: initialPeriod,
    day: today.startsWith(`${initialPeriod}-`) ? today : lastDayOf(initialPeriod),
    costCenterKey: "cost_center",
    projectKey: "project",
    appCodeKey: "app_code",
    envKey: "env",
    selectedPath: "",
    expanded: new Set(),
  };

  const body = el("div", { style: { display: "grid", gap: "16px" } });
  const status = el("span", { className: "muted small" });

  function syncDayBounds() {
    const first = `${state.period}-01`;
    const last = lastDayOf(state.period);
    dayInput.min = first;
    dayInput.max = last;
    if (
      !state.day ||
      !state.day.startsWith(`${state.period}-`) ||
      state.day < first ||
      state.day > last
    ) {
      state.day = last;
      dayInput.value = state.day;
    }
  }

  const periodInput = el("input", {
    type: "month",
    value: state.period,
    "aria-label": "账期",
    onChange: (event) => {
      state.period = event.target.value || state.period;
      syncDayBounds();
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

  const projectKeyInput = el("input", {
    type: "text",
    value: state.projectKey,
    "aria-label": "项目标签键",
    title: "默认 project，大小写/下划线不敏感，自动匹配 Project 等写法",
    style: { width: "110px" },
    onChange: (event) => {
      state.projectKey = event.target.value.trim() || "project";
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

  const envKeyInput = el("input", {
    type: "text",
    value: state.envKey,
    "aria-label": "环境标签键",
    title: "默认 env，大小写/下划线不敏感，自动匹配 Environment / Env 等写法",
    style: { width: "100px" },
    onChange: (event) => {
      state.envKey = event.target.value.trim() || "env";
    },
  });

  syncDayBounds();

  async function load() {
    syncDayBounds();
    body.replaceChildren(loadingState());
    status.textContent = "";
    try {
      const data = await api("/tags/cost-centers", {
        query: {
          period: state.period,
          day: state.day,
          cost_center_key: state.costCenterKey,
          project_key: state.projectKey,
          app_code_key: state.appCodeKey,
          env_key: state.envKey,
        },
      });
      body.replaceChildren(buildView(data, state));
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
        field("账期", periodInput),
        field("统计日期", dayInput),
        field("成本中心键", costCenterKeyInput),
        field("项目键", projectKeyInput),
        field("应用键", appCodeKeyInput),
        field("环境键", envKeyInput),
        el("button", { className: "btn primary", type: "button", onClick: load }, "查询成本中心"),
        status,
      ),
    ),
    body,
  );

  await load();
}
