/**
 * 标签分账页：成本中心树 + 分账规则构造器（优先级明示）、规则执行与多维结果导出、
 * 未打标批量治理、共享资源分摊，以及既有按标签键的动态分账与重算作业。
 */

import { api, downloadCsv, fmtMoney, fmtPct, periodDefault, pollJob } from "../api/client.js";
import { createRulesWorkspace } from "../components/allocationRules.js";
import { donut } from "../components/chart.js";
import { el, panel } from "../components/dom.js";
import { kpiCard } from "../components/kpi.js";
import { emptyState, errorState, loadingState, notice } from "../components/state.js";
import { dataTable } from "../components/table.js";
import { createUntaggedPanel } from "../components/tagGovernance.js";

export const meta = {
  title: "标签分账",
  subtitle:
    "成本中心树（≤4 级）+ 规则构造器（手动 > 关联 > 自动，AND/OR 条件）、多维分账结果与导出、未打标批量治理、共享资源分摊与标签分账",
};

const DIMENSIONS = [
  { value: "cost_center", label: "成本中心" },
  { value: "project", label: "项目" },
  { value: "environment", label: "环境" },
  { value: "department", label: "部门" },
];

function dimensionLabel(value) {
  return DIMENSIONS.find((item) => item.value === value)?.label || value;
}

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
                ? el("span", {
                    className: "mono cell-ellipsis",
                    title: row.instance_id,
                    text: row.instance_id,
                  })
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

function renderExecuteResult(data) {
  const kpis = el(
    "div",
    { className: "grid kpis" },
    kpiCard({ label: `${data.period} 账单总额`, value: fmtMoney(data.total), unit: "元" }),
    kpiCard({ label: "已分配", value: fmtMoney(data.allocated), unit: "元" }),
    kpiCard({ label: "未分配", value: fmtMoney(data.unallocated), unit: "元" }),
    kpiCard({ label: "执行状态", value: data.executed ? "已执行" : "未执行", unit: "" }),
  );
  const table = dataTable({
    columns: [
      {
        key: "cost_center_id",
        label: "成本中心",
        render: (row) => el("span", { className: "mono", text: row.cost_center_id }),
      },
      {
        key: "cost",
        label: "成本（元）",
        align: "num",
        render: (row) => fmtMoney(row.cost),
      },
      { key: "share", label: "占比", align: "num", render: (row) => fmtPct(row.share, 2) },
      {
        key: "allocation_type",
        label: "命中规则类型",
        render: (row) =>
          row.allocation_type
            ? el("span", { className: "chip", text: row.allocation_type })
            : el("span", { className: "muted small", text: "未命中规则（标签兜底）" }),
      },
      {
        key: "rule_id",
        label: "命中规则",
        render: (row) =>
          row.rule_id
            ? el("span", {
                className: "mono cell-ellipsis",
                title: row.rule_id,
                text: row.rule_id,
              })
            : el("span", { className: "muted small", text: "-" }),
      },
      {
        key: "matched",
        label: "规则命中",
        render: (row) =>
          row.matched
            ? el("span", { className: "chip ok", text: "命中" })
            : el("span", { className: "chip", text: "兜底" }),
      },
    ],
    rows: data.items || [],
    empty: "暂无分账结果",
  });
  return el("div", { style: { display: "grid", gap: "12px" } }, kpis, table);
}

