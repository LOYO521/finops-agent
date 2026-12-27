/** 资源标签页：覆盖率总览（<90% 标红）、待补标治理、批量打标与新增资源标签巡检。 */

import { api, fmtInt, pollJob } from "../api/client.js";
import { el, panel } from "../components/dom.js";
import { kpiCard } from "../components/kpi.js";
import { emptyState, errorState, loadingState, notice } from "../components/state.js";
import { dataTable } from "../components/table.js";
import { coverageRow, createUntaggedPanel } from "../components/tagGovernance.js";

export const meta = {
  title: "资源标签",
  subtitle:
    "5 个必打标签覆盖率总览（<90% 标红）、待补标资源筛选/分页/导出与批量打标（默认不写云），以及新增资源巡检",
};

const WINDOWS = [
  { value: "today", label: "今天" },
  { value: "this_week", label: "本周" },
  { value: "this_month", label: "本月" },
  { value: "last_month", label: "上月" },
];

const STATUS_LABEL = { ok: "合规", missing: "缺标签", invalid: "值非法" };

function windowLabel(value) {
  return WINDOWS.find((item) => item.value === value)?.label || value;
}

function tagChips(tags) {
  const entries = Object.entries(tags || {});
  if (!entries.length) return el("span", { className: "muted small", text: "无标签" });
  return el(
    "div",
    { className: "chip-row" },
    entries.map(([key, value]) => el("span", { className: "chip", text: `${key}=${value}` })),
  );
}

function healthChip(health) {
  if (!health) return el("span", { className: "muted small", text: "-" });
  const parts = [];
  if (health.missing?.length) parts.push(`缺 ${health.missing.join("、")}`);
  for (const [key, value] of Object.entries(health.invalid || {})) {
    parts.push(`${key}=${value} 非法`);
  }
  const tone = health.status === "ok" ? "ok" : health.status === "missing" ? "bad" : "warn";
  return el("span", {
    className: `chip ${tone}`,
    text: health.status === "ok" ? STATUS_LABEL.ok : parts.join("；"),
  });
}

function sourceChip(row) {
  if (row.source === "resource_group") {
    return el("span", {
      className: "chip warn",
      title: "不支持标签的产品，降级使用资源组兜底",
      text: `资源组兜底 ${row.fallback_value || "-"}`,
    });
  }
  return el("span", { className: "chip ok", text: "标签" });
}

function firstVisibleTime(item) {
  if (item.created_at) return el("span", { className: "mono", text: item.created_at.slice(0, 10) });
  if (item.first_seen_at) {
    return el("span", {
      className: "mono",
      text: `首见 ${item.first_seen_at.slice(0, 10)}`,
    });
  }
  return el("span", { className: "muted small", text: "-" });
}

function policyLine(policy) {
  if (!policy?.length) return el("span", { className: "muted small", text: "未配置标签策略" });
  return el(
    "div",
    { className: "chip-row" },
    policy.map((rule) =>
      el("span", {
        className: "chip",
        title: rule.description || "",
        text: rule.allowed_values?.length
          ? `${rule.key} ∈ {${rule.allowed_values.join(", ")}}`
          : rule.key,
      }),
    ),
  );
}

function buildCoverageView(keysData, coverage) {
  const threshold = coverage.threshold ?? keysData.coverage_threshold ?? 90;
  const descriptions = Object.fromEntries(
    (keysData.keys || []).map((item) => [item.key, item.description || ""]),
  );
  const below = coverage.below_threshold_keys || [];
  const kpis = el(
    "div",
    { className: "grid kpis" },
    kpiCard({ label: "资源总数", value: fmtInt(coverage.total_resources), unit: "个" }),
    kpiCard({ label: "标签合规", value: fmtInt(coverage.compliant), unit: "个" }),
    kpiCard({ label: "缺必打标签", value: fmtInt(coverage.missing), unit: "个" }),
    kpiCard({ label: "值非法", value: fmtInt(coverage.invalid), unit: "个" }),
  );

  const bars = el(
    "div",
    { className: "coverage-list" },
    (coverage.keys || []).map((row) => coverageRow(row, descriptions[row.key] || "")),
  );

  const alertNode =
    coverage.alert || below.length
      ? notice(
          `以下必打键覆盖率低于阈值 ${threshold}%：${below.join("、")}。` +
            "请在下方「待补标资源治理」中筛选并批量补标。",
        )
      : el("div", { className: "chip-row" }, el("span", { className: "chip ok", text: `全部必打键覆盖率 ≥ ${threshold}%` }));

  const fallbackProducts = keysData.resource_group_fallback_products || [];
  const policyRow = el(
    "div",
    { className: "toolbar" },
    el("span", { className: "muted small", text: "必打键（单一事实源：config/tag_policy.yaml）：" }),
    policyLine(keysData.keys || []),
    fallbackProducts.length
      ? el("span", {
          className: "chip warn",
          title: "不支持标签的产品降级用资源组兜底（source=resource_group）",
          text: `资源组兜底产品：${fallbackProducts.join(", ")}`,
        })
      : null,
  );

  return el("div", { style: { display: "grid", gap: "12px" } }, kpis, alertNode, bars, policyRow);
}

