/** Agent 分析页：提问 -> 计划 -> 工具调用 -> 流式结论。 */

import { api, sleep, streamRun } from "../api/client.js";
import { el, panel } from "../components/dom.js";
import { renderMarkdown } from "../components/markdown.js";
import { errorState, loadingState, notice } from "../components/state.js";

export const meta = {
  title: "Agent 分析",
  subtitle: "Planner 规划 → Skills 执行 → 确定性报告，全过程可回放",
};

const EXAMPLES = [
  "2026-11 总成本构成如何？哪些产品占比最高？",
  "按部门分账 2026-11 的成本，未分配成本有多少？",
  "2026-11 有哪些成本异常？给出降本建议。",
  "找出近 7 天疑似闲置的资源，并检索 FinOps 最佳实践。",
];

function clock() {
  return new Date().toLocaleTimeString("zh-CN", { hour12: false });
}

function addEvent(timeline, tag, text, isError = false) {
  timeline.append(
    el(
      "div",
      { className: "event" },
      el("span", { className: `event-tag${isError ? " error" : ""}`, text: tag }),
      el("span", { text }),
      el("span", { className: "event-time", text: clock() }),
    ),
  );
  timeline.scrollTop = timeline.scrollHeight;
}

function citationList(items) {
  const rows = (items || []).filter(Boolean);
  if (!rows.length) return null;
  return el(
    "div",
    { className: "panel", style: { padding: "12px 14px" } },
    el("div", { className: "kpi-label", text: `参考资料（${rows.length}）` }),
    el(
      "div",
      { className: "citations" },
      rows.map((item, index) =>
        el(
          "div",
          {},
          `[${index + 1}] ${item.title || item.source || item.chunk_id || "知识库片段"}`,
          item.source ? el("span", { className: "muted", text: ` · ${item.source}` }) : null,
          item.url
            ? el(
                "a",
                {
                  className: "link",
                  href: item.url,
                  target: "_blank",
                  rel: "noopener noreferrer",
                  title: item.url,
                  text: " 查看出处 ↗",
                },
              )
            : null,
        ),
      ),
    ),
  );
}

