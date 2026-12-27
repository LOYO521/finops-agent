/** 标签治理共享组件：覆盖率进度条、待补标清单（筛选/分页/CSV 导出）与批量打标（默认不写云）。 */

import { api, downloadFile, fmtInt, fmtPct, isoDate } from "../api/client.js";
import { el, panel } from "./dom.js";
import { errorState, loadingState } from "./state.js";
import { dataTable } from "./table.js";

/** 单个必打键的覆盖率进度条：低于阈值标红。 */
export function coverageRow(row, description = "") {
  const pct = Math.max(0, Math.min(100, Number(row.coverage) || 0));
  const threshold = Number(row.threshold ?? 90);
  const bad = Boolean(row.below_threshold) || pct < threshold;
  return el(
    "div",
    { className: "cov-row" },
    el(
      "div",
      { className: "cov-label" },
      el("strong", { className: "mono", text: row.key }),
      description ? el("span", { className: "muted small", text: description }) : null,
    ),
    el(
      "div",
      {
        className: "bar-track",
        title: `${row.tagged}/${row.total} 已打标，阈值 ${threshold}%`,
      },
      el("div", {
        className: `bar-fill${bad ? " bad" : ""}`,
        style: { width: `${pct}%` },
      }),
    ),
    el(
      "div",
      { className: `bar-value${bad ? " bad-text" : ""}` },
      `${fmtPct(pct, 1)} · ${fmtInt(row.tagged)}/${fmtInt(row.total)}`,
    ),
  );
}

function tagsCell(tags) {
  const entries = Object.entries(tags || {});
  if (!entries.length) return el("span", { className: "muted small", text: "无标签" });
  const shown = entries.slice(0, 4);
  const chips = shown.map(([key, value]) => {
    const text = String(value ?? "");
    return el("span", {
      className: "chip",
      title: `${key}=${text}`,
      text: `${key}=${text.length > 14 ? `${text.slice(0, 14)}…` : text}`,
    });
  });
  if (entries.length > shown.length) {
    chips.push(el("span", { className: "chip", text: `+${entries.length - shown.length}` }));
  }
  return el("div", { className: "chip-row" }, chips);
}

function missingCell(row) {
  const parts = [];
  if (row.missing?.length) {
    parts.push(el("span", { className: "chip bad", text: `缺 ${row.missing.join("、")}` }));
  }
  const invalid = Object.entries(row.invalid || {});
  if (invalid.length) {
    const text = invalid.map(([key, value]) => `${key}=${value}`).join("；");
    parts.push(el("span", { className: "chip warn", title: text, text: `非法 ${text}` }));
  }
  if (!parts.length) return el("span", { className: "muted small", text: "-" });
  return el("div", { className: "chip-row" }, parts);
}