function buildNewView(data, selected, onSelectionChange) {
  const kpis = el(
    "div",
    { className: "grid kpis" },
    kpiCard({ label: `${windowLabel(data.window)}新增资源`, value: String(data.total), unit: "个" }),
    kpiCard({ label: "标签合规", value: String(data.compliant), unit: "个" }),
    kpiCard({ label: "缺必填标签", value: String(data.missing), unit: "个" }),
    kpiCard({ label: "值非法", value: String(data.invalid), unit: "个" }),
  );

  const below = data.below_threshold_keys || [];
  const coverageBlock =
    data.alert || below.length
      ? notice(
          `窗口内以下必打键覆盖率低于 ${data.coverage_threshold ?? 90}%：${below.join("、")}；` +
            `待补标 ${data.untagged_ids?.length || 0} 个资源。`,
        )
      : null;

  const rows = data.items.map((item) => ({ ...item }));
  const table = dataTable({
    columns: [
      {
        key: "select",
        label: "选择",
        render: (row) =>
          el("input", {
            type: "checkbox",
            "aria-label": `选择 ${row.resource_id}`,
            onChange: (event) => {
              if (event.target.checked) selected.add(row.resource_id);
              else selected.delete(row.resource_id);
              onSelectionChange();
            },
          }),
      },
      {
        key: "resource_id",
        label: "资源 ID",
        render: (row) =>
          el("span", {
            className: "mono cell-ellipsis",
            title: row.resource_id,
            text: row.resource_id,
          }),
      },
      {
        key: "resource_type",
        label: "类型",
        render: (row) => el("span", { className: "chip", text: row.resource_type }),
      },
      { key: "region_id", label: "地域" },
      { key: "status", label: "状态" },
      { key: "created_at", label: "创建时间", render: firstVisibleTime },
      { key: "source", label: "来源", render: sourceChip },
      { key: "tags", label: "标签", render: (row) => tagChips(row.tags) },
      { key: "health", label: "标签状况", render: (row) => healthChip(row.tag_health) },
    ],
    rows,
    empty: `${windowLabel(data.window)}没有新增资源；可切换窗口或点击「同步云上资源」`,
  });

  return el(
    "div",
    { style: { display: "grid", gap: "16px" } },
    kpis,
    coverageBlock,
    el(
      "div",
      { className: "toolbar" },
      el("span", { className: "muted small", text: "窗口标签策略：" }),
      policyLine(data.policy),
    ),
    table,
  );
}

