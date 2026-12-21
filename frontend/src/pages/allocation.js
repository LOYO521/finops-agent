/** 标签分账页：按标签键归集成本、动态发现标签键、未分配拆解与重算作业。 */

import { api, fmtMoney, fmtPct, periodDefault, pollJob } from "../api/client.js";
import { donut } from "../components/chart.js";
import { el, panel } from "../components/dom.js";
import { kpiCard } from "../components/kpi.js";
import { emptyState, errorState, loadingState, notice } from "../components/state.js";
import { dataTable } from "../components/table.js";

export const meta = {
  title: "标签分账",
  subtitle: "按标签键归集成本，标签键动态发现，未分配成本按产品/实例拆解并引导去资源标签页治理",
};

function normalizeKey(value) {
  return String(value || "").toLowerCase().replace(/[^0-9a-z]/g, "");
}

function snapshotChip(inSnapshot) {
  return inSnapshot
    ? el("span", { className: "chip ok", text: "在资源快照中 · 可治理" })
    : el("span", { className: "chip warn", text: "无资源快照" });
}

function keysTable(keys) {
  return dataTable({
    columns: [
      {
        key: "tag_key",
        label: "标签键",
        render: (row) => el("span", { className: "mono", text: row.tag_key }),
      },
      {
        key: "covered_cost",
        label: "覆盖成本（元）",
        align: "num",
        render: (row) => fmtMoney(row.covered_cost),
      },
      { key: "coverage", label: "覆盖率", align: "num", render: (row) => fmtPct(row.coverage, 1) },
      { key: "value_count", label: "标签值数", align: "num" },
    ],
    rows: keys,
    empty: "当期账单（含资源标签兜底）中没有可发现的标签键",
  });
}

function buildView(data) {
  const items = data.items || [];
  const availableKeys = data.available_keys || [];
  const unallocatedItems = data.unallocated_items || [];
  const total = Number(data.total) || 0;
  const unallocated = Number(data.unallocated_cost) || 0;
  const allocated = Math.max(total - unallocated, 0);
  const coverage = total > 0 ? (allocated / total) * 100 : 0;

  const kpis = el(
    "div",
    { className: "grid kpis" },
    kpiCard({ label: `${data.period} 总成本`, value: fmtMoney(total), unit: "元" }),
    kpiCard({ label: "已分配成本", value: fmtMoney(allocated), unit: "元" }),
    kpiCard({ label: "未分配成本", value: fmtMoney(unallocated), unit: "元" }),
    kpiCard({ label: "分账覆盖率", value: fmtPct(coverage), unit: "" }),
  );

  const composition = items.length
    ? donut(
        items.map((item) => ({
          label:
            item.business_unit && item.business_unit !== item.tag_value
              ? `${item.tag_value}（${item.business_unit}）`
              : item.tag_value,
          value: Number(item.cost),
          display: `¥${fmtMoney(item.cost)}`,
        })),
      )
    : emptyState(`账期 ${data.period} 没有可归集的标签数据`);

  const unallocatedTable = unallocatedItems.length
    ? dataTable({
        columns: [
          {
            key: "product_name",
            label: "产品",
            render: (row) => el("span", { className: "chip", text: row.product_name || row.product_code }),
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
            key: "cost",
            label: "成本（元）",
            align: "num",
            render: (row) => fmtMoney(row.cost),
          },
          { key: "share", label: "占总额", align: "num", render: (row) => fmtPct(row.share, 2) },
          {
            key: "in_snapshot",
            label: "治理入口",
            render: (row) => snapshotChip(row.in_snapshot),
          },
        ],
        rows: unallocatedItems,
        empty: "暂无未分配成本条目",
      })
    : null;

  const unallocatedPanel = panel(
    "未分配成本拆解",
    {
      actions: el(
        "div",
        { className: "chip-row" },
        el("span", { className: "muted small", text: `tag_key = ${data.tag_key}` }),
        unallocated > 0
          ? el("a", { className: "btn small", href: "#/resources" }, "去资源标签页治理")
          : null,
      ),
    },
    notice(
      unallocated > 0
        ? `有 ¥${fmtMoney(unallocated)}（占总额 ${fmtPct(total > 0 ? (unallocated / total) * 100 : 0)}）的账单未携带「${data.tag_key}」标签，且资源快照也无法补全。` +
            "「在资源快照中」的实例可在资源标签页补齐标签，修复本地快照后本页立即生效；其余需在阿里云控制台打标签后重新同步账单。"
        : "所有成本均已按目标标签完成归集（账单标签优先，缺失时用资源快照标签兜底）。",
    ),
    unallocatedTable,
    el(
      "ul",
      { className: "muted small" },
      el("li", {
        text: "标签键匹配大小写/下划线不敏感（cost_center 命中 CostCenter）；账单标签优先，缺失时按 instance_id 用资源快照标签兜底。",
      }),
      el("li", {
        text: "在资源标签页补齐实例标签（默认只改本地快照），无需重新同步账单即可在分账/成本中心页生效。",
      }),
      el("li", { text: "标签补齐后点击「重算并落库」，结果会写入 tag_allocations 表（异步作业）。" }),
    ),
  );

  const table = dataTable({
    columns: [
      { key: "tag_value", label: "标签值" },
      { key: "business_unit", label: "业务单元" },
      {
        key: "cost",
        label: "成本（元）",
        align: "num",
        render: (row) => fmtMoney(row.cost),
      },
      { key: "share", label: "占比", align: "num", render: (row) => fmtPct(row.share, 2) },
    ],
    rows: items,
    empty: "暂无分账明细",
  });

  const keysPanel = panel(
    "可用标签键（本期动态发现）",
    { actions: el("span", { className: "muted small", text: "按覆盖金额降序 · 已过滤 acs: 系统标签" }) },
    keysTable(availableKeys),
  );

  return el(
    "div",
    { style: { display: "grid", gap: "16px" } },
    kpis,
    el("div", { className: "grid two" }, panel("分账构成", {}, composition), unallocatedPanel),
    keysPanel,
    panel("分账明细", {}, table),
  );
}