/** 构造待补标资源治理面板；返回 { node, reload }，调用方挂载后调用 reload()。 */
export function createUntaggedPanel({ title = "待补标资源治理", onChanged = null } = {}) {
  const state = { page: 1, pageSize: 20, product: "", account: "", key: "" };
  const selected = new Set();
  let keysLoaded = false;
  let lastData = null;
  let loadToken = 0;

  const productInput = el("input", {
    type: "text",
    placeholder: "如 ecs / slb",
    "aria-label": "产品筛选",
    style: { width: "130px" },
  });
  const accountInput = el("input", {
    type: "text",
    placeholder: "如 100001",
    "aria-label": "账号筛选",
    style: { width: "130px" },
  });
  const keySelect = el("select", { "aria-label": "必打键筛选" }, el("option", { value: "", text: "全部必打键" }));
  const pageSizeSelect = el("select", { "aria-label": "每页条数" });
  for (const size of [20, 50, 100]) {
    pageSizeSelect.append(el("option", { value: String(size), text: `${size} 条/页`, selected: size === state.pageSize }));
  }

  const selectionStatus = el("span", { className: "muted small", text: "已选 0 个资源" });
  const actionStatus = el("span", { className: "muted small" });
  const tableHost = el("div");
  const pagerLabel = el("span", { className: "muted small" });
  const prevBtn = el("button", { className: "btn small", type: "button" }, "上一页");
  const nextBtn = el("button", { className: "btn small", type: "button" }, "下一页");
  const pager = el("div", { className: "pager" }, prevBtn, pagerLabel, nextBtn);

  const setKeyInput = el("input", {
    type: "text",
    placeholder: "AppCode",
    "aria-label": "批量打标键",
    style: { width: "130px" },
  });
  const setValueInput = el("input", {
    type: "text",
    placeholder: "FDE",
    "aria-label": "批量打标值",
    style: { width: "150px" },
  });
  const removeInput = el("input", {
    type: "text",
    placeholder: "如 lifecycle, owner（逗号分隔）",
    "aria-label": "批量移除键",
    style: { width: "220px" },
  });
  const applyCloudCheckbox = el("input", { type: "checkbox", "aria-label": "同步写入云上" });
  const bindStatus = el("span", { className: "muted small" });
  const bindBtn = el("button", { className: "btn primary", type: "button" }, "批量绑定");

  function updateSelection() {
    selectionStatus.textContent = `已选 ${selected.size} 个资源`;
  }

  async function ensureKeys() {
    if (keysLoaded) return;
    keysLoaded = true;
    try {
      const data = await api("/tags/keys");
      const options = [el("option", { value: "", text: "全部必打键" })];
      for (const item of data.keys || []) {
        options.push(el("option", { value: item.key, text: item.key }));
      }
      keySelect.replaceChildren(...options);
      keySelect.value = state.key;
    } catch {
      /* 键列表加载失败不阻塞待补标清单加载 */
    }
  }

  function renderTable(data) {
    lastData = data;
    const rows = data.items || [];
    const table = dataTable({
      columns: [
        {
          key: "select",
          label: "选择",
          render: (row) =>
            el("input", {
              type: "checkbox",
              checked: selected.has(row.resource_id),
              "aria-label": `选择 ${row.resource_id}`,
              onChange: (event) => {
                if (event.target.checked) selected.add(row.resource_id);
                else selected.delete(row.resource_id);
                updateSelection();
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
        {
          key: "account_id",
          label: "账号",
          render: (row) =>
            row.account_id
              ? el("span", { className: "mono", text: row.account_id })
              : el("span", { className: "muted small", text: "-" }),
        },
        {
          key: "resource_group_id",
          label: "资源组 / 兜底",
          render: (row) => {
            if (row.source === "resource_group") {
              const fallback = row.fallback_value || row.resource_group_id || "-";
              return el("span", {
                className: "chip warn",
                title: `不支持标签的产品使用资源组兜底：${fallback}`,
                text: `资源组兜底 ${fallback}`,
              });
            }
            return row.resource_group_id
              ? el("span", { className: "mono", text: row.resource_group_id })
              : el("span", { className: "muted small", text: "-" });
          },
        },
        { key: "status", label: "状态" },
        { key: "missing", label: "缺失 / 非法", render: missingCell },
        { key: "tags", label: "已有标签", render: (row) => tagsCell(row.tags) },
      ],
      rows,
      empty: "当前筛选条件下没有待补标资源",
    });
    tableHost.replaceChildren(table);
    const total = Number(data.total) || 0;
    const pageSize = Number(data.page_size) || state.pageSize;
    const totalPages = Math.max(1, Math.ceil(total / pageSize));
    const page = Number(data.page) || 1;
    prevBtn.disabled = page <= 1;
    nextBtn.disabled = page >= totalPages;
    pagerLabel.textContent = `第 ${page} / ${totalPages} 页 · 共 ${fmtInt(total)} 条 · 阈值 ${data.threshold}%`;
  }

  async function reload() {
    const token = ++loadToken;
    await ensureKeys();
    if (token !== loadToken) return;
    tableHost.replaceChildren(loadingState());
    try {
      const data = await api("/tags/untagged", {
        query: {
          product: state.product,
          account: state.account,
          key: state.key,
          page: state.page,
          page_size: state.pageSize,
        },
      });
      if (token !== loadToken) return;
      renderTable(data);
    } catch (error) {
      if (token !== loadToken) return;
      tableHost.replaceChildren(errorState(error, reload));
      pagerLabel.textContent = "";
      prevBtn.disabled = true;
      nextBtn.disabled = true;
    }
  }

  function applyFilters() {
    state.product = productInput.value.trim();
    state.account = accountInput.value.trim();
    state.key = keySelect.value;
    state.page = 1;
    selected.clear();
    updateSelection();
    reload();
  }

  prevBtn.addEventListener("click", () => {
    if (state.page <= 1) return;
    state.page -= 1;
    reload();
  });
  nextBtn.addEventListener("click", () => {
    const total = Number(lastData?.total) || 0;
    const totalPages = Math.max(1, Math.ceil(total / state.pageSize));
    if (state.page >= totalPages) return;
    state.page += 1;
    reload();
  });
  pageSizeSelect.addEventListener("change", () => {
    state.pageSize = Number(pageSizeSelect.value) || 20;
    applyFilters();
  });

  const queryBtn = el("button", { className: "btn primary", type: "button", onClick: applyFilters }, "查询");
  const resetBtn = el(
    "button",
    {
      className: "btn",
      type: "button",
      onClick: () => {
        productInput.value = "";
        accountInput.value = "";
        keySelect.value = "";
        state.key = "";
        applyFilters();
      },
    },
    "重置",
  );
  const exportBtn = el(
    "button",
    {
      className: "btn",
      type: "button",
      onClick: async () => {
        exportBtn.disabled = true;
        actionStatus.textContent = "导出 CSV 中…";
        try {
          await downloadFile("/tags/untagged", {
            query: {
              product: productInput.value.trim(),
              account: accountInput.value.trim(),
              key: keySelect.value,
              format: "csv",
            },
            filename: `untagged-${isoDate()}.csv`,
          });
          actionStatus.textContent = "CSV 已开始下载";
        } catch (error) {
          actionStatus.textContent = `导出失败：${error?.message || error}`;
        } finally {
          exportBtn.disabled = false;
        }
      },
    },
    "导出 CSV",
  );
  const selectPageBtn = el(
    "button",
    {
      className: "btn small",
      type: "button",
      onClick: () => {
        for (const row of lastData?.items || []) selected.add(row.resource_id);
        updateSelection();
        if (lastData) renderTable(lastData);
      },
    },
    "全选本页",
  );
  const clearSelectionBtn = el(
    "button",
    {
      className: "btn small",
      type: "button",
      onClick: () => {
        selected.clear();
        updateSelection();
        if (lastData) renderTable(lastData);
      },
    },
    "清空选择",
  );

  const cloudText = el("span", { text: "同步写入云上（apply_cloud=true）" });
  cloudText.addEventListener("click", () => {
    applyCloudCheckbox.checked = !applyCloudCheckbox.checked;
  });

  bindBtn.addEventListener("click", async () => {
    if (!selected.size) {
      bindStatus.textContent = "请先勾选待补标资源";
      return;
    }
    const key = setKeyInput.value.trim();
    const value = setValueInput.value.trim();
    const setTags = {};
    if (key) setTags[key] = value;
    const remove = removeInput.value
      .split(/[,，]/)
      .map((item) => item.trim())
      .filter(Boolean);
    if (!Object.keys(setTags).length && !remove.length) {
      bindStatus.textContent = "请填写要绑定的标签键值或要移除的键";
      return;
    }
    const applyCloud = applyCloudCheckbox.checked;
    bindBtn.disabled = true;
    bindStatus.textContent = applyCloud ? "正在写入云上并更新本地…" : "正在更新本地标签快照…";
    try {
      const result = await api("/tags/batch-bind", {
        method: "POST",
        body: {
          resource_ids: [...selected],
          set: setTags,
          remove,
          apply_cloud: applyCloud,
        },
      });
      const modeText = result.apply_cloud ? "已写入云上" : "仅本地，未写云";
      const jobText = result.job_id ? ` · 作业 ${result.job_id.slice(0, 8)}` : "";
      const failedText = result.failed ? `，${result.failed} 个失败` : "";
      bindStatus.textContent = `已更新 ${result.updated} 个资源${failedText}（${modeText}${jobText}）`;
      setKeyInput.value = "";
      setValueInput.value = "";
      removeInput.value = "";
      selected.clear();
      updateSelection();
      await reload();
      onChanged?.();
    } catch (error) {
      const code = error?.code ? `[${error.code}] ` : "";
      bindStatus.textContent = `打标失败：${code}${error?.message || error}`;
    } finally {
      bindBtn.disabled = false;
    }
  });

  const node = panel(
    title,
    { actions: selectionStatus },
    el(
      "div",
      { className: "toolbar" },
      el("div", { className: "field" }, el("span", { text: "产品 / 类型" }), productInput),
      el("div", { className: "field" }, el("span", { text: "账号" }), accountInput),
      el("div", { className: "field" }, el("span", { text: "缺失必打键" }), keySelect),
      el("div", { className: "field" }, el("span", { text: "每页" }), pageSizeSelect),
      queryBtn,
      resetBtn,
      exportBtn,
      actionStatus,
    ),
    el(
      "div",
      { className: "toolbar" },
      selectPageBtn,
      clearSelectionBtn,
      el("div", { className: "field" }, el("span", { text: "标签键" }), setKeyInput),
      el("div", { className: "field" }, el("span", { text: "标签值" }), setValueInput),
      el("div", { className: "field" }, el("span", { text: "移除键" }), removeInput),
      el("div", { className: "check-field" }, applyCloudCheckbox, cloudText),
      bindBtn,
      bindStatus,
    ),
    el(
      "ul",
      { className: "muted small" },
      el("li", {
        text: "默认仅更新本地资源快照，不调用云上接口；只有显式勾选 apply_cloud=true 才调用阿里云 TagResources。",
      }),
      el("li", {
        text: "写云受 RAM 打标权限约束，失败会如实返回 CLOUD_TAG_FAILED(502) 并记录失败作业，本地不落库，不伪造成功。",
      }),
      el("li", {
        text: "不支持标签的产品（如 slb）降级使用资源组兜底，清单中标 source=resource_group 并展示兜底资源组。",
      }),
    ),
    tableHost,
    pager,
  );

  return { node, reload };
}