export async function render(view) {
  const state = { window: "", type: "" };
  const selected = new Set();

  // ---- 顶部：标签覆盖率总览 ----
  const coverageBody = el("div");
  const coverageStatus = el("span", { className: "muted small" });
  const syncTagsStatus = el("span", { className: "muted small" });
  let untaggedHandle = null;
  let coverageToken = 0;

  async function loadCoverage() {
    const token = ++coverageToken;
    coverageBody.replaceChildren(loadingState("正在加载标签覆盖率…"));
    try {
      const [keysData, coverage] = await Promise.all([api("/tags/keys"), api("/tags/coverage")]);
      if (token !== coverageToken) return;
      coverageBody.replaceChildren(buildCoverageView(keysData, coverage));
      coverageStatus.textContent = `阈值 ${coverage.threshold}% · 资源快照 ${coverage.total_resources} 个`;
    } catch (error) {
      if (token !== coverageToken) return;
      coverageBody.replaceChildren(errorState(error, loadCoverage));
      coverageStatus.textContent = "";
    }
  }

  const syncTagsBtn = el(
    "button",
    {
      className: "btn",
      type: "button",
      onClick: async () => {
        syncTagsBtn.disabled = true;
        syncTagsStatus.textContent = "提交存量标签同步作业…";
        try {
          const accepted = await api("/tags/sync", { method: "POST", body: {} });
          syncTagsStatus.textContent = `作业 ${accepted.job_id.slice(0, 8)} 执行中…`;
          const job = await pollJob(accepted.job_id, { timeoutMs: 120000 });
          if (job.status === "success") {
            syncTagsStatus.textContent = "云上存量标签同步完成";
            await loadCoverage();
            await untaggedHandle?.reload();
          } else {
            syncTagsStatus.textContent = `同步失败：${job.detail || "未知原因"}`;
          }
        } catch (error) {
          syncTagsStatus.textContent = `同步失败：${error?.message || error}`;
        } finally {
          syncTagsBtn.disabled = false;
        }
      },
    },
    "同步云上存量标签",
  );
  const refreshCoverageBtn = el(
    "button",
    { className: "btn", type: "button", onClick: () => loadCoverage() },
    "刷新覆盖率",
  );

  const coveragePanel = panel(
    "标签覆盖率总览",
    {
      actions: el(
        "div",
        { className: "toolbar" },
        syncTagsBtn,
        refreshCoverageBtn,
        coverageStatus,
        syncTagsStatus,
      ),
    },
    coverageBody,
  );

  // ---- 中部：待补标资源治理 + 批量打标 ----
  untaggedHandle = createUntaggedPanel({
    title: "待补标资源治理",
    onChanged: () => loadCoverage(),
  });

  // ---- 下部：新增资源标签巡检（既有窗口语义） ----
  const body = el("div", { style: { display: "grid", gap: "16px" } });
  const status = el("span", { className: "muted small" });
  const selectionStatus = el("span", { className: "muted small", text: "已选 0 个资源" });

  const chips = el("div", { className: "chip-row" });
  function renderChips() {
    chips.replaceChildren(
      ...WINDOWS.map((item) => {
        const active = state.window === item.value;
        return el(
          "button",
          {
            type: "button",
            className: active ? "chip active" : "chip",
            "aria-pressed": active ? "true" : "false",
            onClick: () => {
              state.window = item.value;
              renderChips();
              load();
            },
          },
          item.label,
        );
      }),
    );
  }

  const typeInput = el("input", {
    type: "text",
    placeholder: "全部类型（如 ecs）",
    "aria-label": "资源类型",
    style: { width: "150px" },
    onChange: (event) => {
      state.type = event.target.value.trim();
    },
    onKeyDown: (event) => {
      if (event.key === "Enter") {
        state.type = event.target.value.trim();
        load();
      }
    },
  });

  function updateSelectionStatus() {
    selectionStatus.textContent = `已选 ${selected.size} 个资源`;
  }

  function renderHint() {
    body.replaceChildren(
      emptyState(
        "请点击上方时间窗口（今天 / 本周 / 本月 / 上月）查询，点击哪个查哪个；也可先点「同步云上资源」拉取云上实际标签",
      ),
    );
    status.textContent = "";
  }

  let loadToken = 0;
  async function load() {
    const token = ++loadToken;
    selected.clear();
    updateSelectionStatus();
    if (!state.window) {
      renderHint();
      return;
    }
    body.replaceChildren(loadingState());
    try {
      const data = await api("/resources/new", {
        query: { window: state.window, type: state.type },
      });
      if (token !== loadToken) return;
      body.replaceChildren(buildNewView(data, selected, updateSelectionStatus));
      status.textContent = `窗口 ${data.start} ~ ${data.end}（含首不含尾）`;
    } catch (error) {
      if (token !== loadToken) return;
      body.replaceChildren(errorState(error, load));
      status.textContent = "";
    }
  }

  const setKeyInput = el("input", {
    type: "text",
    placeholder: "AppCode",
    "aria-label": "标签键",
    style: { width: "140px" },
  });
  const setValueInput = el("input", {
    type: "text",
    placeholder: "FDE",
    "aria-label": "标签值",
    style: { width: "160px" },
  });
  const removeInput = el("input", {
    type: "text",
    placeholder: "如 owner, project（逗号分隔）",
    "aria-label": "移除键",
    style: { width: "220px" },
  });
  const cloudCheckbox = el("input", { type: "checkbox", "aria-label": "同步写入云上" });
  const repairStatus = el("span", { className: "muted small" });

  async function applyRepair() {
    if (!selected.size) {
      repairStatus.textContent = "请先在表格中勾选要修复的资源";
      return;
    }
    const setTags = {};
    const key = setKeyInput.value.trim();
    const value = setValueInput.value.trim();
    if (key) setTags[key] = value;
    const remove = removeInput.value
      .split(/[,，]/)
      .map((item) => item.trim())
      .filter(Boolean);
    if (!Object.keys(setTags).length && !remove.length) {
      repairStatus.textContent = "请填写要设置的键值或要移除的键";
      return;
    }
    repairStatus.textContent = "修复中…";
    try {
      const result = await api("/resources/tags/repair", {
        method: "POST",
        body: {
          resource_ids: [...selected],
          set: setTags,
          remove,
          apply_cloud: cloudCheckbox.checked,
        },
      });
      repairStatus.textContent =
        `已更新 ${result.updated} 个资源` + (result.failed ? `，${result.failed} 个未找到` : "");
      setKeyInput.value = "";
      setValueInput.value = "";
      removeInput.value = "";
      await load();
      await loadCoverage();
      await untaggedHandle.reload();
    } catch (error) {
      repairStatus.textContent = `修复失败：${error?.message || error}`;
    }
  }

  const syncStatus = el("span", { className: "muted small" });
  const syncBtn = el(
    "button",
    {
      className: "btn",
      type: "button",
      onClick: async () => {
        syncBtn.disabled = true;
        syncStatus.textContent = "正在从阿里云同步 ECS 资源…";
        try {
          const result = await api("/resources/sync", { method: "POST" });
          const summary = `同步 ${result.total} 台：合规 ${result.compliant}，缺标签 ${result.missing}，值非法 ${result.invalid}`;
          syncStatus.textContent = result.total === 0 ? `${summary}（云上未发现 ECS 实例）` : summary;
          await load();
          await loadCoverage();
          await untaggedHandle.reload();
        } catch (error) {
          syncStatus.textContent = `同步失败：${error?.message || error}`;
        } finally {
          syncBtn.disabled = false;
        }
      },
    },
    "同步云上资源",
  );

  const repairCloudText = el("span", { text: "同步写入云上" });
  repairCloudText.addEventListener("click", () => {
    cloudCheckbox.checked = !cloudCheckbox.checked;
  });

  renderChips();
  view.append(
    coveragePanel,
    untaggedHandle.node,
    panel(
      "新增资源标签巡检",
      {
        actions: el("span", {
          className: "muted small",
          text: "新增 = 云端创建时间，缺失时回退首次入库时间",
        }),
      },
      el(
        "div",
        { style: { display: "grid", gap: "12px" } },
        el(
          "div",
          { className: "toolbar" },
          // 不用 <label> 包裹：旧版 Chrome 中 label 会把点击转发给首个按钮（今天）
          el("div", { className: "field" }, el("span", { text: "时间窗口（点击即查询）" }), chips),
          el("div", { className: "field" }, el("span", { text: "资源类型" }), typeInput),
          el("button", { className: "btn primary", type: "button", onClick: load }, "查询"),
          syncBtn,
          status,
          syncStatus,
        ),
        body,
      ),
    ),
    panel(
      "新增资源批量修复",
      { actions: selectionStatus },
      el(
        "div",
        { className: "toolbar" },
        el("div", { className: "field" }, el("span", { text: "标签键" }), setKeyInput),
        el("div", { className: "field" }, el("span", { text: "标签值" }), setValueInput),
        el("div", { className: "field" }, el("span", { text: "移除键" }), removeInput),
        el("div", { className: "check-field" }, cloudCheckbox, repairCloudText),
        el("button", { className: "btn primary", type: "button", onClick: applyRepair }, "应用修复"),
        repairStatus,
      ),
      el(
        "ul",
        { className: "muted small" },
        el("li", {
          text: "5 个必打标签：AppCode、AppName、BU、CostCenter、Environment，值均不能为空（空值返回 INVALID_TAG_VALUE）。",
        }),
        el("li", {
          text: "默认只修复本地资源快照；勾选「同步写入云上」后额外调用阿里云 TagResources（需写权限 RAM）。",
        }),
        el("li", {
          text: "「同步云上资源」会自动发现地域并拉取 ECS 实际标签，与标签标准逐条比对后展示在表格中。",
        }),
        el("li", {
          text: "修复后请重新同步资源快照，避免下次 sync 用云端旧标签覆盖本地修复。",
        }),
      ),
    ),
  );

  renderHint();
  loadCoverage();
  untaggedHandle.reload();
}