export async function render(view) {
  const state = { period: periodDefault(), tagKey: "department" };
  let autoPick = true;

  const body = el("div", { style: { display: "grid", gap: "16px" } });
  const status = el("span", { className: "muted small" });

  const periodInput = el("input", {
    type: "month",
    value: state.period,
    "aria-label": "账期",
    onChange: (event) => {
      state.period = event.target.value || state.period;
      autoPick = true;
    },
  });

  const tagSelect = el("select", {
    "aria-label": "标签键",
    onChange: (event) => {
      state.tagKey = event.target.value;
      autoPick = false;
    },
  });

  function renderTagOptions(data) {
    const stats = data.available_keys || [];
    const keys = stats.map((item) => item.tag_key);
    const matched = keys.find((key) => normalizeKey(key) === normalizeKey(state.tagKey));
    if (matched) state.tagKey = matched;
    const options = [];
    if (!keys.some((key) => normalizeKey(key) === normalizeKey(state.tagKey))) {
      options.push(
        el("option", {
          value: state.tagKey,
          selected: true,
          text: `${state.tagKey}（本期无标签数据）`,
        }),
      );
    }
    for (const stat of stats) {
      options.push(
        el("option", {
          value: stat.tag_key,
          selected: stat.tag_key === state.tagKey,
          text: `${stat.tag_key} · 覆盖 ${fmtPct(stat.coverage, 1)}`,
        }),
      );
    }
    tagSelect.replaceChildren(...options);
    tagSelect.value = state.tagKey;
  }

  const recomputeButton = el(
    "button",
    {
      className: "btn",
      type: "button",
      onClick: async () => {
        recomputeButton.disabled = true;
        status.textContent = "提交重算作业…";
        try {
          const accepted = await api("/tags/recompute", {
            method: "POST",
            body: { period: state.period, tag_key: state.tagKey },
          });
          status.textContent = `作业 ${accepted.job_id.slice(0, 8)} 执行中…`;
          const job = await pollJob(accepted.job_id);
          if (job.status === "success") {
            status.textContent = "重算完成，已刷新分账结果";
            await load();
          } else {
            status.textContent = `重算失败：${job.detail || "未知原因"}`;
          }
        } catch (error) {
          status.textContent = `重算失败：${error.message}`;
        } finally {
          recomputeButton.disabled = false;
        }
      },
    },
    "重算并落库",
  );

  async function fetchAllocation() {
    return api("/tags/allocation", {
      query: { period: state.period, tag_key: state.tagKey },
    });
  }

  async function load() {
    body.replaceChildren(loadingState());
    try {
      let data = await fetchAllocation();
      if (autoPick) {
        autoPick = false;
        const stats = data.available_keys || [];
        const matched = stats.find(
          (item) => normalizeKey(item.tag_key) === normalizeKey(state.tagKey),
        );
        if (matched) {
          state.tagKey = matched.tag_key;
        } else if (stats.length) {
          // 默认标签键在本期没有数据时，自动切到覆盖金额最高的标签键
          state.tagKey = stats[0].tag_key;
          data = await fetchAllocation();
        }
      }
      renderTagOptions(data);
      body.replaceChildren(buildView(data));
      status.textContent = `${data.period} · ${data.tag_key}`;
    } catch (error) {
      body.replaceChildren(errorState(error, load));
      status.textContent = "";
    }
  }

  view.append(
    panel(
      "分账条件",
      {
        actions: el(
          "span",
          { className: "muted small" },
          "计算口径：账单标签优先，缺失时用资源快照标签兜底；标签键动态发现，大小写/下划线不敏感",
        ),
      },
      el(
        "div",
        { className: "toolbar" },
        el("label", {}, "账期", periodInput),
        el("label", {}, "标签键", tagSelect),
        el("button", { className: "btn primary", type: "button", onClick: load }, "查询分账"),
        recomputeButton,
        status,
      ),
    ),
    body,
  );

  await load();
}
