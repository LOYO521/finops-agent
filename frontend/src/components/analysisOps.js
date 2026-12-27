/**
 * Agent 分析页的运营面板：优化规则/任务、预算与告警、日成本异常。
 * 以及共享的弹窗（表单弹窗 / 引用原文弹窗）与时间格式化工具。
 */

import { api, currentPeriod, fmtMoney, fmtPct } from "../api/client.js";
import { el, panel } from "./dom.js";
import { emptyState, errorState, loadingState, notice } from "./state.js";
import { dataTable } from "./table.js";

/* ---------------- 共享工具 ---------------- */

export function fmtTime(iso) {
  if (!iso) return "-";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("zh-CN", { hour12: false });
}

const RISK_META = {
  high: ["高", "bad"],
  mid: ["中", "warn"],
  low: ["低", "ok"],
};

export function riskTag(level) {
  const [label, variant] = RISK_META[level] || [level || "未知", "muted-tag"];
  return el("span", { className: `tag ${variant}`, text: label });
}

const TASK_STATUS_META = {
  pending: ["待处理", "muted-tag"],
  in_progress: ["处理中", "warn"],
  done: ["已完成", "ok"],
  ignored: ["已忽略", "bad"],
};

function taskStatusTag(task) {
  const [fallbackLabel, variant] = TASK_STATUS_META[task.status] || [
    task.status || "未知",
    "muted-tag",
  ];
  return el("span", {
    className: `tag ${variant}`,
    text: task.status_label || fallbackLabel,
  });
}

function pctOrDash(value, digits = 1) {
  if (value === null || value === undefined || value === "") return "-";
  return fmtPct(value, digits);
}

function errorText(error) {
  const code = error?.code ? `[${error.code}] ` : "";
  return `${code}${error?.message || error}`;
}

/* ---------------- 共享弹窗 ---------------- */

let activeModalClose = null;

export function closeModal() {
  if (activeModalClose) {
    const close = activeModalClose;
    activeModalClose = null;
    close();
  }
}

/**
 * 打开通用弹窗：Esc / 点击遮罩 / 关闭按钮均可关闭。
 * content 与 footer 为 DOM 节点或 null。
 */
export function openModal({ title, subtitle = "", content = null, footer = null }) {
  closeModal();
  const dialog = el(
    "div",
    { className: "modal", role: "dialog", "aria-modal": "true", "aria-label": title || "对话框" },
    el(
      "div",
      { className: "modal-head" },
      el(
        "div",
        {},
        el("strong", { text: title || "对话框" }),
        subtitle ? el("div", { className: "muted small", text: subtitle }) : null,
      ),
      el(
        "button",
        {
          className: "btn small modal-close",
          type: "button",
          "aria-label": "关闭",
          onClick: () => closeModal(),
        },
        "关闭",
      ),
    ),
    content ? el("div", { className: "modal-body" }, content) : null,
    footer ? el("div", { className: "modal-foot" }, footer) : null,
  );
  const mask = el("div", { className: "modal-mask" }, dialog);
  const onKey = (event) => {
    if (event.key === "Escape") closeModal();
  };
  mask.addEventListener("click", (event) => {
    if (event.target === mask) closeModal();
  });
  document.addEventListener("keydown", onKey);
  const close = () => {
    document.removeEventListener("keydown", onKey);
    mask.remove();
  };
  activeModalClose = close;
  document.body.append(mask);
  return close;
}

/**
 * 表单弹窗：字段由 { name, label, value, placeholder, required, type, rows, inputmode } 描述。
 * onSubmit 收到填写值的 map（全部 string）；抛错时在弹窗内展示错误且不关闭。
 */
export function openFormModal({ title, subtitle = "", fields = [], confirmText = "确定", onSubmit }) {
  const inputs = new Map();
  const errorSlot = el("div", { className: "small status-error" });
  const form = el("form", { className: "modal-form" });
  for (const field of fields) {
    const control =
      field.type === "textarea"
        ? el("textarea", {
            rows: String(field.rows || 3),
            placeholder: field.placeholder || "",
          })
        : el("input", {
            type: field.type || "text",
            placeholder: field.placeholder || "",
            inputmode: field.inputmode || undefined,
          });
    control.value = field.value ?? "";
    if (field.name) inputs.set(field.name, control);
    form.append(
      el(
        "div",
        { className: "field" },
        el("span", { text: field.label || field.name }),
        control,
      ),
    );
  }
  const submitBtn = el("button", { className: "btn primary", type: "submit" }, confirmText);
  const cancelBtn = el(
    "button",
    { className: "btn", type: "button", onClick: () => closeModal() },
    "取消",
  );
  form.append(errorSlot, el("div", { className: "chip-row" }, submitBtn, cancelBtn));

  let submitting = false;
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (submitting) return;
    const values = {};
    for (const [name, input] of inputs.entries()) values[name] = input.value.trim();
    for (const field of fields) {
      if (field.required && !values[field.name]) {
        errorSlot.textContent = `请填写${field.label || field.name}`;
        inputs.get(field.name)?.focus();
        return;
      }
    }
    submitting = true;
    submitBtn.disabled = true;
    errorSlot.textContent = "";
    try {
      await onSubmit(values);
      closeModal();
    } catch (error) {
      errorSlot.textContent = errorText(error);
    } finally {
      submitting = false;
      submitBtn.disabled = false;
    }
  });

  openModal({ title, subtitle, content: form });
  const firstInput = inputs.values().next().value;
  if (firstInput) firstInput.focus();
}