export async function render(view) {
  const controller = new AbortController();
  const state = { running: false, raw: "", finalSeen: false };

  const questionInput = el("textarea", {
    rows: 3,
    placeholder: "例如：2026-11 各部门成本分账，找出成本异常并给出降本建议",
    "aria-label": "分析问题",
  });
  questionInput.value = EXAMPLES[0];

  const runButton = el(
    "button",
    { className: "btn primary", type: "button", onClick: () => run(questionInput.value) },
    "运行分析",
  );
  const status = el("span", { className: "muted small" });
  const timeline = el("div", { className: "timeline" });
  const answerSlot = el(
    "div",
    { className: "answer" },
    el("p", { className: "muted", text: "提交问题后，这里展示 Agent 生成的结构化报告。" }),
  );
  const sideSlot = el("div", { style: { display: "grid", gap: "12px" } });
  const warnSlot = el("div", { style: { display: "grid", gap: "8px" } });

  const examples = el(
    "div",
    { className: "chip-row" },
    EXAMPLES.map((text) =>
      el(
        "button",
        {
          className: "chip",
          type: "button",
          onClick: () => {
            questionInput.value = text;
            questionInput.focus();
          },
        },
        text,
      ),
    ),
  );

  function reset() {
    state.raw = "";
    state.finalSeen = false;
    timeline.replaceChildren();
    sideSlot.replaceChildren();
    warnSlot.replaceChildren();
    answerSlot.replaceChildren(loadingState("Agent 正在规划与执行…"));
    status.textContent = "运行中…";
  }

  function renderAnswer() {
    answerSlot.replaceChildren(renderMarkdown(state.raw));
  }

  function showCitations(items) {
    const node = citationList(items);
    if (!node) return;
    sideSlot.replaceChildren(node);
  }

  function showWarnings(warnings) {
    warnSlot.replaceChildren();
    for (const text of warnings || []) warnSlot.append(notice(text));
  }

  function handleEvent({ event, data }) {
    switch (event) {
      case "plan": {
        const steps = data.steps || [];
        const skills = steps.map((step) => step.skill).join(" → ");
        addEvent(
          timeline,
          "规划",
          `${data.planner || "planner"} · 账期 ${data.period || "-"} · ${steps.length} 步：${skills || "无"}`,
        );
        for (const step of steps) {
          const input = JSON.stringify(step.input || {});
          addEvent(timeline, "步骤", `${step.skill} ${input}${step.reason ? ` · ${step.reason}` : ""}`);
        }
        break;
      }
      case "tool":
        if (data.status === "ok") {
          addEvent(timeline, data.skill, `完成 · ${data.elapsed_ms ?? 0} ms`);
        } else {
          addEvent(
            timeline,
            data.skill,
            `${data.error_code || "SKILL_ERROR"}：${data.error || "调用失败"}`,
            true,
          );
        }
        break;
      case "delta":
        state.raw += data.text || "";
        renderAnswer();
        break;
      case "citations":
        showCitations(data.items || []);
        break;
      case "final":
        state.finalSeen = true;
        state.raw = data.answer_markdown || state.raw;
        renderAnswer();
        showCitations(data.citations || []);
        showWarnings(data.warnings || []);
        status.textContent = `完成 · 工具调用 ${data.tool_calls ?? 0} 次`;
        break;
      case "done":
        if (!state.finalSeen) status.textContent = `结束 · ${data.status || "unknown"}`;
        break;
      case "error":
        addEvent(timeline, "error", data.message || "分析失败", true);
        status.textContent = "分析失败";
        break;
      default:
        break;
    }
  }

  async function replay(runId) {
    for (let attempt = 0; attempt < 150; attempt += 1) {
      const run = await api(`/analysis/runs/${runId}`);
      if (run.status !== "running") {
        for (const event of run.events || []) {
          handleEvent({ event: event.event, data: event.data || {} });
        }
        if (run.status === "failed") {
          status.textContent = "分析失败，请查看执行过程";
        }
        return;
      }
      await sleep(600);
    }
  }

  async function run(question) {
    const text = String(question || "").trim();
    if (text.length < 2) {
      status.textContent = "问题至少 2 个字符";
      return;
    }
    if (state.running) return;
    state.running = true;
    runButton.disabled = true;
    reset();

    let runId = "";
    try {
      const accepted = await api("/analysis/runs", { method: "POST", body: { question: text } });
      runId = accepted.run_id;
      status.textContent = `运行中 · run ${runId.slice(0, 8)}`;
      await streamRun(runId, { onEvent: handleEvent, signal: controller.signal });
      if (!state.finalSeen && !controller.signal.aborted) {
        await replay(runId);
      }
    } catch (error) {
      if (error?.name === "AbortError") return;
      addEvent(timeline, "error", `${error.code || "ERROR"}：${error.message}`, true);
      answerSlot.replaceChildren(errorState(error, () => run(text)));
      status.textContent = "执行异常";
    } finally {
      state.running = false;
      runButton.disabled = false;
    }
  }

  view.append(
    panel(
      "向 Agent 提问",
      { actions: el("span", { className: "muted small", text: "只读分析：不修改账单与资源" }) },
      examples,
      el(
        "div",
        { style: { marginTop: "12px", display: "grid", gap: "10px" } },
        questionInput,
        el(
          "div",
          { className: "toolbar" },
          runButton,
          status,
          el("span", {
            className: "muted small",
            text: "报告金额与明细均来自 Skills 工具返回；LLM 仅用于规划与叙述。",
          }),
        ),
      ),
    ),
    el(
      "div",
      { className: "grid two" },
      panel("执行过程", {}, timeline, warnSlot),
      panel("分析结论", {}, answerSlot, sideSlot),
    ),
  );

  return () => controller.abort();
}
