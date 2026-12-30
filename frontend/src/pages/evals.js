/** 评测页：L2 Agent 成功率回归——基线趋势、逐条用例、schema 校验状态。 */

import { api } from "../api/client.js";
import { closeModal, openModal } from "../components/analysisOps.js";
import { el, panel } from "../components/dom.js";
import { kpiGrid } from "../components/kpi.js";
import { errorState, loadingState, notice } from "../components/state.js";
import { dataTable } from "../components/table.js";

export const meta = {
  title: "评测",
  subtitle: "L2 Agent 成功率回归 · 基线趋势 / 逐条用例 / 用例 schema 校验",
};

const CHECK_LABELS = {
  run_ok: "跑完",
  plan_ok: "plan 正确",
  tools_ok: "工具零失败",
  no_warning: "无警告",
  report_ok: "报告有效",
  not_idle: "无空转",
};

function pct(value) {
  const num = Number(value);
  return Number.isFinite(num) ? `${(num * 100).toFixed(1)}%` : "-";
}

function tsShort(text) {
  if (!text) return "-";
  return String(text).replace("T", " ").slice(5, 16);
}

/** 迷你折线：成功率随时间的走势（手写 SVG，零依赖）。 */
function trendChart(points) {
  if (!points.length) return el("div", { className: "muted small", text: "暂无全集评测结果" });
  const W = 640;
  const H = 140;
  const pad = 24;
  const n = points.length;
  const xs = (i) => (n === 1 ? W / 2 : pad + (i * (W - pad * 2)) / (n - 1));
  const ys = (v) => H - pad - v * (H - pad * 2);

  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("width", "100%");
  svg.setAttribute("height", String(H));
  svg.setAttribute("class", "eval-chart");

  // 阈值线 0.90
  const gate = document.createElementNS(svgNS, "line");
  gate.setAttribute("x1", "0");
  gate.setAttribute("x2", String(W));
  gate.setAttribute("y1", String(ys(0.9)));
  gate.setAttribute("y2", String(ys(0.9)));
  gate.setAttribute("stroke", "#c9a227");
  gate.setAttribute("stroke-dasharray", "4 3");
  gate.setAttribute("opacity", "0.7");
  svg.append(gate);

  const poly = document.createElementNS(svgNS, "polyline");
  poly.setAttribute(
    "points",
    points.map((p, i) => `${xs(i)},${ys(p.success_rate)}`).join(" "),
  );
  poly.setAttribute("fill", "none");
  poly.setAttribute("stroke", "#3b82f6");
  poly.setAttribute("stroke-width", "2");
  svg.append(poly);

  points.forEach((p, i) => {
    const dot = document.createElementNS(svgNS, "circle");
    dot.setAttribute("cx", String(xs(i)));
    dot.setAttribute("cy", String(ys(p.success_rate)));
    dot.setAttribute("r", "3");
    dot.setAttribute("fill", p.success_rate >= 0.9 ? "#22c55e" : "#ef4444");
    svg.append(dot);
  });

  return el(
    "div",
    {},
    svg,
    el("div", {
      className: "muted small",
      text: `黄虚线 = CI 门禁 90% · ${points.length} 个点（最老 → 最新）`,
    }),
  );
}

function checksCell(row) {
  const checks = row.checks || {};
  const failed = Object.entries(checks).filter(([, ok]) => !ok).map(([k]) => k);
  if (!failed.length) return el("span", { className: "tag", text: "6/6 ✓" });
  return el(
    "div",
    { className: "tag-row" },
    failed.map((k) => el("span", { className: "tag", text: `${CHECK_LABELS[k] || k} ✗` })),
  );
}

function skillsCell(row) {
  const skills = row.skills || [];
  if (!skills.length) return el("span", { className: "muted small", text: "-" });
  return el(
    "div",
    { className: "tag-row cell-tags" },
    skills.map((s) => el("span", { className: "tag mono", text: s })),
  );
}

/** 用例集表格：含 schema 校验状态。 */
function casesPanel(casesData) {
  const cases = casesData.cases || [];
  const ok = casesData.ok;
  const head = el(
    "div",
    { className: "toolbar" },
    el("span", { className: "tag", text: ok ? `schema ✓ ${cases.length} 条` : "schema ✗" }),
    el("span", {
      className: "muted small",
      text: ok
        ? `version ${casesData.version} · 更新于 ${casesData.updated || "-"}`
        : (casesData.errors || []).join("；") || casesData.error || "",
    }),
  );

  const table = dataTable({
    columns: [
      { key: "id", label: "ID" },
      { key: "category", label: "类别" },
      { key: "question", label: "问句" },
      {
        key: "expected_skills",
        label: "期望 skill",
        render: (row) => el("span", { className: "mono small", text: (row.expected_skills || []).join(", ") || "-" }),
      },
      {
        key: "assertions",
        label: "断言",
        render: (row) => {
          const bits = [];
          if (row.forbidden_skills && row.forbidden_skills.length) bits.push(`禁 ${row.forbidden_skills.length}`);
          if (row.must_contain && row.must_contain.length) bits.push(`数字 ${row.must_contain.length}`);
          if (row.expect_fail) bits.push("expect_fail");
          return el("span", { className: "muted small", text: bits.join(" · ") || "-" });
        },
      },
    ],
    rows: cases,
    empty: "暂无用例",
  });

  return panel(
    "用例集（eval/cases/agent_cases.json）",
    { actions: el("span", { className: "muted small", text: "GET /api/v1/evals/cases" }) },
    head,
    table,
  );
}