function renderDimensionResult(data) {
  const nodes = [
    el(
      "div",
      { className: "chip-row" },
      el("span", { className: "chip", text: `账期 ${data.period}` }),
      el("span", { className: "chip", text: `维度 ${dimensionLabel(data.dimension)}（${data.dimension}）` }),
      el("span", { className: "chip ok", text: `合计 ¥${fmtMoney(data.total)}` }),
      data.executed
        ? el("span", { className: "chip ok", text: "已执行" })
        : el("span", { className: "chip warn", text: "尚未执行" }),
    ),
  ];
  if (!data.executed) {
    nodes.push(notice(`账期 ${data.period} 尚未执行规则分账，请点击「执行分账」生成四维结果。`));
  }
  nodes.push(
    dataTable({
      columns: [
        {
          key: "key",
          label: "维度键",
          render: (row) =>
            el("span", { className: "mono cell-ellipsis", title: row.key, text: row.key }),
        },
        { key: "label", label: "展示名" },
        {
          key: "cost",
          label: "成本（元）",
          align: "num",
          render: (row) => fmtMoney(row.cost),
        },
        { key: "share", label: "占比", align: "num", render: (row) => fmtPct(row.share, 2) },
      ],
      rows: data.items || [],
      empty: "该维度没有分账结果",
    }),
  );
  return el("div", { style: { display: "grid", gap: "12px" } }, ...nodes);
}

function renderSplitResult(data) {
  const ratioEntries = Object.entries(data.ratios || {});
  return el(
    "div",
    { style: { display: "grid", gap: "10px" } },
    el(
      "div",
      { className: "chip-row" },
      el("span", { className: "chip ok", text: `分摊方式 ${data.method}` }),
      el("span", { className: "chip", text: `总成本 ¥${fmtMoney(data.cost)}` }),
      el("span", { className: "chip", text: `分项合计 ¥${fmtMoney(data.total)}` }),
      data.resource_id
        ? el("span", { className: "chip mono", title: data.resource_id, text: `实例 ${data.resource_id}` })
        : null,
      data.product_code ? el("span", { className: "chip mono", text: `产品 ${data.product_code}` }) : null,
      el("span", {
        className: "chip mono",
        title: data.split_id,
        text: `记录 ${String(data.split_id || "").slice(0, 8)}`,
      }),
    ),
    ratioEntries.length
      ? el(
          "div",
          { className: "chip-row" },
          ratioEntries.map(([key, value]) =>
            el("span", { className: "chip", title: `比例键 ${key}`, text: `${key} ${value}%` }),
          ),
        )
      : null,
    dataTable({
      columns: [
        {
          key: "cost_center_id",
          label: "成本中心",
          render: (row) => el("span", { className: "mono", text: row.cost_center_id }),
        },
        { key: "name", label: "名称" },
        {
          key: "cost",
          label: "分摊成本（元）",
          align: "num",
          render: (row) => fmtMoney(row.cost),
        },
        { key: "share", label: "占比", align: "num", render: (row) => fmtPct(row.share, 2) },
        { key: "ratio", label: "比例（%）", align: "num" },
        { key: "usage", label: "用量", align: "num", render: (row) => row.usage ?? "-" },
      ],
      rows: data.items || [],
      empty: "暂无分摊明细",
    }),
  );
}

