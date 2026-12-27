/** Agent 分析页：聊天气泡 + SSE 流式 + 可点引用角标 + 优化任务 / 预算告警 / 日成本异常运营面板。 */

import { api, sleep, streamRun } from "../api/client.js";
import {
  closeModal,
  createBudgetPanel,
  createDailyAnomalyPanel,
  createOptimizationPanel,
  openModal,
} from "../components/analysisOps.js";
import { el, panel } from "../components/dom.js";
import { renderMarkdown } from "../components/markdown.js";
import { errorState, loadingState, notice } from "../components/state.js";

export const meta = {
  title: "Agent 分析",
  subtitle:
    "Planner 钉死事实 → Skills 只读取数 → 确定性报告；下附优化任务、预算告警与日成本异常运营面板",
};

const EXAMPLES = [
  "2026-11 总成本构成如何？哪些产品占比最高？",
  "2026-11 有哪些成本异常？给出降本建议。",
  "2026-11 预算执行情况如何？哪些成本中心超支了？",
  "按部门分账 2026-11 的成本，未分配成本有多少？",
  "找出近 7 天疑似闲置的资源，并检索 FinOps 最佳实践。",
  "2026-12 按日成本有无单日异常？",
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

function trimInput(input) {
  try {
    const text = JSON.stringify(input || {});
    return text.length > 260 ? `${text.slice(0, 260)}…` : text;
  } catch {
    return "{}";
  }
}

export async function render(view) {
  const citationRegistry = new Map();
  let turnSeq = 0;
  let running = false;
  let activeController = null;

  const chatList = el("div", { className: "chat-list" });
  const timeline = el("div", { className: "timeline" });
  const warnSlot = el("div", { className: "stack-gap", style: { marginTop: "10px" } });
  const status = el("span", { className: "muted small" });

  chatList.append(
    el(
      "div",
      { className: "chat-row agent" },
      el(
        "div",
        { className: "bubble agent" },
        el("div", { className: "bubble-meta", text: "Agent" }),
        el(
          "div",
          { className: "bubble-body muted", text: "你好，我是 FinOps 分析助手。可以问我成本构成、分账、异常、预算、闲置资源或最佳实践；结论金额只来自只读 Skills 工具。" },
        ),
      ),
    ),
  );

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

  const examples = el(
    "div",
    { className: "chip-row", style: { marginBottom: "10px" } },
    EXAMPLES.map((text) =>
      el(
        "button",
        {
          className: "chip",
          type: "button",
          title: text,
          onClick: () => {
            questionInput.value = text;
            questionInput.focus();
          },
        },
        text,
      ),
    ),
  );

  function registerCitations(items) {
    for (const item of items || []) {
      if (!item) continue;
      for (const key of [item.doc_id, item.chunk_id]) {
        if (key) citationRegistry.set(String(key), item);
      }
    }
  }

  function citationBlock(turn) {
    const items = (turn.citations || []).filter(Boolean);
    if (!items.length) return null;
    return el(
      "div",
      { className: "citation-block" },
      el("div", {
        className: "muted small",
        text: `参考资料（${items.length}）· 点击引用角标查看原文`,
      }),
      items.map((item) => {
        const docId = item.doc_id || item.chunk_id || "";
        const title = item.title || item.source || docId || "知识库片段";
        const chip = docId
          ? el(
              "button",
              {
                className: "cite-chip",
                type: "button",
                dataset: { docId: String(docId) },
                title: "查看引用原文",
              },
              `[引用:${docId}]`,
            )
          : el("span", { className: "cite-chip", text: "[引用]" });
        return el(
          "div",
          { className: "citation-item" },
          chip,
          el("span", { text: title }),
          item.source ? el("span", { className: "muted small", text: `· ${item.source}` }) : null,
          item.url
            ? el("a", {
                className: "link small",
                href: item.url,
                target: "_blank",
                rel: "noopener noreferrer",
                title: item.url,
                text: "查看出处 ↗",
              })
            : null,
        );
      }),
    );
  }

  function refreshTurn(turn) {
    if (turn.answer.trim()) {
      turn.bodyNode.replaceChildren(renderMarkdown(turn.answer));
    }
    const foot = [];
    for (const text of turn.warnings || []) foot.push(notice(text));
    if (turn.errorMessage) {
      foot.push(el("div", { className: "notice error", text: turn.errorMessage }));
    }
    const cites = citationBlock(turn);
    if (cites) foot.push(cites);
    turn.footNode.replaceChildren(...foot);
    chatList.scrollTop = chatList.scrollHeight;
  }

  function createTurn(question) {
    const metaNode = el("div", { className: "bubble-meta", text: "Agent · 准备中…" });
    const bodyNode = el("div", { className: "bubble-body" }, loadingState("Agent 正在规划与执行…"));
    const footNode = el("div", { className: "bubble-foot" });
    const agentRow = el(
      "div",
      { className: "chat-row agent" },
      el("div", { className: "bubble agent" }, metaNode, bodyNode, footNode),
    );
    const userRow = el(
      "div",
      { className: "chat-row user" },
      el(
        "div",
        { className: "bubble user" },
        el("div", { className: "bubble-meta", text: "你" }),
        el("div", { className: "bubble-body", text: question }),
      ),
    );
    chatList.append(userRow, agentRow);
    chatList.scrollTop = chatList.scrollHeight;
    turnSeq += 1;
    return {
      id: `turn-${turnSeq}`,
      question,
      answer: "",
      citations: [],
      warnings: [],
      errorMessage: "",
      status: "running",
      finalSeen: false,
      metaNode,
      bodyNode,
      footNode,
    };
  }

  function showWarnings(warnings) {
    warnSlot.replaceChildren();
    for (const text of warnings || []) warnSlot.append(notice(text));
    if (!warnings || !warnings.length) {
      warnSlot.append(
        el("div", { className: "muted small", text: "本次分析无数据缺失或工具失败告警。" }),
      );
    }
  }

  function handleEvent(turn, { event, data }) {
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
          addEvent(
            timeline,
            "步骤",
            `${step.skill} ${trimInput(step.input)}${step.reason ? ` · ${step.reason}` : ""}`,
          );
        }
        turn.metaNode.textContent = `Agent · 已规划 ${steps.length} 步（${data.planner || "planner"}）`;
        break;
      }
      case "tool":
        if (data.status === "ok") {
          addEvent(timeline, data.skill, `完成 · ${data.elapsed_ms ?? 0} ms`);
          turn.metaNode.textContent = `Agent · 工具 ${data.skill} 完成`;
        } else {
          addEvent(
            timeline,
            data.skill,
            `${data.error_code || "SKILL_ERROR"}：${data.error || "调用失败"}`,
            true,
          );
          turn.metaNode.textContent = `Agent · 工具 ${data.skill} 调用失败`;
        }
        break;
      case "delta":
        turn.answer += data.text || "";
        refreshTurn(turn);
        break;
      case "citations":
        turn.citations = data.items || [];
        registerCitations(turn.citations);
        refreshTurn(turn);
        break;
      case "final":
        turn.finalSeen = true;
        turn.answer = data.answer_markdown || turn.answer;
        turn.citations = data.citations || turn.citations;
        turn.warnings = data.warnings || [];
        registerCitations(turn.citations);
        turn.status = data.status || "success";
        turn.metaNode.textContent = `Agent · 完成 · 工具调用 ${data.tool_calls ?? 0} 次`;
        if (!turn.answer.trim()) {
          turn.bodyNode.replaceChildren(
            el("div", {
              className: "muted small",
              text: "报告为空（可能无匹配数据或 Skill 调用失败），请查看「执行过程」与数据说明。",
            }),
          );
        }
        showWarnings(turn.warnings);
        refreshTurn(turn);
        break;
      case "done":
        if (!turn.finalSeen) {
          turn.metaNode.textContent = `Agent · 结束（${data.status || "unknown"}）`;
        }
        break;
      case "error":
        addEvent(timeline, "error", data.message || "分析失败", true);
        turn.status = "failed";
        turn.errorMessage = data.code ? `${data.code}：${data.message || "分析失败"}` : data.message || "分析失败";
        turn.metaNode.textContent = "Agent · 分析失败";
        refreshTurn(turn);
        break;
      default:
        break;
    }
  }

  async function replay(turn, runId) {
    for (let attempt = 0; attempt < 150; attempt += 1) {
      const run = await api(`/analysis/runs/${runId}`);
      if (run.status !== "running") {
        timeline.replaceChildren();
        turn.answer = "";
        turn.citations = [];
        turn.warnings = [];
        turn.errorMessage = "";
        for (const event of run.events || []) {
          handleEvent(turn, { event: event.event, data: event.data || {} });
        }
        if (!turn.finalSeen && run.result) {
          const result = run.result;
          handleEvent(turn, {
            event: "final",
            data: {
              answer_markdown: result.answer_markdown || "",
              evidence: result.evidence || [],
              citations: result.citations || [],
              tool_calls: result.tool_calls ?? 0,
              status: run.status,
              warnings: result.warnings || [],
            },
          });
        }
        if (run.status === "failed" && turn.status !== "failed") {
          turn.status = "failed";
          turn.metaNode.textContent = "Agent · 分析失败";
        }
        return;
      }
      await sleep(600);
    }
  }

  async function openCitation(docId) {
    const item = citationRegistry.get(String(docId)) || { doc_id: docId };
    const id = item.doc_id || item.chunk_id || docId;
    const title = item.title || item.source || id || "引用原文";
    let hit = null;
    let degraded = false;
    if (id) {
      try {
        const data = await api("/knowledge/search", {
          method: "POST",
          body: {
            query: title,
            top_k: 3,
            filters: { doc_id: String(id) },
          },
        });
        const hits = data.hits || [];
        hit = hits.find((entry) => String(entry.doc_id) === String(id)) || hits[0] || null;
        degraded = Boolean(data.degraded);
      } catch {
        hit = null;
      }
    }
    const metaGrid = el(
      "div",
      { className: "modal-meta" },
      [
        ["doc_id", id || "-"],
        ["chunk_id", hit?.chunk_id || item.chunk_id || "-"],
        ["source", hit?.source || item.source || "-"],
        ["title", hit?.doc_title || hit?.title || item.title || "-"],
      ].map(([key, value]) =>
        el(
          "div",
          { className: "modal-meta-item" },
          el("span", { className: "muted small", text: key }),
          el("span", { className: "small mono", text: String(value) }),
        ),
      ),
    );
    const body = el("div", { className: "stack-gap" });
    if (hit?.text) {
      if (degraded) {
        body.append(
          notice("知识库检索处于降级模式（Milvus 不可用或未配置 Embedding Key），以下为近似匹配内容。"),
        );
      }
      body.append(renderMarkdown(hit.text));
    } else {
      body.append(
        notice("Milvus 不可用或知识库不可达，仅展示引用元数据；可点击「去知识库查看」重试检索。"),
      );
    }
    const url = hit?.url || item.url || "";
    const footer = el(
      "div",
      { className: "chip-row" },
      url
        ? el(
            "a",
            { className: "link", href: url, target: "_blank", rel: "noopener noreferrer", title: url },
            "查看出处 ↗",
          )
        : null,
      el(
        "a",
        { className: "link", href: "#/knowledge", onClick: () => closeModal() },
        "去知识库查看 →",
      ),
    );
    openModal({
      title: hit?.doc_title || hit?.title || title,
      subtitle: [hit?.source || item.source, "知识库引用"].filter(Boolean).join(" · "),
      content: el("div", { className: "stack-gap" }, metaGrid, body),
      footer,
    });
  }

  chatList.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof Element)) return;
    const button = target.closest("button.cite-inline, button.cite-chip");
    if (!button) return;
    const docId = button.dataset?.docId;
    if (!docId) return;
    openCitation(docId);
  });

  async function run(question) {
    const text = String(question || "").trim();
    if (text.length < 2) {
      status.textContent = "问题至少 2 个字符";
      return;
    }
    if (running) return;
    running = true;
    runButton.disabled = true;
    status.textContent = "运行中…";
    timeline.replaceChildren();
    warnSlot.replaceChildren();

    const turn = createTurn(text);
    const controller = new AbortController();
    activeController = controller;
    let runId = "";
    try {
      const accepted = await api("/analysis/runs", {
        method: "POST",
        body: { question: text },
      });
      runId = accepted.run_id;
      status.textContent = `运行中 · run ${runId.slice(0, 8)}`;
      turn.metaNode.textContent = `Agent · 运行中（run ${runId.slice(0, 8)}）`;
      await streamRun(runId, {
        onEvent: (frame) => handleEvent(turn, frame),
        signal: controller.signal,
      });
      if (!turn.finalSeen && !controller.signal.aborted) {
        await replay(turn, runId);
      }
      if (turn.status === "running") {
        turn.status = turn.finalSeen ? "success" : "done";
      }
    } catch (error) {
      if (error?.name === "AbortError") return;
      addEvent(timeline, "error", `${error.code || "ERROR"}：${error.message}`, true);
      turn.status = "failed";
      turn.metaNode.textContent = "Agent · 执行异常";
      turn.bodyNode.replaceChildren(errorState(error, () => run(text)));
    } finally {
      running = false;
      runButton.disabled = false;
      if (activeController === controller) activeController = null;
      if (status.textContent.startsWith("运行中")) {
        status.textContent = turn.finalSeen ? `完成 · run ${runId.slice(0, 8)}` : "已结束";
      }
    }
  }

  const chatPanel = panel(
    "向 Agent 提问",
    {
      actions: el("span", {
        className: "muted small",
        text: "只读分析：不修改账单与资源 · 结果可回放 · 引用角标可点",
      }),
    },
    examples,
    chatList,
    el(
      "div",
      { className: "chat-composer" },
      questionInput,
      el(
        "div",
        { className: "toolbar", style: { marginTop: "8px" } },
        runButton,
        status,
        el("span", {
          className: "muted small",
          text: "报告金额与明细均来自 Skills 工具返回；LLM 仅用于规划与叙述，缺数写入 warnings 与报告「数据说明」。",
        }),
      ),
    ),
  );

  const timelinePanel = panel(
    "执行过程",
    {
      actions: el("span", {
        className: "muted small",
        text: "Planner 钉死账期/窗口/标签键/异常阈值 → Skills 只读取数",
      }),
    },
    timeline,
    warnSlot,
  );

  const optimizationPanel = createOptimizationPanel();
  const budgetPanel = createBudgetPanel();
  const anomalyPanel = createDailyAnomalyPanel();

  view.append(
    el("div", { className: "grid two" }, chatPanel, timelinePanel),
    optimizationPanel.node,
    budgetPanel.node,
    anomalyPanel.node,
  );

  return () => {
    closeModal();
    if (activeController) activeController.abort();
  };
}