/** 进度条：宽百分比 + 状态文案。 */
function progressBar(state) {
  const pctDone = Math.round((state.progress || 0) * 100);
  const bar = el(
    "div",
    { className: "eval-progress" },
    el("div", {
      className: "eval-progress-fill",
      style: { width: `${pctDone}%` },
    }),
  );
  const statusText =
    state.status === "done"
      ? `完成：${state.passed}/${state.total} 通过`
      : state.status === "failed"
        ? `失败：${state.error || state.message || "未知错误"}`
        : `运行中 ${state.done}/${state.total} · ${state.current || ""}`;
  return el(
    "div",
    { style: { display: "grid", gap: "6px" } },
    bar,
    el(
      "div",
      { className: "toolbar" },
      el("span", { className: "tag", text: statusText }),
      el("span", { className: "muted small", text: `${pctDone}%` }),
      state.current_question
        ? el("span", { className: "muted small", text: state.current_question })
        : null,
    ),
  );
}

export async function render(view) {
  let alive = true;
  view.append(loadingState("加载评测数据…"));

  let overview;
  let latest;
  let cases;
  try {
    [overview, latest, cases] = await Promise.all([
      api("/evals/overview"),
      api("/evals/latest"),
      api("/evals/cases"),
    ]);
  } catch (err) {
    if (!alive) return;
    view.replaceChildren(errorState(err, () => render(view)));
    return;
  }
  if (!alive) return;
  view.replaceChildren();

  const sum = latest.summary || {};
  const points = overview.points || [];

  const kpis = kpiGrid([
    {
      label: "最新成功率",
      value: pct(sum.success_rate),
      hint: latest.ts ? `最新一轮 ${tsShort(latest.ts)}` : "暂无数据",
    },
    {
      label: "基线（中位数）",
      value: pct(overview.median_success_rate),
      hint: `区间 ${(overview.range || []).map(pct).join(" – ") || "-"}`,
    },
    {
      label: "回归门禁",
      value: pct(overview.gate_threshold),
      hint: "--fail-under 0.90",
    },
    {
      label: "用例数",
      value: String(sum.total ?? "-"),
      hint: `通过 ${sum.passed ?? "-"} / 失败 ${sum.failed ?? "-"}`,
    },
    {
      label: "平均工具调用",
      value: sum.avg_tool_calls ?? "-",
      hint: "越低越省 token",
    },
    {
      label: "新回归",
      value: String(sum.new_fail ?? 0),
      hint: "未登记 expect_fail 的失败",
    },
  ]);

  const failTable = dataTable({
    columns: [
      { key: "id", label: "ID" },
      { key: "category", label: "类别" },
      { key: "question", label: "问句" },
      {
        key: "status",
        label: "结果",
        render: (r) =>
          el("span", {
            className: "tag",
            text: r.passed ? "pass" : (r.expect_fail ? "known_fail" : "fail"),
          }),
      },
      { key: "checks", label: "失败维度", render: checksCell },
      { key: "fail_reason", label: "失败原因", render: (r) => el("span", { className: "small", text: r.fail_reason || "-" }) },
      { key: "skills", label: "实际 skill", render: skillsCell },
      { key: "tool_calls", label: "工具调用", render: (r) => el("span", { className: "mono", text: String(r.tool_calls ?? "-") }) },
    ],
    rows: latest.rows || [],
    empty: "暂无评测结果（先在 ECS 跑 eval/run_agent_eval.sh）",
  });

  // ---- 重跑：按钮 + 进度条 + 轮询
  const runSlot = el("div", {});
  const runBtn = el("button", { className: "btn small primary", type: "button" }, "重跑评测");
  let pollTimer = null;
  let polling = false;

  function stopPoll() {
    if (pollTimer) {
      clearTimeout(pollTimer);
      pollTimer = null;
    }
    polling = false;
  }

  async function poll(runId) {
    if (!alive) return;
    try {
      const state = await api(`/evals/run/${runId}`);
      runSlot.replaceChildren(progressBar(state));
      if (state.status === "running") {
        pollTimer = setTimeout(() => poll(runId), 2000);
      } else {
        polling = false;
        runBtn.disabled = false;
        runBtn.textContent = "重跑评测";
        if (state.status === "done") {
          runSlot.append(
            el("div", {
              className: "muted small",
              text: `结果已落盘（${state.result_file || "-"}），刷新页面查看最新基线`,
            }),
          );
        }
      }
    } catch (err) {
      polling = false;
      runBtn.disabled = false;
      runBtn.textContent = "重跑评测";
      runSlot.replaceChildren(el("div", { className: "state error", text: `轮询失败：${err?.message || err}` }));
    }
  }

  /** 二次确认：会真实消耗 LLM 额度 + 耗时 4~5 分钟，避免误点。 */
  function confirmRun() {
    if (polling) return;
    const total = (latest.summary || {}).total || (cases.cases || []).length || 18;

    const content = el(
      "div",
      { style: { display: "grid", gap: "10px" } },
      el(
        "div",
        {
          className: "tag",
          text: `将运行 ${total} 条用例（全集），逐条调用 Agent 并判分`,
        },
      ),
      el(
        "ul",
        { className: "small", style: { margin: "0", paddingLeft: "18px" } },
        [
          "预计耗时 4~5 分钟，期间每 2 秒刷新一次进度，请勿关闭或刷新页面",
          "会真实调用 LLM（DashScope），消耗额度",
          "同一时刻只允许一个评测任务；已有任务在跑会返回 409",
          "结果会写入容器内 eval/results/，成为最新一条基线",
          "跑完不会自动刷新本页，需手动刷新查看最新基线",
        ].map((t) => el("li", { text: t })),
      ),
    );

    const cancelBtn = el(
      "button",
      { className: "btn small", type: "button", onClick: () => closeModal() },
      "取消",
    );
    const okBtn = el(
      "button",
      { className: "btn small primary", type: "button" },
      "确认重跑",
    );
    okBtn.addEventListener("click", () => {
      closeModal();
      startRun();
    });

    openModal({
      title: "确认重跑评测？",
      subtitle: "会真实消耗 LLM 额度，约 4~5 分钟",
      content,
      footer: [cancelBtn, okBtn],
    });
  }

  async function startRun() {
    if (polling) return;
    polling = true;
    runBtn.disabled = true;
    runBtn.textContent = "评测运行中…";
    runSlot.replaceChildren(progressBar({ status: "running", progress: 0, done: 0, total: 0, current: "排队中" }));
    try {
      const res = await api("/evals/run", { method: "POST", body: {} });
      if (res.run_id) {
        await poll(res.run_id);
      } else {
        polling = false;
        runBtn.disabled = false;
        runBtn.textContent = "重跑评测";
      }
    } catch (err) {
      polling = false;
      runBtn.disabled = false;
      runBtn.textContent = "重跑评测";
      runSlot.replaceChildren(
        el("div", { className: "state error", text: `启动失败：${err?.message || err}` }),
      );
    }
  }

  runBtn.addEventListener("click", confirmRun);

  view.append(
    el(
      "div",
      { className: "page-body", style: { display: "grid", gap: "16px" } },
      panel(
        "评测基线总览",
        { actions: el("span", { className: "muted small", text: "GET /api/v1/evals/overview" }) },
        kpis,
        el("div", { className: "muted small", text: overview.note || "" }),
      ),
      panel(
        "重跑评测",
        {
          actions: el(
            "div",
            { className: "chip-row" },
            runBtn,
            el("span", {
              className: "muted small",
              text: "POST /api/v1/evals/run · 约 4~5 分钟 · 会真实调用 LLM 消耗额度",
            }),
          ),
        },
        notice("点击后先弹确认框（会消耗 LLM 额度），确认后逐条跑这 18 条用例并判分，跑完自动落盘到 eval/results/。同一时刻只允许一个评测任务。"),
        runSlot,
      ),
      panel(
        "成功率趋势（基线 → 最新）",
        {
          actions: el("span", {
            className: "muted small",
            text: "只统计全集结果（>=15 条用例），单条 --id 不画点",
          }),
        },
        trendChart(points),
      ),
      panel(
        "最新一轮明细（18 条用例）",
        {
          actions: el("span", {
            className: "muted small",
            text: `GET /api/v1/evals/latest · ${latest.file || "-"}`,
          }),
        },
        notice(
          "判分口径：run_ok / plan_ok / tools_ok / no_warning / report_ok / not_idle 六项全过才算 pass；"
          + "known_fail 是已登记 expect_fail 的已知缺陷，不进回归信号。",
        ),
        failTable,
      ),
      casesPanel(cases),
    ),
  );
}