/* ---------------- 优化规则与任务面板 ---------------- */

function formatConditionValue(value) {
  if (value === null || value === undefined) return "-";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function formatConditions(conditions) {
  if (!conditions?.length) return "-";
  return conditions
    .map((item) => `${item.field} ${item.op} ${formatConditionValue(item.value)}`)
    .join(" 且 ");
}

export function createOptimizationPanel() {
  const state = {
    period: currentPeriod(),
    status: "",
    ruleCode: "",
    rules: [],
    scanning: false,
  };

  const status = el("span", { className: "muted small" });
  const scanSlot = el("div", { className: "stack-gap", style: { marginBottom: "10px" } });
  const rulesSummary = el("summary", { text: "规则清单（加载中…）" });
  const rulesBody = el("div", { className: "rules-body" });
  const tasksBody = el("div");
  const ruleSelect = el(
    "select",
    { "aria-label": "规则筛选" },
    el("option", { value: "", text: "全部规则" }),
  );

  const periodInput = el("input", {
    type: "month",
    value: state.period,
    "aria-label": "优化扫描账期",
    onChange: (event) => {
      state.period = event.target.value || state.period;
      reload();
    },
  });

  const statusSelect = el(
    "select",
    {
      "aria-label": "任务状态筛选",
      onChange: (event) => {
        state.status = event.target.value;
        reload();
      },
    },
    el("option", { value: "", text: "全部状态" }),
    el("option", { value: "pending", text: "待处理" }),
    el("option", { value: "in_progress", text: "处理中" }),
    el("option", { value: "done", text: "已完成" }),
    el("option", { value: "ignored", text: "已忽略" }),
  );

  ruleSelect.addEventListener("change", () => {
    state.ruleCode = ruleSelect.value;
    reload();
  });

  const ownerInput = el("input", {
    type: "text",
    placeholder: "负责人筛选",
    "aria-label": "负责人筛选",
    style: { width: "130px" },
  });

  const scanBtn = el(
    "button",
    { className: "btn primary", type: "button", onClick: () => scan() },
    "扫描生成优化任务",
  );
  const refreshBtn = el("button", { className: "btn", type: "button", onClick: () => reload() }, "刷新");

  function taskQuery() {
    return {
      period: state.period,
      status: state.status || undefined,
      rule_code: state.ruleCode || undefined,
      owner: ownerInput.value.trim() || undefined,
      limit: 200,
    };
  }

  function ruleTitle(code) {
    const rule = state.rules.find((item) => item.code === code);
    return rule?.title || "";
  }

  function renderRuleOptions() {
    const current = state.ruleCode;
    ruleSelect.replaceChildren(
      el("option", { value: "", text: "全部规则" }),
      ...state.rules.map((rule) =>
        el("option", { value: rule.code, text: `${rule.code} · ${rule.title}` }),
      ),
    );
    ruleSelect.value = current;
    if (ruleSelect.value !== current) {
      state.ruleCode = "";
      ruleSelect.value = "";
    }
  }

  function renderRules(total) {
    rulesSummary.textContent = `规则清单（${total ?? state.rules.length} 条：闲置实例 / 规格降配 / 未挂载云盘 / 闲置 EIP / 付费转换 / 抢占式替换 / 快照冗余 / 临时资源到期）`;
    rulesBody.replaceChildren(
      dataTable({
        className: "opt-rules",
        columns: [
          {
            key: "rule",
            label: "规则",
            render: (row) =>
              el(
                "div",
                { className: "cell-wrap-full" },
                el("strong", { text: row.title }),
                el("div", { className: "muted small mono", text: row.code }),
                (row.resource_types || []).length
                  ? el("div", {
                      className: "muted small",
                      text: (row.resource_types || []).join(" / "),
                    })
                  : null,
              ),
          },
          {
            key: "problem",
            label: "问题",
            render: (row) => el("span", { className: "cell-wrap-full", text: row.problem }),
          },
          {
            key: "conditions",
            label: "触发条件",
            render: (row) => el("span", { className: "cell-wrap-full", text: formatConditions(row.conditions) }),
          },
          {
            key: "window_days",
            label: "窗口",
            render: (row) => (row.window_days > 0 ? `${row.window_days} 天` : "即时"),
          },
          {
            key: "action",
            label: "建议动作",
            render: (row) => el("span", { className: "cell-wrap-full", text: row.action }),
          },
          {
            key: "saving_ratio",
            label: "节省系数",
            align: "num",
            render: (row) => {
              const ratio = Number(row.saving_ratio);
              return Number.isFinite(ratio) ? fmtPct(ratio * 100, 0) : String(row.saving_ratio ?? "-");
            },
          },
          { key: "risk_level", label: "风险", render: (row) => riskTag(row.risk_level) },
          {
            key: "doc_id",
            label: "知识引用",
            render: (row) =>
              row.doc_id
                ? el("span", { className: "mono", title: `知识库引用 doc_id：${row.doc_id}`, text: row.doc_id })
                : el("span", { className: "muted small", text: "-" }),
          },
        ],
        rows: state.rules,
        empty: "暂无优化规则",
      }),
    );
  }

  async function patchTask(task, payload, actionText) {
    try {
      await api(`/optimization/tasks/${task.task_id}`, { method: "PATCH", body: payload });
      status.textContent = `任务 ${task.task_id.slice(0, 8)} ${actionText}`;
      await loadTasks();
    } catch (error) {
      status.textContent = `操作失败：${errorText(error)}`;
    }
  }

  function transitionButton(task, label, nextStatus, variant = "") {
    const btn = el(
      "button",
      { className: `btn small${variant ? ` ${variant}` : ""}`, type: "button" },
      label,
    );
    btn.addEventListener("click", async () => {
      btn.disabled = true;
      await patchTask(task, { status: nextStatus }, `状态已更新为 ${nextStatus}`);
      if (btn.isConnected) btn.disabled = false;
    });
    return btn;
  }

  function openIgnoreModal(task) {
    openFormModal({
      title: "忽略优化任务",
      subtitle: `${task.rule_code} · ${task.resource_id} · 影响 ¥${fmtMoney(task.impact_amount)}`,
      fields: [
        {
          name: "ignore_reason",
          label: "忽略理由（必填）",
          type: "textarea",
          rows: 3,
          required: true,
          placeholder: "例如：生产核心实例，低负载但不可停机",
          value: task.ignore_reason || "",
        },
      ],
      confirmText: "确认忽略",
      onSubmit: async (values) => {
        await api(`/optimization/tasks/${task.task_id}`, {
          method: "PATCH",
          body: { status: "ignored", ignore_reason: values.ignore_reason },
        });
        status.textContent = `任务 ${task.task_id.slice(0, 8)} 已忽略`;
        await loadTasks().catch(() => {});
      },
    });
  }

  function renderTasks(items) {
    tasksBody.replaceChildren(
      dataTable({
        className: "opt-tasks",
        columns: [
          {
            key: "rule",
            label: "规则",
            render: (row) =>
              el(
                "div",
                { className: "cell-wrap-full" },
                el("strong", { className: "mono", text: row.rule_code }),
                ruleTitle(row.rule_code)
                  ? el("div", { className: "small", text: ruleTitle(row.rule_code) })
                  : null,
                el("div", { className: "muted small", text: `${row.period} · ${row.task_id.slice(0, 8)}` }),
              ),
          },
          {
            key: "resource",
            label: "资源",
            render: (row) =>
              el(
                "div",
                { className: "cell-wrap-full" },
                el("span", {
                  className: "mono cell-ellipsis wide",
                  title: row.resource_id || "",
                  text: row.resource_id || "-",
                }),
                el("div", { className: "muted small", text: row.resource_type || "-" }),
              ),
          },
          {
            key: "problem",
            label: "问题与建议",
            render: (row) =>
              el(
                "div",
                { className: "cell-wrap-full" },
                el("div", { text: row.problem }),
                el("div", { className: "muted small", text: `建议：${row.recommendation}` }),
              ),
          },
          {
            key: "impact_amount",
            label: "影响金额",
            align: "num",
            render: (row) => `¥${fmtMoney(row.impact_amount)}`,
          },
          { key: "risk_level", label: "风险", render: (row) => riskTag(row.risk_level) },
          {
            key: "status",
            label: "状态",
            render: (row) =>
              el(
                "div",
                { className: "cell-wrap-full" },
                taskStatusTag(row),
                row.status === "ignored"
                  ? el("div", {
                      className: "muted small",
                      style: { marginTop: "4px" },
                      text: `理由：${row.ignore_reason || "-"}`,
                    })
                  : null,
              ),
          },
          {
            key: "owner",
            label: "负责人",
            render: (row) => {
              const input = el("input", {
                type: "text",
                value: row.owner || "",
                placeholder: "未指派",
                "aria-label": "任务负责人",
                title: "留空保存可清空负责人",
              });
              const assignBtn = el(
                "button",
                { className: "btn small", type: "button", title: "保存负责人" },
                "指派",
              );
              assignBtn.addEventListener("click", async () => {
                assignBtn.disabled = true;
                const owner = input.value.trim();
                await patchTask(
                  row,
                  { owner },
                  owner ? `已指派给 ${owner}` : "已清空负责人",
                );
                if (assignBtn.isConnected) assignBtn.disabled = false;
              });
              return el("div", { className: "owner-cell" }, input, assignBtn);
            },
          },
          {
            key: "actions",
            label: "操作",
            render: (row) => {
              if (row.status === "done" || row.status === "ignored") {
                return el("span", { className: "muted small", text: "—" });
              }
              const buttons = [];
              if (row.status === "pending") {
                buttons.push(
                  transitionButton(row, "开始处理", "in_progress"),
                );
              } else if (row.status === "in_progress") {
                buttons.push(transitionButton(row, "退回待处理", "pending"));
              }
              buttons.push(transitionButton(row, "完成", "done"));
              const ignoreBtn = el("button", { className: "btn small", type: "button" }, "忽略");
              ignoreBtn.addEventListener("click", () => openIgnoreModal(row));
              buttons.push(ignoreBtn);
              return el("div", { className: "chip-row action-cell" }, buttons);
            },
          },
        ],
        rows: items,
        empty: "暂无优化任务，可点击「扫描生成优化任务」",
      }),
    );
  }

  async function loadTasks() {
    try {
      const data = await api("/optimization/tasks", { query: taskQuery() });
      const items = data.items || [];
      renderTasks(items);
      status.textContent = `共 ${data.total ?? items.length} 个任务`;
    } catch (error) {
      tasksBody.replaceChildren(errorState(error, reload));
      status.textContent = "";
    }
  }

  async function reload() {
    status.textContent = "加载中…";
    tasksBody.replaceChildren(loadingState());
    try {
      const [rules, tasks] = await Promise.all([
        api("/optimization/rules"),
        api("/optimization/tasks", { query: taskQuery() }),
      ]);
      state.rules = rules.items || [];
      renderRuleOptions();
      renderRules(rules.total ?? state.rules.length);
      const items = tasks.items || [];
      renderTasks(items);
      status.textContent = `共 ${tasks.total ?? items.length} 个任务`;
    } catch (error) {
      tasksBody.replaceChildren(errorState(error, reload));
      status.textContent = "";
    }
  }

  async function scan() {
    if (state.scanning) return;
    state.scanning = true;
    scanBtn.disabled = true;
    status.textContent = "扫描中（单次 ≤5 分钟，超过 1000 资源自动分批并发）…";
    try {
      const result = await api("/optimization/scan", {
        method: "POST",
        body: { period: state.period },
      });
      scanSlot.replaceChildren(
        notice(
          `扫描完成：账期 ${result.period} · 规则 ${result.rules_applied} 条 · 扫描资源 ${result.scanned_resources} 个 · ` +
            `命中 ${result.matched_findings} 条 · 新建任务 ${result.tasks_created} / 更新 ${result.tasks_updated} · ` +
            `批次 ${result.batches} · 耗时 ${result.duration_ms} ms`,
        ),
      );
      status.textContent = `扫描完成（${result.duration_ms} ms）`;
      await loadTasks();
    } catch (error) {
      scanSlot.replaceChildren(errorState(error, () => scan()));
      status.textContent = `扫描失败：${errorText(error)}`;
    } finally {
      state.scanning = false;
      scanBtn.disabled = false;
    }
  }

  const node = panel(
    "优化规则与任务",
    {
      actions: el("span", {
        className: "muted small",
        text: "每条规则输出问题 / 影响金额 / 建议动作 / 风险等级 / 知识库引用；任务可指派 owner 并流转状态",
      }),
    },
    el(
      "div",
      { className: "toolbar", style: { marginBottom: "12px" } },
      el("div", { className: "field" }, el("span", { text: "账期" }), periodInput),
      el("div", { className: "field" }, el("span", { text: "任务状态" }), statusSelect),
      el("div", { className: "field" }, el("span", { text: "规则" }), ruleSelect),
      el("div", { className: "field" }, el("span", { text: "负责人" }), ownerInput),
      el("button", { className: "btn", type: "button", onClick: () => reload() }, "查询任务"),
      scanBtn,
      refreshBtn,
      status,
    ),
    scanSlot,
    el(
      "details",
      { className: "details-box", style: { marginBottom: "12px" } },
      rulesSummary,
      rulesBody,
    ),
    el("div", { className: "subsection-title", text: "优化任务" }),
    tasksBody,
  );

  reload();

  return { node, reload };
}

/* ---------------- 预算与告警面板 ---------------- */

function scopeTypeLabel(type) {
  if (type === "cost_center") return "成本中心";
  if (type === "project") return "项目";
  return type || "-";
}

function parseThresholds(text) {
  const raw = String(text || "").trim();
  if (!raw) return { ok: true, values: null };
  const parts = raw
    .split(/[,，\s]+/)
    .filter(Boolean)
    .map((part) => Number(part));
  if (!parts.length || parts.some((value) => !Number.isInteger(value) || value < 1 || value > 100)) {
    return { ok: false, values: null };
  }
  return { ok: true, values: parts };
}

function thresholdChips(thresholds) {
  if (!thresholds?.length) return el("span", { className: "muted small", text: "默认" });
  return el(
    "div",
    { className: "chip-row" },
    thresholds.map((value) => el("span", { className: "chip", text: `${value}%` })),
  );
}

function alertChannelChips(channels) {
  if (!channels?.length) {
    return el("span", { className: "muted small", text: "未配置通知通道" });
  }
  return el(
    "div",
    { className: "chip-row" },
    channels.map((channel) => {
      const variant = channel.ok ? "ok" : channel.skipped ? "warn" : "bad";
      const stateText = channel.ok ? "已发送" : channel.skipped ? "跳过" : "失败";
      return el("span", {
        className: `chip ${variant}`,
        title: channel.detail || "",
        text: `${channel.channel} ${stateText}`,
      });
    }),
  );
}

const ALERT_LEVEL_VARIANT = { exceeded: "bad", critical: "warn", warning: "warn" };

export function createBudgetPanel() {
  const state = { period: currentPeriod() };

  const status = el("span", { className: "muted small" });
  const formStatus = el("span", { className: "muted small" });
  const evalSlot = el("div", { className: "stack-gap", style: { marginBottom: "10px" } });
  const budgetsBody = el("div");
  const alertsBody = el("div");

  const periodInput = el("input", {
    type: "month",
    value: state.period,
    "aria-label": "预算账期",
    onChange: (event) => {
      state.period = event.target.value || state.period;
      load();
    },
  });
  const scopeTypeSelect = el(
    "select",
    { "aria-label": "预算范围类型" },
    el("option", { value: "cost_center", text: "成本中心" }),
    el("option", { value: "project", text: "项目" }),
  );
  const scopeValueInput = el("input", {
    type: "text",
    placeholder: "成本中心 / 项目名称",
    "aria-label": "预算范围值",
    style: { width: "160px" },
  });
  const amountInput = el("input", {
    type: "text",
    inputmode: "decimal",
    placeholder: "例如 5000",
    "aria-label": "月预算金额",
    style: { width: "120px" },
  });
  const ownerInput = el("input", {
    type: "text",
    placeholder: "通知 @owner",
    "aria-label": "预算负责人",
    style: { width: "120px" },
  });
  const thresholdsInput = el("input", {
    type: "text",
    value: "50,80,100",
    placeholder: "50,80,100",
    title: "三级告警阈值（%），逗号分隔",
    "aria-label": "告警阈值",
    style: { width: "110px" },
  });

  const saveBtn = el("button", { className: "btn primary", type: "button" }, "保存预算");
  const evaluateBtn = el("button", { className: "btn", type: "button" }, "运行预算评估");
  const refreshBtn = el("button", { className: "btn", type: "button", onClick: () => load() }, "刷新");

  async function saveBudget() {
    const scopeValue = scopeValueInput.value.trim();
    const amountText = amountInput.value.trim();
    if (!scopeValue) {
      formStatus.textContent = "请填写范围值（成本中心或项目名称）";
      return;
    }
    if (!/^\d+(\.\d+)?$/.test(amountText) || Number(amountText) <= 0) {
      formStatus.textContent = "月预算金额需为大于 0 的数字（可带小数）";
      return;
    }
    const parsed = parseThresholds(thresholdsInput.value);
    if (!parsed.ok) {
      formStatus.textContent = "阈值格式示例：50,80,100（1~100 的整数）";
      return;
    }
    const body = {
      scope_type: scopeTypeSelect.value,
      scope_value: scopeValue,
      period: state.period,
      amount: amountText,
      currency: "CNY",
      owner: ownerInput.value.trim(),
    };
    if (parsed.values?.length) body.thresholds = parsed.values;
    saveBtn.disabled = true;
    formStatus.textContent = "保存中…";
    try {
      const saved = await api("/budgets", { method: "POST", body });
      formStatus.textContent = `已保存预算：${scopeTypeLabel(saved.scope_type)} ${saved.scope_value} · ¥${fmtMoney(saved.amount)}`;
      await load();
    } catch (error) {
      formStatus.textContent = `保存失败：${errorText(error)}`;
    } finally {
      saveBtn.disabled = false;
    }
  }

  async function evaluate() {
    evaluateBtn.disabled = true;
    evalSlot.replaceChildren(loadingState("预算评估中…"));
    try {
      const result = await api("/budgets/evaluate", {
        method: "POST",
        body: { period: state.period },
      });
      evalSlot.replaceChildren(
        result.triggered
          ? notice(
              `评估完成：账期 ${result.period} · 预算 ${result.total_budgets} 个 · 本次新触发 ${result.triggered} 条告警；` +
                `已按 50/80/100 三级阈值生成告警记录并尝试通知（钉钉 / 邮件 / Webhook，@owner），通道结果见下方告警表。`,
            )
          : el("div", {
              className: "muted small",
              text: `评估完成：账期 ${result.period} · 预算 ${result.total_budgets} 个 · 未触发新告警。`,
            }),
      );
      await load();
    } catch (error) {
      evalSlot.replaceChildren(errorState(error, () => evaluate()));
    } finally {
      evaluateBtn.disabled = false;
    }
  }

  saveBtn.addEventListener("click", () => saveBudget());
  evaluateBtn.addEventListener("click", () => evaluate());

  function openEditBudget(budget) {
    openFormModal({
      title: "编辑预算",
      subtitle: `${scopeTypeLabel(budget.scope_type)} · ${budget.scope_value} · ${budget.period}`,
      fields: [
        {
          name: "amount",
          label: "月预算（元）",
          value: budget.amount,
          placeholder: "大于 0 的数字",
          required: true,
          inputmode: "decimal",
        },
        { name: "owner", label: "负责人（通知 @owner）", value: budget.owner || "" },
        {
          name: "thresholds",
          label: "告警阈值（%，逗号分隔，留空保持原阈值）",
          value: (budget.thresholds || []).join(", "),
          placeholder: "50,80,100",
        },
      ],
      confirmText: "保存修改",
      onSubmit: async (values) => {
        if (!/^\d+(\.\d+)?$/.test(values.amount) || Number(values.amount) <= 0) {
          throw new Error("月预算金额需为大于 0 的数字（可带小数）");
        }
        const parsed = parseThresholds(values.thresholds);
        if (!parsed.ok) throw new Error("阈值格式示例：50,80,100（1~100 的整数）");
        const body = { amount: values.amount, owner: values.owner };
        if (parsed.values?.length) body.thresholds = parsed.values;
        await api(`/budgets/${budget.budget_id}`, { method: "PUT", body });
        formStatus.textContent = `已更新预算：${scopeTypeLabel(budget.scope_type)} ${budget.scope_value}`;
        await load();
      },
    });
  }

  async function removeBudget(budget) {
    const confirmed = window.confirm(
      `确定删除预算「${scopeTypeLabel(budget.scope_type)} · ${budget.scope_value} · ${budget.period}」？该操作不可恢复（已产生的告警保留）。`,
    );
    if (!confirmed) return;
    try {
      await api(`/budgets/${budget.budget_id}`, { method: "DELETE" });
      formStatus.textContent = `已删除预算：${scopeTypeLabel(budget.scope_type)} ${budget.scope_value}`;
      await load();
    } catch (error) {
      formStatus.textContent = `删除失败：${errorText(error)}`;
    }
  }

  function renderBudgets(items) {
    budgetsBody.replaceChildren(
      dataTable({
        className: "budget-table",
        columns: [
          {
            key: "scope",
            label: "范围",
            render: (row) =>
              el(
                "div",
                { className: "cell-wrap-full" },
                el("span", { className: "tag tech", text: scopeTypeLabel(row.scope_type) }),
                el("span", {
                  className: "mono",
                  style: { marginLeft: "6px" },
                  title: row.scope_value,
                  text: row.scope_value,
                }),
              ),
          },
          { key: "period", label: "账期" },
          {
            key: "amount",
            label: "月预算（元）",
            align: "num",
            render: (row) => `¥${fmtMoney(row.amount)}`,
          },
          {
            key: "owner",
            label: "负责人",
            render: (row) =>
              row.owner
                ? el("span", { text: row.owner })
                : el("span", { className: "muted small", text: "-" }),
          },
          { key: "thresholds", label: "告警阈值", render: (row) => thresholdChips(row.thresholds) },
          {
            key: "updated_at",
            label: "更新时间",
            render: (row) => fmtTime(row.updated_at || row.created_at),
          },
          {
            key: "actions",
            label: "操作",
            render: (row) => {
              const editBtn = el("button", { className: "btn small", type: "button" }, "编辑");
              editBtn.addEventListener("click", () => openEditBudget(row));
              const deleteBtn = el("button", { className: "btn small", type: "button" }, "删除");
              deleteBtn.addEventListener("click", () => removeBudget(row));
              return el("div", { className: "chip-row action-cell" }, editBtn, deleteBtn);
            },
          },
        ],
        rows: items,
        empty: "该账期尚未配置预算，可在上方表单中按成本中心 / 项目设置月预算",
      }),
    );
  }

  function renderAlerts(items) {
    alertsBody.replaceChildren(
      dataTable({
        className: "budget-alerts",
        columns: [
          {
            key: "level",
            label: "级别",
            render: (row) =>
              el(
                "div",
                { className: "cell-wrap-full" },
                el("span", {
                  className: `tag ${ALERT_LEVEL_VARIANT[row.level] || "warn"}`,
                  text: row.level_label || row.level || "-",
                }),
                el("div", { className: "muted small", text: `阈值 ≥${row.threshold_pct}%` }),
              ),
          },
          {
            key: "scope",
            label: "范围",
            render: (row) =>
              el(
                "div",
                { className: "cell-wrap-full" },
                el("div", { className: "small muted", text: scopeTypeLabel(row.scope_type) }),
                el("span", { className: "mono", title: row.scope_value, text: row.scope_value }),
              ),
          },
          { key: "period", label: "账期" },
          {
            key: "spent",
            label: "花费 / 预算",
            align: "num",
            render: (row) =>
              el(
                "div",
                {},
                el("div", { text: `¥${fmtMoney(row.spent)}` }),
                el("div", { className: "muted small", text: `/ ¥${fmtMoney(row.amount)}` }),
              ),
          },
          {
            key: "usage_pct",
            label: "使用率",
            align: "num",
            render: (row) => {
              const usage = Number(row.usage_pct);
              const variant = usage >= 100 ? "bad" : usage >= 80 ? "warn" : "ok";
              return el("span", {
                className: `tag ${variant}`,
                text: pctOrDash(row.usage_pct),
              });
            },
          },
          {
            key: "message",
            label: "告警内容",
            render: (row) => el("span", { className: "cell-wrap-full", text: row.message }),
          },
          {
            key: "channels",
            label: "通知通道",
            render: (row) => alertChannelChips(row.channels),
          },
          {
            key: "notified_at",
            label: "通知时间",
            render: (row) => fmtTime(row.notified_at || row.created_at),
          },
        ],
        rows: items,
        empty: "暂无预算告警记录，可点击「运行预算评估」按当前账期账单计算",
      }),
    );
  }

  async function load() {
    status.textContent = "加载中…";
    budgetsBody.replaceChildren(loadingState());
    alertsBody.replaceChildren(loadingState());
    try {
      const [budgets, alerts] = await Promise.all([
        api("/budgets", { query: { period: state.period } }),
        api("/budgets/alerts", { query: { period: state.period } }),
      ]);
      const budgetItems = budgets.items || [];
      const alertItems = alerts.items || [];
      renderBudgets(budgetItems);
      renderAlerts(alertItems);
      status.textContent = `账期 ${budgets.period} · 预算 ${budgets.total ?? budgetItems.length} 个 · 告警 ${alerts.total ?? alertItems.length} 条`;
    } catch (error) {
      budgetsBody.replaceChildren(errorState(error, load));
      alertsBody.replaceChildren(emptyState("告警数据加载失败，请重试"));
      status.textContent = "";
    }
  }

  const node = panel(
    "预算与告警",
    {
      actions: el("span", {
        className: "muted small",
        text: "按成本中心 / 项目设月预算，50/80/100 三级阈值告警，通知钉钉 / 邮件 / Webhook 并 @owner",
      }),
    },
    el(
      "div",
      { className: "form-card", style: { marginBottom: "12px" } },
      el(
        "div",
        { className: "toolbar" },
        el("div", { className: "field" }, el("span", { text: "账期" }), periodInput),
        el("div", { className: "field" }, el("span", { text: "范围类型" }), scopeTypeSelect),
        el("div", { className: "field" }, el("span", { text: "范围值" }), scopeValueInput),
        el("div", { className: "field" }, el("span", { text: "月预算（元）" }), amountInput),
        el("div", { className: "field" }, el("span", { text: "负责人" }), ownerInput),
        el("div", { className: "field" }, el("span", { text: "阈值（%）" }), thresholdsInput),
        saveBtn,
        evaluateBtn,
        refreshBtn,
      ),
      el(
        "div",
        { className: "chip-row", style: { alignItems: "center" } },
        formStatus,
        status,
      ),
    ),
    evalSlot,
    el("div", { className: "subsection-title", text: "预算列表" }),
    budgetsBody,
    el("div", { className: "subsection-title", text: "预算告警记录" }),
    alertsBody,
  );

  load();

  return { node, reload: load };
}

/* ---------------- 日成本异常面板 ---------------- */

const TRIGGER_META = {
  mom: ["日环比", "warn"],
  sigma: ["σ偏离", "bad"],
};

export function createDailyAnomalyPanel() {
  const state = { period: currentPeriod() };

  const status = el("span", { className: "muted small" });
  const summarySlot = el("div");
  const body = el("div");

  const periodInput = el("input", {
    type: "month",
    value: state.period,
    "aria-label": "日异常账期",
  });
  const dimensionSelect = el(
    "select",
    { "aria-label": "日异常维度" },
    el("option", { value: "product", text: "产品" }),
    el("option", { value: "instance", text: "实例" }),
  );
  const momInput = el("input", {
    type: "number",
    value: "30",
    min: "0.1",
    step: "1",
    "aria-label": "日环比阈值（%）",
    style: { width: "100px" },
  });
  const sigmaInput = el("input", {
    type: "number",
    value: "3",
    min: "0.1",
    step: "0.1",
    "aria-label": "σ 阈值",
    style: { width: "90px" },
  });
  const queryBtn = el("button", { className: "btn primary", type: "button", onClick: () => load() }, "查询日异常");

  function triggerChips(triggers) {
    return el(
      "div",
      { className: "chip-row" },
      (triggers || []).map((trigger) => {
        const [label, variant] = TRIGGER_META[trigger] || [trigger, "muted-tag"];
        return el("span", { className: `chip ${variant}`, text: label });
      }),
    );
  }

  async function load() {
    state.period = periodInput.value || state.period;
    const momText = String(momInput.value || "").trim();
    const sigmaText = String(sigmaInput.value || "").trim();
    summarySlot.replaceChildren();
    body.replaceChildren(loadingState());
    status.textContent = "";
    if (!(Number(momText) > 0) || !(Number(sigmaText) > 0)) {
      body.replaceChildren(
        errorState(
          { code: "VALIDATION_ERROR", message: "日环比阈值与 σ 阈值必须为大于 0 的数字" },
          load,
        ),
      );
      return;
    }
    try {
      const data = await api("/analysis/anomalies/daily", {
        query: {
          period: state.period,
          dimension: dimensionSelect.value,
          mom_threshold_pct: momText,
          sigma_threshold: sigmaText,
        },
      });
      const items = data.anomalies || [];
      summarySlot.replaceChildren(
        el("div", {
          className: "muted small",
          style: { marginBottom: "8px" },
          text:
            `账期 ${data.period} · 维度 ${data.dimension === "instance" ? "实例" : "产品"} · ` +
            `日环比阈值 >${data.mom_threshold_pct}% · 基线偏离 >${data.sigma_threshold}σ · 命中 ${items.length} 条`,
        }),
      );
      if (!items.length) {
        body.replaceChildren(emptyState("未发现触发阈值的日成本异常"));
        status.textContent = "命中 0 条";
        return;
      }
      body.replaceChildren(
        dataTable({
          className: "daily-table",
          columns: [
            { key: "date", label: "日期", render: (row) => el("span", { className: "mono", text: row.date }) },
            {
              key: "product",
              label: "产品",
              render: (row) => {
                const name = row.product_name || row.product_code || "-";
                return el(
                  "div",
                  { className: "cell-wrap-full" },
                  el("div", { text: name }),
                  row.product_code && row.product_code !== name
                    ? el("div", { className: "muted small mono", text: row.product_code })
                    : null,
                );
              },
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
                  : el("span", { className: "muted small", text: "账户级/无实例" }),
            },
            {
              key: "actual",
              label: "当日成本",
              align: "num",
              render: (row) => `¥${fmtMoney(row.actual)}`,
            },
            {
              key: "baseline_avg",
              label: "基线均值",
              align: "num",
              render: (row) => `¥${fmtMoney(row.baseline_avg)}`,
            },
            {
              key: "prev_day_cost",
              label: "前日成本",
              align: "num",
              render: (row) => `¥${fmtMoney(row.prev_day_cost)}`,
            },
            {
              key: "delta_pct",
              label: "环比",
              align: "num",
              render: (row) => pctOrDash(row.delta_pct),
            },
            { key: "sigma", label: "σ", align: "num", render: (row) => String(row.sigma ?? "-") },
            {
              key: "triggers",
              label: "触发与原因",
              render: (row) =>
                el(
                  "div",
                  { className: "cell-wrap-full" },
                  triggerChips(row.triggers),
                  row.reason
                    ? el("div", {
                        className: "muted small",
                        style: { marginTop: "4px" },
                        text: row.reason,
                      })
                    : null,
                ),
            },
          ],
          rows: items,
          empty: "未发现触发阈值的日成本异常",
        }),
      );
      status.textContent = `命中 ${items.length} 条`;
    } catch (error) {
      body.replaceChildren(errorState(error, load));
      status.textContent = "";
    }
  }

  const node = panel(
    "日成本异常",
    {
      actions: el("span", {
        className: "muted small",
        text: "日环比 > 阈值 或 超出基线 Nσ（默认 30% / 3σ）触发，定位到产品 / 实例",
      }),
    },
    el(
      "div",
      { className: "toolbar", style: { marginBottom: "12px" } },
      el("div", { className: "field" }, el("span", { text: "账期" }), periodInput),
      el("div", { className: "field" }, el("span", { text: "维度" }), dimensionSelect),
      el("div", { className: "field" }, el("span", { text: "日环比阈值（%）" }), momInput),
      el("div", { className: "field" }, el("span", { text: "σ 阈值" }), sigmaInput),
      queryBtn,
      status,
    ),
    summarySlot,
    body,
  );

  load();

  return { node, reload: load };
}