export async function render(view) {
  // ---- 1. 成本中心树 + 规则构造器 ----
  const rulesWorkspace = createRulesWorkspace({
    onChange: () => renderSplitTargets(),
  });

  // ---- 2. 分账执行与多维结果 ----
  const exec = { period: periodDefault(), dimension: "cost_center" };
  const execStatus = el("span", { className: "muted small" });
  const executeHost = el("div");
  const resultHost = el("div");

  const execPeriodInput = el("input", {
    type: "month",
    value: exec.period,
    "aria-label": "分账账期",
    onChange: (event) => {
      exec.period = event.target.value || exec.period;
    },
  });
  const dimensionSelect = el(
    "select",
    {
      "aria-label": "分账结果维度",
      onChange: (event) => {
        exec.dimension = event.target.value;
        loadResult();
      },
    },
    DIMENSIONS.map((item) =>
      el("option", {
        value: item.value,
        selected: item.value === exec.dimension,
        text: `${item.label}（${item.value}）`,
      }),
    ),
  );

  let resultToken = 0;
  async function loadResult() {
    const token = ++resultToken;
    resultHost.replaceChildren(loadingState("加载分账结果…"));
    try {
      const data = await api("/allocation/result", {
        query: { period: exec.period, dimension: exec.dimension },
      });
      if (token !== resultToken) return;
      resultHost.replaceChildren(renderDimensionResult(data));
    } catch (error) {
      if (token !== resultToken) return;
      resultHost.replaceChildren(errorState(error, loadResult));
    }
  }

  const executeBtn = el(
    "button",
    {
      className: "btn primary",
      type: "button",
      onClick: async () => {
        executeBtn.disabled = true;
        execStatus.textContent = "执行分账中…";
        try {
          const result = await api("/allocation/execute", {
            method: "POST",
            body: { period: exec.period },
          });
          executeHost.replaceChildren(renderExecuteResult(result));
          execStatus.textContent =
            `分账完成：总额 ¥${fmtMoney(result.total)}，已分配 ¥${fmtMoney(result.allocated)}，` +
            `未分配 ¥${fmtMoney(result.unallocated)}`;
          await loadResult();
        } catch (error) {
          execStatus.textContent = `执行失败[${error?.code || "ERROR"}]：${error?.message || error}`;
        } finally {
          executeBtn.disabled = false;
        }
      },
    },
    "执行分账",
  );
  const queryResultBtn = el(
    "button",
    { className: "btn", type: "button", onClick: () => loadResult() },
    "查询结果",
  );
  const exportResultBtn = el(
    "button",
    {
      className: "btn",
      type: "button",
      onClick: async () => {
        exportResultBtn.disabled = true;
        execStatus.textContent = "导出全部维度分账结果…";
        try {
          const results = await Promise.all(
            DIMENSIONS.map((dim) =>
              api("/allocation/result", {
                query: { period: exec.period, dimension: dim.value },
              }),
            ),
          );
          const rows = [];
          results.forEach((result, index) => {
            const dim = DIMENSIONS[index];
            for (const item of result.items || []) {
              rows.push([dim.value, dim.label, item.key, item.label, item.cost, item.share]);
            }
          });
          downloadCsv(
            `allocation-${exec.period}-all-dimensions.csv`,
            ["维度", "维度名称", "维度键", "展示名", "成本(元)", "占比(%)"],
            rows,
          );
          execStatus.textContent = rows.length
            ? `已导出 ${rows.length} 行分账结果（4 个维度）`
            : "该账期尚未执行分账，已导出空表头";
        } catch (error) {
          execStatus.textContent = `导出失败：${error?.message || error}`;
        } finally {
          exportResultBtn.disabled = false;
        }
      },
    },
    "导出多维 CSV",
  );

  const executionPanel = panel(
    "分账执行与多维结果",
    {
      actions: el("span", {
        className: "muted small",
        text: "POST /allocation/execute · GET /allocation/result（cost_center / project / environment / department）",
      }),
    },
    el(
      "div",
      { className: "toolbar" },
      el("div", { className: "field" }, el("span", { text: "账期" }), execPeriodInput),
      el("div", { className: "field" }, el("span", { text: "结果维度" }), dimensionSelect),
      executeBtn,
      queryResultBtn,
      exportResultBtn,
      execStatus,
    ),
    executeHost,
    resultHost,
  );

  // ---- 3. 未打标批量治理 ----
  const untaggedHandle = createUntaggedPanel({ title: "未打标批量治理" });

  // ---- 4. 共享资源分摊 ----
  const split = {
    period: periodDefault(),
    method: "equal",
    targets: [{ cost_center_id: "", name: "", usage: "", ratio: "" }],
  };
  const splitStatus = el("span", { className: "muted small" });
  const splitTargetsHost = el("div", { style: { display: "grid", gap: "8px" } });
  const splitResultHost = el("div");

  const splitPeriodInput = el("input", {
    type: "month",
    value: split.period,
    "aria-label": "共享分摊账期",
    onChange: (event) => {
      split.period = event.target.value || split.period;
    },
  });
  const splitResourceInput = el("input", {
    type: "text",
    placeholder: "如 cen-xxx / sls-project",
    "aria-label": "共享实例 ID",
    style: { width: "160px" },
  });
  const splitProductInput = el("input", {
    type: "text",
    placeholder: "cen / sls / waf / eip",
    "aria-label": "共享产品",
    style: { width: "150px" },
  });
  const splitCostInput = el("input", {
    type: "text",
    placeholder: "如 1200.00",
    "aria-label": "待分摊总成本",
    style: { width: "120px" },
  });
  const splitMethodSelect = el(
    "select",
    {
      "aria-label": "分摊方式",
      onChange: (event) => {
        split.method = event.target.value;
        renderSplitTargets();
      },
    },
    el("option", { value: "equal", selected: true, text: "均摊（equal）" }),
    el("option", { value: "usage", text: "按用量比例（usage）" }),
    el("option", { value: "custom", text: "自定义比例（custom）" }),
  );

  function renderSplitTargets() {
    const centers = rulesWorkspace.getCenters();
    const rows = split.targets.map((target, index) => {
      let centerControl;
      if (centers.length) {
        centerControl = el("select", { "aria-label": "分摊目标成本中心" }, [
          el("option", { value: "", text: "选择成本中心" }),
          ...centers.map((center) =>
            el("option", {
              value: center.id,
              selected: target.cost_center_id === center.id,
              text: `${center.name}（${center.id}）`,
            }),
          ),
        ]);
        centerControl.value = target.cost_center_id;
        centerControl.addEventListener("change", () => {
          target.cost_center_id = centerControl.value;
          const center = centers.find((item) => item.id === target.cost_center_id);
          if (center && !target.name) {
            target.name = center.name;
            renderSplitTargets();
          }
        });
      } else {
        centerControl = el("input", {
          type: "text",
          value: target.cost_center_id,
          placeholder: "成本中心 ID（如 cc-platform）",
          "aria-label": "分摊目标成本中心",
          style: { width: "170px" },
          onChange: (event) => {
            target.cost_center_id = event.target.value.trim();
          },
        });
      }
      const nameInput = el("input", {
        type: "text",
        value: target.name,
        placeholder: "名称（可选）",
        "aria-label": "目标名称",
        style: { width: "140px" },
        onChange: (event) => {
          target.name = event.target.value;
        },
      });
      const usageInput = el("input", {
        type: "text",
        value: target.usage,
        placeholder: "用量",
        "aria-label": "用量",
        disabled: split.method !== "usage",
        style: { width: "110px" },
        onChange: (event) => {
          target.usage = event.target.value;
        },
      });
      const ratioInput = el("input", {
        type: "text",
        value: target.ratio,
        placeholder: "如 60（总和 100）",
        "aria-label": "自定义比例",
        disabled: split.method !== "custom",
        style: { width: "150px" },
        onChange: (event) => {
          target.ratio = event.target.value;
        },
      });
      const removeBtn = el(
        "button",
        {
          className: "btn small",
          type: "button",
          disabled: split.targets.length <= 1,
          onClick: () => {
            if (split.targets.length <= 1) return;
            split.targets.splice(index, 1);
            renderSplitTargets();
          },
        },
        "移除",
      );
      return el(
        "div",
        { className: "toolbar" },
        el("div", { className: "field" }, el("span", { text: `目标 ${index + 1} 成本中心` }), centerControl),
        el("div", { className: "field" }, el("span", { text: "名称" }), nameInput),
        el("div", { className: "field" }, el("span", { text: "用量（usage）" }), usageInput),
        el("div", { className: "field" }, el("span", { text: "比例 %（custom）" }), ratioInput),
        removeBtn,
      );
    });
    splitTargetsHost.replaceChildren(...rows);
  }

  const addTargetBtn = el(
    "button",
    {
      className: "btn",
      type: "button",
      onClick: () => {
        split.targets.push({ cost_center_id: "", name: "", usage: "", ratio: "" });
        renderSplitTargets();
      },
    },
    "添加目标",
  );
  const submitSplitBtn = el(
    "button",
    {
      className: "btn primary",
      type: "button",
      onClick: async () => {
        const costText = splitCostInput.value.trim();
        if (!costText) {
          splitStatus.textContent = "请填写待分摊的共享资源成本";
          return;
        }
        const targets = split.targets
          .filter((target) => target.cost_center_id.trim())
          .map((target) => {
            const item = { cost_center_id: target.cost_center_id.trim() };
            if (target.name.trim()) item.name = target.name.trim();
            if (split.method === "usage" && target.usage.trim()) item.usage = target.usage.trim();
            if (split.method === "custom" && target.ratio.trim()) item.ratio = target.ratio.trim();
            return item;
          });
        if (!targets.length) {
          splitStatus.textContent = "至少填写一个分摊目标成本中心";
          return;
        }
        const body = {
          period: splitPeriodInput.value || split.period,
          cost: costText,
          method: split.method,
          targets,
        };
        if (splitResourceInput.value.trim()) body.resource_id = splitResourceInput.value.trim();
        if (splitProductInput.value.trim()) body.product_code = splitProductInput.value.trim();
        submitSplitBtn.disabled = true;
        splitStatus.textContent = "正在计算共享资源分摊…";
        try {
          const result = await api("/allocation/shared-split", { method: "POST", body });
          splitStatus.textContent =
            `分摊完成：${result.items?.length || 0} 个目标，总成本 ¥${fmtMoney(result.cost)}`;
          splitResultHost.replaceChildren(renderSplitResult(result));
        } catch (error) {
          splitStatus.textContent = `分摊失败[${error?.code || "ERROR"}]：${error?.message || error}`;
        } finally {
          submitSplitBtn.disabled = false;
        }
      },
    },
    "执行分摊",
  );

  const sharedSplitPanel = panel(
    "共享资源分摊（CEN / SLS / WAF / 公网带宽）",
    { actions: el("span", { className: "muted small", text: "均摊 / 按用量比例 / 自定义比例（ratios 存 JSON）" }) },
    el(
      "div",
      { className: "toolbar" },
      el("div", { className: "field" }, el("span", { text: "账期" }), splitPeriodInput),
      el("div", { className: "field" }, el("span", { text: "共享实例 ID（可选）" }), splitResourceInput),
      el("div", { className: "field" }, el("span", { text: "共享产品" }), splitProductInput),
      el("div", { className: "field" }, el("span", { text: "待分摊总成本（元）" }), splitCostInput),
      el("div", { className: "field" }, el("span", { text: "分摊方式" }), splitMethodSelect),
      addTargetBtn,
      submitSplitBtn,
      splitStatus,
    ),
    splitTargetsHost,
    splitResultHost,
    el(
      "ul",
      { className: "muted small" },
      el("li", { text: "equal：均摊，分币余数按目标顺序确定性补齐，总额守恒。" }),
      el("li", { text: "usage：按各目标 usage 用量比例分摊（用量须非负且总和 > 0）。" }),
      el("li", { text: "custom：按各行 ratio 比例分摊，支持百分比总和 100 或小数总和 1；ratios 以 JSON 落库。" }),
    ),
  );

  // ---- 5. 既有标签分账（按标签键动态发现 + 重算作业） ----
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
    rulesWorkspace.node,
    executionPanel,
    untaggedHandle.node,
    sharedSplitPanel,
    el(
      "div",
      { style: { display: "grid", gap: "16px" } },
      panel(
        "标签分账查询（按标签键）",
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
          el("div", { className: "field" }, el("span", { text: "账期" }), periodInput),
          el("div", { className: "field" }, el("span", { text: "标签键" }), tagSelect),
          el("button", { className: "btn primary", type: "button", onClick: load }, "查询分账"),
          recomputeButton,
          status,
        ),
      ),
      body,
    ),
  );

  renderSplitTargets();
  rulesWorkspace.reload().then(() => renderSplitTargets());
  loadResult();
  untaggedHandle.reload();
  await load();
}
