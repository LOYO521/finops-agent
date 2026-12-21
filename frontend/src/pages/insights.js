/** 技术透视页：Agent 阶段链路、技术栈真实使用、RAG 召回重排/生成实验台、Skills 触发与运行剖析。 */

import {
  fetchInsightRuns,
  fetchInsightsOverview,
  previewPlan,
  traceRag,
} from "../api/client.js";
import { el, panel } from "../components/dom.js";
import { renderMarkdown } from "../components/markdown.js";
import { emptyState, errorState, loadingState, notice } from "../components/state.js";
import { dataTable } from "../components/table.js";

export const meta = {
  title: "技术透视",
  subtitle: "Agent 编排 / LLM / RAG 召回重排与检索生成 / Skills 触发 / OpenAPI 真实链路",
};

const RAG_PRESETS = ["闲置 ECS 如何治理？", "如何设计标签分账体系？", "预算与成本异常"];
const PLAN_PRESETS = [
  "2026-11 哪些部门成本超支，有优化建议吗？",
  "帮我看看上个月总成本构成",
  "查一下 2026-11 的账单明细",
  "2026-11 有没有闲置 ECS 资源？",
  "最近哪类成本异常波动？",
];

const STAGE_FLAGS = [
  ["llm_used", "LLM"],
  ["rag_used", "RAG 召回"],
  ["rerank_used", "重排"],
  ["skills_used", "Skills"],
];

function tag(text, cls = "") {
  return el("span", { className: `tag ${cls}`.trim(), text: String(text ?? "") });
}

function tagRow(items, cls = "") {
  return el(
    "div",
    { className: "tag-row" },
    (items || []).map((item) => tag(item, cls)),
  );
}

function skillTags(names, cls = "") {
  if (!names || !names.length) return el("span", { className: "muted small", text: "-" });
  return el(
    "div",
    { className: "tag-row cell-tags" },
    names.map((name) => el("span", { className: `tag mono ${cls}`.trim(), text: name })),
  );
}

function rawTable(headers, rows, className = "") {
  return el(
    "div",
    { className: `table-wrap ${className}`.trim() },
    el(
      "table",
      {},
      el("thead", {}, el("tr", {}, headers.map((header) => el("th", { text: header })))),
      el(
        "tbody",
        {},
        rows.length
          ? rows.map((cells) => el("tr", {}, cells.map((cell) => el("td", {}, cell))))
          : el(
              "tr",
              { className: "empty-row" },
              el("td", { colspan: String(headers.length), text: "暂无数据" }),
            ),
      ),
    ),
  );
}

function fmtTime(iso) {
  if (!iso) return "-";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  return date.toLocaleString("zh-CN", { hour12: false });
}

function sourceLink(url) {
  if (!url) return null;
  return el("a", {
    className: "link",
    href: url,
    target: "_blank",
    rel: "noopener noreferrer",
    title: url,
    text: "查看原文 ↗",
  });
}

function citationsView(items) {
  const rows = (items || []).filter(Boolean);
  if (!rows.length) return null;
  return el(
    "div",
    { className: "citations" },
    el("div", { className: "kpi-label", text: `引用来源（${rows.length}）` }),
    rows.map((item, index) =>
      el(
        "div",
        { className: "small" },
        `[${index + 1}] ${item.title || "-"}${item.source ? ` · ${item.source}` : ""}`,
        item.url ? el("span", {}, " ", sourceLink(item.url)) : null,
      ),
    ),
  );
}

function statusClass(status) {
  if (status === "used") return "ok";
  if (status === "conditional") return "warn";
  return "bad";
}

function miniCard(label, value, noteText, statusLabel, cls) {
  return el(
    "div",
    { className: "mini-card" },
    el("div", { className: "kpi-label", text: label }),
    el("div", { className: "mini-value", text: value }),
    el("div", { style: { margin: "4px 0 6px" } }, tag(statusLabel, cls)),
    el("div", { className: "muted small", text: noteText }),
  );
}

function techCard(item) {
  return el(
    "div",
    { className: "tech-card" },
    el(
      "div",
      { className: "tech-card-head" },
      el("strong", { text: item.name }),
      tag(item.status_label, statusClass(item.status)),
    ),
    el("div", { className: "mono muted small", text: item.module }),
    el("div", { className: "stage-detail", text: item.summary }),
    el(
      "ul",
      { className: "tech-points" },
      (item.points || []).map((point) => el("li", { text: point })),
    ),
  );
}

function stageCard(stage) {
  return el(
    "div",
    { className: "stage-card" },
    el("div", { className: "stage-no", text: String(stage.order) }),
    el(
      "div",
      { className: "stage-body" },
      el(
        "div",
        { className: "tech-card-head" },
        el("span", { className: "stage-title", text: stage.title }),
        tagRow(stage.tech, "tech"),
      ),
      el("div", { className: "mono muted small", text: stage.module }),
      el("div", { className: "small", text: `触发：${stage.trigger}` }),
      el("div", { className: "stage-detail", text: stage.detail }),
      el(
        "div",
        { className: "tag-row" },
        STAGE_FLAGS.map(([key, label]) =>
          tag(stage[key] ? `${label} ✓` : `${label} —`, stage[key] ? "tech" : "muted-tag"),
        ),
      ),
    ),
  );
}

function hitSource(hit) {
  return `${hit.source || "-"}${hit.title ? ` · ${hit.title}` : ""}`;
}

function generationBody(generation) {
  if (generation.mode === "not_requested") {
    return notice(
      "未请求生成（generate=false）：当前只执行召回与重排。勾选「同时生成回答（调用 LLM）」后再次运行，可观察检索增强生成与 citations。",
    );
  }
  if (generation.mode === "grounded") {
    return el(
      "div",
      { className: "answer markdown" },
      renderMarkdown(generation.answer || ""),
    );
  }
  if (generation.mode === "no_hits") {
    return emptyState(generation.answer || "知识库中未找到相关内容。");
  }
  return notice(generation.answer || "生成未成功，请直接查看检索结果。");
}

function traceView(data, ragMeta) {
  const emb = data.embedding;
  const recall = data.recall;
  const rerank = data.rerank;

  const head = el(
    "div",
    { className: "tag-row" },
    tag(`Embedding ${emb.provider} / ${emb.model}`, emb.degraded ? "warn" : "ok"),
    tag(`${emb.dim} 维`),
    tag(`集合 ${ragMeta.collection}`, "tech"),
    tag(`召回上限 top_k×${ragMeta.recall_multiplier} = ${recall.limit} 条`, "tech"),
    tag(
      `返回 ${recall.total} 条 → 保留 ${rerank.selected.length} 条 → 丢弃 ${rerank.dropped.length} 条`,
      "ok",
    ),
    data.graph && data.graph.enabled
      ? tag(
          `图谱路 ${data.graph.degraded ? "降级" : "正常"} · 命中 ${(data.graph.hits || []).length} 条`,
          data.graph.degraded ? "warn" : "ok",
        )
      : tag("图谱路 未启用", "muted-tag"),
  );

  const embeddingNotice = emb.degraded
    ? notice(
        "Embedding 当前降级为 HashEmbedder（未配置 DASHSCOPE_API_KEY）：向量无真实语义，仅用于验证链路。",
      )
    : null;

  const graphView = data.graph && (data.graph.hits || []).length
    ? el(
        "div",
        {},
        el("div", { className: "subsection-title", text: "①-A 图谱路：实体识别 → Neo4j 白名单模板" }),
        el("p", {
          className: "muted small",
          text: "与向量路并行召回，用 RRF（k=60，按名次融合）与向量结果合并；图谱不可用时静默降级。",
        }),
        rawTable(
          ["名次", "来源", "事实", "chunk"],
          data.graph.hits.map((hit, i) => [
            el("span", { className: "rank-badge", text: `#${i + 1}` }),
            tag(hit.source || "graph", "tech"),
            el("div", { className: "excerpt", text: hit.excerpt || "" }),
            el("span", { className: "mono muted small", text: hit.chunk_id || "-" }),
          ]),
        ),
      )
    : null;

  const recallView = el(
    "div",
    {},
    el("div", { className: "subsection-title", text: "① 召回：Query Embedding → Milvus 向量检索" }),
    el("p", {
      className: "muted small",
      text: `method=${recall.method} · index=${recall.index} · metric=${recall.metric} · nprobe=${recall.nprobe} · 请求 ${recall.limit} 条，Milvus 返回 ${recall.total} 条候选`,
    }),
    recall.hits.length
      ? rawTable(
          ["召回名次", "分数", "召回路", "来源 / 标题", "摘录", "切片"],
          recall.hits.map((hit) => [
            el("span", { className: "rank-badge", text: `#${hit.recall_rank}` }),
            el("span", { className: "mono", text: Number(hit.score || 0).toFixed(4) }),
            hit.graph ? tag("图谱", "tech") : tag("向量", ""),
            el("div", { className: "excerpt", text: hitSource(hit) }),
            el("div", { className: "excerpt", text: hit.excerpt || "" }),
            el("span", {
              className: "mono muted small",
              text: `${hit.chunk_index ?? "-"} · ${hit.text_length} 字`,
            }),
          ]),
        )
      : emptyState("未召回到任何片段：请先执行 make index 构建知识库"),
  );

  const selectedView = rerank.selected.length
    ? rawTable(
        ["保留名次", "召回名次", "分数", "来源 / 标题", "摘录"],
        rerank.selected.map((hit) => [
          el("span", { className: "rank-badge", text: `#${hit.rerank_rank}` }),
          el("span", { className: "mono muted", text: `#${hit.recall_rank}` }),
          el("span", { className: "mono", text: Number(hit.score || 0).toFixed(4) }),
          el("div", { className: "excerpt", text: hitSource(hit) }),
          el("div", { className: "excerpt", text: hit.excerpt || "" }),
        ]),
      )
    : emptyState("没有候选通过重排");

  const droppedView = rerank.dropped.length
    ? rawTable(
        ["召回名次", "分数", "来源 / 标题", "丢弃原因", "摘录"],
        rerank.dropped.map((hit) => [
          el("span", { className: "rank-badge drop", text: `#${hit.recall_rank}` }),
          el("span", { className: "mono", text: Number(hit.score || 0).toFixed(4) }),
          el("div", { className: "excerpt", text: hitSource(hit) }),
          tag(hit.drop_reason || "已丢弃", "bad"),
          el("div", { className: "excerpt", text: hit.excerpt || "" }),
        ]),
      )
    : el("p", {
        className: "muted small",
        text: "没有候选被丢弃（候选数未超过 top_k 且各来源均未超过上限）。",
      });

  const rerankView = el(
    "div",
    { className: "stack-gap" },
    el("div", { className: "subsection-title", text: "② 重排：规则多样性过滤（非交叉编码器）" }),
    el("p", {
      className: "muted small",
      text: `规则：${rerank.rule}（method=${rerank.method}，max_per_source=${rerank.max_per_source}）`,
    }),
    el("div", { className: "kpi-label", text: `保留 Top-${rerank.top_k}（${rerank.selected.length} 条）` }),
    selectedView,
    el("div", { className: "kpi-label", text: `被丢弃候选（${rerank.dropped.length} 条）` }),
    droppedView,
  );

  const promptView = data.prompt
    ? el(
        "details",
        { className: "details-box" },
        el("summary", { text: `③ 渲染后的检索增强提示词（${data.prompt.name}）` }),
        el(
          "div",
          { className: "stack-gap" },
          el(
            "div",
            {},
            el("div", { className: "kpi-label", text: "System" }),
            el("pre", { className: "code-block", text: data.prompt.system }),
          ),
          el(
            "div",
            {},
            el("div", { className: "kpi-label", text: "User（编号上下文 [n] + 来源 + 问题）" }),
            el("pre", { className: "code-block", text: data.prompt.user }),
          ),
        ),
      )
    : emptyState("没有选中切片，因此不会渲染提示词");

  const generation = data.generation;
  const generationView = el(
    "div",
    { className: "stack-gap" },
    el("div", { className: "subsection-title", text: "④ 检索增强生成（仅 /knowledge/ask 链路）" }),
    el(
      "div",
      { className: "tag-row" },
      tag(
        `mode: ${generation.mode}`,
        generation.mode === "grounded"
          ? "ok"
          : generation.mode === "not_requested"
            ? ""
            : "warn",
      ),
      tag(generation.llm_configured ? "LLM 已配置" : "LLM 未配置", generation.llm_configured ? "ok" : "warn"),
      generation.provider
        ? tag(`${generation.provider} / ${generation.model}`, "tech")
        : null,
    ),
    generationBody(generation),
    citationsView(generation.citations),
  );

  return el(
    "div",
    { className: "stack-gap" },
    head,
    embeddingNotice,
    graphView,
    recallView,
    rerankView,
    promptView,
    generationView,
  );
}

function planPreviewView(data) {
  const extracted = data.extracted;
  const llm = data.llm;
  return el(
    "div",
    { className: "stack-gap" },
    el(
      "div",
      { className: "tag-row" },
      tag(`账期 period: ${extracted.period}`, "tech"),
      tag(`标签键 tag_key: ${extracted.tag_key}`, "tech"),
      tag(`时间窗口 window: ${extracted.window}`, "tech"),
      tag(
        llm.configured
          ? `LLM ${llm.provider}/${llm.model}：真实分析会先尝试 LLM 规划`
          : "LLM 未配置：真实分析直接使用启发式计划",
        llm.configured ? "ok" : "warn",
      ),
    ),
    notice(llm.note),
    el(
      "div",
      {},
      el("div", { className: "subsection-title", text: "启发式计划（heuristic_plan → pin_steps）" }),
      data.heuristic_steps.length
        ? rawTable(
            ["序号", "Skill", "入参（钉死后）", "原因"],
            data.heuristic_steps.map((step, index) => [
              String(index + 1),
              el("span", { className: "mono", text: step.skill }),
              el("div", { className: "excerpt mono", text: JSON.stringify(step.input) }),
              el("div", { className: "excerpt", text: step.reason || "-" }),
            ]),
          )
        : emptyState("未生成任何步骤"),
    ),
    el(
      "div",
      {},
      el("div", {
        className: "subsection-title",
        text: "Reflect 候选（工具执行后按条件检查，命中仅表示问题词命中）",
      }),
      el(
        "div",
        { className: "stack-gap" },
        data.reflect_candidates.map((item) =>
          el(
            "div",
            { className: "tech-card" },
            el(
              "div",
              { className: "tech-card-head" },
              el("strong", { className: "mono", text: item.skill }),
              tag(item.matched ? "问题命中触发词" : "未命中触发词", item.matched ? "ok" : "muted-tag"),
            ),
            el("div", { className: "small", text: `触发条件：${item.condition}` }),
            item.keywords.length
              ? el(
                  "div",
                  { className: "tag-row" },
                  item.keywords.map((word) => tag(word, item.matched ? "tech" : "")),
                )
              : null,
            item.requires.length
              ? el("div", {
                  className: "muted small",
                  text: `还须已执行成功：${item.requires.join(" / ")}`,
                })
              : null,
          ),
        ),
      ),
    ),
    el(
      "div",
      { className: "stack-gap" },
      (data.notes || []).map((noteText) => el("div", { className: "muted small", text: `· ${noteText}` })),
    ),
  );
}

function triggersTable(triggers) {
  return rawTable(
    ["Skill", "触发方式", "关键词 / 命中词", "触发条件", "默认入参 / 约束", "说明"],
    triggers.map((item) => [
      el(
        "div",
        {},
        el("div", { className: "mono", text: item.name }),
        el("div", { className: "excerpt muted", text: item.description || "" }),
      ),
      tag(
        item.kind_label || item.kind || "-",
        item.kind === "reflect" ? "warn" : item.kind === "llm_only" ? "tech" : "",
      ),
      item.keywords && item.keywords.length
        ? el(
            "div",
            { className: "tag-row cell-tags" },
            item.keywords.map((word) => tag(word)),
          )
        : el("span", { className: "muted small", text: "—" }),
      el("div", { className: "excerpt", text: item.when || "" }),
      el("div", { className: "excerpt mono", text: JSON.stringify(item.input_defaults || {}) }),
      el("div", { className: "excerpt", text: item.notes || "" }),
    ]),
    "trigger-table",
  );
}

function runStatusTag(status) {
  const cls = status === "done" ? "ok" : status === "running" ? "warn" : "bad";
  return tag(status || "-", cls);
}

function plannerTag(plannerName) {
  if (!plannerName) return el("span", { className: "muted small", text: "-" });
  return tag(
    plannerName === "llm" ? "LLM 规划" : "规则规划",
    plannerName === "llm" ? "tech" : "",
  );
}

function executedTags(executed, reflectAdded = []) {
  if (!executed || !executed.length) return el("span", { className: "muted small", text: "-" });
  const reflectSet = new Set(reflectAdded || []);
  return el(
    "div",
    { className: "tag-row cell-tags" },
    executed.map((item) => {
      const ok = item.status === "ok";
      const isReflect = reflectSet.has(item.skill);
      const title = [
        isReflect ? "Reflect 补充" : "",
        item.status,
        item.elapsed_ms !== null && item.elapsed_ms !== undefined ? `${item.elapsed_ms}ms` : "",
        item.error_code || "",
      ]
        .filter(Boolean)
        .join(" · ");
      return el("span", {
        className: `tag mono ${isReflect ? "warn" : ok ? "ok" : "bad"}`,
        title,
        text: `${isReflect ? "↻ " : ""}${item.skill}${ok ? " ✓" : " ✗"}`,
      });
    }),
  );
}

function runsTable(items) {
  if (!items.length) {
    return emptyState(
      "暂无分析运行记录：请先到「Agent 分析」页发起一次分析（例如：2026-11 哪些部门成本超支，有优化建议吗？），再回来查看真实事件剖析。",
    );
  }
  const legend = el("p", {
    className: "muted small",
    style: { margin: "0 0 8px" },
    text: "执行技能列：✓ 成功 / ✗ 失败；橙色 ↻ 标记为 Reflect 阶段动态补充的技能；点击回答摘录可查看完整文本提示。",
  });
  const table = dataTable({
    className: "runs-table",
    columns: [
      {
        label: "时间",
        render: (row) => el("span", { className: "small", text: fmtTime(row.created_at) }),
      },
      {
        label: "问题",
        render: (row) =>
          el("span", { className: "cell-wrap-full", title: row.question, text: row.question }),
      },
      { label: "状态", render: (row) => runStatusTag(row.status) },
      { label: "规划器", render: (row) => plannerTag(row.planner) },
      { label: "计划技能", render: (row) => skillTags(row.planned_skills) },
      {
        label: "执行技能",
        render: (row) => executedTags(row.executed, row.reflect_added),
      },
      { label: "技术标签", render: (row) => tagRow(row.tech_tags, "tech") },
      {
        label: "引用/工具",
        align: "num",
        render: (row) =>
          el(
            "div",
            { className: "mono small" },
            el("div", { text: `引用 ${row.citations_count ?? 0}` }),
            el("div", { text: `工具 ${row.tool_calls ?? 0}` }),
          ),
      },
      {
        label: "回答摘录",
        render: (row) =>
          el("div", {
            className: "cell-clamp",
            title: row.answer_excerpt || "",
            text: row.answer_excerpt || "-",
          }),
      },
    ],
    rows: items,
  });
  return el("div", {}, legend, table);
}

export async function render(view) {
  const overviewSlot = el("div", {}, loadingState("加载技术透视元数据…"));
  const stagesSlot = el("div", {}, loadingState());
  const triggersSlot = el("div", {}, loadingState());
  const ragMetaSlot = el("div", {}, loadingState());
  const runsSlot = el("div", {}, loadingState("加载最近运行…"));
  let overview = null;

  /* ---------- 技术栈与概念对照 ---------- */
  const renderOverview = () => {
    const { project, llm, tech_stack, agentscope_mapping, openapi, prompts, planner, runtime } =
      overview;
    const usedPrompts = prompts.filter((item) => item.used).length;
    const mini = el(
      "div",
      { className: "mini-grid" },
      miniCard(
        "对话 LLM",
        `${llm.provider} / ${llm.model}`,
        llm.configured
          ? `已配置 ${llm.key_name}：AgentScope 对话模型 + LLM 规划生效，失败回退规则`
          : `未配置 ${llm.key_name}：确定性策略模型驱动 AgentScope，规划走启发式规则`,
        llm.configured ? "已配置" : "未配置",
        llm.configured ? "ok" : "warn",
      ),
      miniCard(
        "Embedding",
        `${llm.embedding_provider} / ${llm.embedding_model}`,
        llm.embedding_degraded
          ? "缺 DASHSCOPE_API_KEY，降级 HashEmbedder（仅验证链路）"
          : `${llm.embedding_dim} 维百炼真实向量`,
        llm.embedding_degraded ? "降级" : "正常",
        llm.embedding_degraded ? "warn" : "ok",
      ),
      miniCard("Agent 运行时", "AgentScope 2.x", project.agent_runtime, "已使用", "ok"),
      miniCard(
        "AgentScope",
        project.agentscope_used ? "已引入依赖" : "未引入依赖",
        project.agentscope_used
          ? "Agent / Toolkit / ChatModelBase / Middleware / AgentState"
          : "以 Concept Mapping 做概念对照",
        project.agentscope_used ? "已使用" : "未引入",
        project.agentscope_used ? "ok" : "bad",
      ),
    );

    const content = el(
      "div",
      { className: "stack-gap" },
      mini,
      notice(project.agentscope_note),
      el("div", { className: "subsection-title", text: "技术栈真实使用情况" }),
      el("div", { className: "tech-grid" }, tech_stack.map(techCard)),
      el(
        "details",
        { className: "details-box" },
        el("summary", { text: "AgentScope 组件落点（组件概念 → 本项目实现 → 代码位置）" }),
        rawTable(
          ["AgentScope 概念 / 组件", "在 AgentScope 中的角色", "本项目落地实现", "代码位置"],
          agentscope_mapping.map((row) => [
            el("strong", { text: row.concept }),
            el("div", { className: "excerpt", text: row.agent_scope_role }),
            el("div", { className: "excerpt", text: row.project_impl }),
            el("span", { className: "mono", text: row.module }),
          ]),
          "mapping-table",
        ),
      ),
      el(
        "details",
        { className: "details-box" },
        el("summary", {
          text: `提示词接入情况：${usedPrompts} 个已接入 / ${prompts.length - usedPrompts} 个预留`,
        }),
        rawTable(
          ["提示词", "用途", "状态", "接入位置"],
          prompts.map((item) => [
            el("span", { className: "mono", text: item.name }),
            el("div", { className: "excerpt", text: item.purpose }),
            tag(item.used ? "已接入" : "预留未接入", item.used ? "ok" : "muted-tag"),
            el("div", { className: "excerpt", text: item.module }),
          ]),
          "prompts-table",
        ),
      ),
      el(
        "details",
        { className: "details-box" },
        el("summary", { text: "阿里云 OpenAPI 集成点（同步 / 标签修复阶段）" }),
        el("p", { className: "muted small", text: openapi.note }),
        rawTable(
          ["服务", "SDK", "Action", "代码位置", "使用阶段"],
          openapi.items.map((item) => [
            el("span", { text: item.service }),
            el("span", { className: "mono", text: item.sdk }),
            el("div", { className: "tag-row" }, (item.actions || []).map((action) => tag(action, "tech"))),
            el("div", { className: "excerpt mono", text: item.module }),
            el("div", { className: "excerpt", text: item.usage }),
          ]),
          "openapi-table",
        ),
      ),
      el(
        "details",
        { className: "details-box" },
        el("summary", { text: "运行时约束与标签维度映射（planner / executor / memory 常量）" }),
        el(
          "div",
          { className: "tag-row" },
          tag(`MAX_PLAN_STEPS = ${planner.max_plan_steps}`, "tech"),
          tag(`MAX_REFLECT_ROUNDS = ${planner.max_reflect_rounds}`, "tech"),
          tag(`MAX_REFLECT_STEPS = ${planner.max_reflect_steps}`, "tech"),
          tag(`DEFAULT_BUDGET = ${planner.default_budget}`, "tech"),
          tag(`MAX_CITATIONS = ${planner.max_citations}`, "tech"),
          tag(`TIMEOUT_SECONDS = ${runtime.timeout_seconds}`, "tech"),
          tag(`MAX_RETRIES = ${runtime.max_retries}`, "tech"),
          tag(`DELTA_CHUNK_CHARS = ${runtime.delta_chunk_chars}`, "tech"),
        ),
        el("div", {
          className: "muted small",
          style: { marginTop: "8px" },
          text: `标签维度关键词映射：${Object.entries(planner.tag_hints || {})
            .map(([hint, key]) => `${hint}→${key}`)
            .join("、")}`,
        }),
        el("div", {
          className: "muted small",
          style: { marginTop: "4px" },
          text: `执行依赖型 Skill（初始计划剔除，仅 reflect 可追加）：${
            (planner.execution_dependent_skills || []).join("、") || "无"
          }`,
        }),
        el("div", {
          className: "muted small",
          style: { marginTop: "4px" },
          text: `pin_steps 钉死字段：${(planner.llm_plan?.pinned_fields || []).join("、")}`,
        }),
        el("div", {
          className: "muted small",
          style: { marginTop: "4px" },
          text: `LLM 规划提示词：${planner.llm_plan?.system_prompt} + ${planner.llm_plan?.task_prompt}；回退策略：${planner.llm_plan?.fallback}`,
        }),
      ),
    );
    overviewSlot.replaceChildren(content);
    stagesSlot.replaceChildren(
      el("div", { className: "stage-list" }, (overview.stages || []).map(stageCard)),
    );
    triggersSlot.replaceChildren(
      el(
        "div",
        { className: "stack-gap" },
        el("div", {
          className: "subsection-title",
          text: "Skills 触发规则速查（9 个 Skill，与 planner 源码共用常量）",
        }),
        triggersTable(overview.triggers || []),
      ),
    );
    const rag = overview.rag;
    ragMetaSlot.replaceChildren(
      el(
        "details",
        { className: "details-box" },
        el("summary", { text: "RAG 参数与调用方（代码常量实时读取）" }),
        el(
          "div",
          { className: "tag-row" },
          tag(`collection = ${rag.collection}`, "tech"),
          tag(`index = ${rag.index} · ${rag.metric} · nprobe=${rag.nprobe}`, "tech"),
          tag(`召回上限 = top_k×${rag.recall_multiplier}`, "tech"),
          tag(`max_per_source = ${rag.max_per_source}`, "tech"),
          tag(`chunk = ${rag.chunk_max_chars} 字 / 重叠 ${rag.chunk_overlap}`, "tech"),
          tag(`embed_batch_size = ${rag.embed_batch_size}`, "tech"),
          tag(`prompt = ${rag.prompt_name}`, "tech"),
        ),
        el("p", {
          className: "muted small",
          text: `问答 system 提示：${rag.qa_system_prompt}；无命中文案：${rag.no_answer}`,
        }),
        rawTable(
          ["调用方", "是否生成回答"],
          (rag.used_by || []).map((item) => [
            el("span", { className: "mono", text: item.route }),
            el("div", { className: "excerpt", text: item.description }),
          ]),
          "usedby-table",
        ),
      ),
    );
  };

  /* ---------- RAG 实验台 ---------- */
  const ragQueryInput = el("input", {
    type: "search",
    placeholder: "例如：闲置 ECS 如何治理？",
    "aria-label": "RAG 检索问题",
  });
  ragQueryInput.value = RAG_PRESETS[0];
  const ragTopK = el(
    "select",
    { "aria-label": "Top K" },
    [3, 5, 10].map((value) =>
      el("option", { value: String(value), selected: value === 5 }, `Top ${value}`),
    ),
  );
  const ragGenerate = el("input", { type: "checkbox", "aria-label": "同时生成回答" });
  const ragSlot = el(
    "div",
    { style: { display: "grid", gap: "10px" } },
    el("p", {
      className: "muted small",
      text: "点击运行后直接调用后端真实检索链路（Embedding → Milvus 召回 → 规则多样性重排）；仅勾选生成时才额外调用 LLM。",
    }),
  );

  const doTrace = async () => {
    const query = ragQueryInput.value.trim();
    if (!query) return;
    ragSlot.replaceChildren(loadingState("执行 Embedding → 召回 → 重排…"));
    try {
      const data = await traceRag({
        query,
        top_k: Number(ragTopK.value),
        generate: ragGenerate.checked,
      });
      ragSlot.replaceChildren(traceView(data, overview ? overview.rag : {
        collection: "-",
        recall_multiplier: 2,
      }));
    } catch (error) {
      ragSlot.replaceChildren(errorState(error, doTrace));
    }
  };

  const ragToolbar = el(
    "div",
    { className: "toolbar", style: { marginBottom: "12px" } },
    el("label", { style: { flex: "1 1 320px" } }, "检索问题", ragQueryInput),
    el("label", {}, "返回条数", ragTopK),
    el("label", { className: "check-line" }, ragGenerate, "同时生成回答（调用 LLM）"),
    el("button", { className: "btn primary", type: "button", onClick: doTrace }, "运行链路追踪"),
    el(
      "div",
      { className: "chip-row" },
      RAG_PRESETS.map((preset) =>
        el(
          "button",
          {
            className: "chip",
            type: "button",
            onClick: () => {
              ragQueryInput.value = preset;
              doTrace();
            },
          },
          preset,
        ),
      ),
    ),
  );

  /* ---------- Skills 触发与规划预览 ---------- */
  const planInput = el("input", {
    type: "search",
    placeholder: "例如：2026-11 哪些部门成本超支，有优化建议吗？",
    "aria-label": "规划预览问题",
  });
  planInput.value = PLAN_PRESETS[0];
  const planSlot = el(
    "div",
    { style: { display: "grid", gap: "10px" } },
    el("p", {
      className: "muted small",
      text: "点击模拟后展示：问题事实解析 → 启发式计划（pin_steps 钉死后）→ Reflect 候选命中情况（不执行工具、不调用 LLM）。",
    }),
  );

  const doPreview = async () => {
    const question = planInput.value.trim();
    if (question.length < 2) return;
    planSlot.replaceChildren(loadingState("计算启发式规划与反思候选…"));
    try {
      const data = await previewPlan({ question });
      planSlot.replaceChildren(planPreviewView(data));
    } catch (error) {
      planSlot.replaceChildren(errorState(error, doPreview));
    }
  };

  const planToolbar = el(
    "div",
    { className: "toolbar", style: { marginBottom: "12px" } },
    el("label", { style: { flex: "1 1 320px" } }, "问题", planInput),
    el("button", { className: "btn primary", type: "button", onClick: doPreview }, "模拟规划"),
    el(
      "div",
      { className: "chip-row" },
      PLAN_PRESETS.map((preset) =>
        el(
          "button",
          {
            className: "chip",
            type: "button",
            onClick: () => {
              planInput.value = preset;
              doPreview();
            },
          },
          preset,
        ),
      ),
    ),
  );

  /* ---------- 最近运行 ---------- */
  const loadRuns = async () => {
    runsSlot.replaceChildren(loadingState("加载最近运行…"));
    try {
      const data = await fetchInsightRuns(10);
      runsSlot.replaceChildren(runsTable(data.items || []));
    } catch (error) {
      runsSlot.replaceChildren(errorState(error, loadRuns));
    }
  };
  const refreshRuns = el(
    "button",
    { className: "btn small", type: "button", onClick: loadRuns },
    "刷新",
  );

  /* ---------- 总加载 ---------- */
  const loadOverview = async () => {
    overviewSlot.replaceChildren(loadingState("加载技术透视元数据…"));
    try {
      overview = await fetchInsightsOverview();
      renderOverview();
    } catch (error) {
      overviewSlot.replaceChildren(errorState(error, loadOverview));
      stagesSlot.replaceChildren();
      triggersSlot.replaceChildren();
      ragMetaSlot.replaceChildren();
    }
  };

  view.append(
    panel(
      "技术栈真实使用情况与 AgentScope 组件落点",
      {
        actions: el("span", {
          className: "muted small",
          text: "元数据来自源码常量与当前配置 · GET /api/v1/insights/overview",
        }),
      },
      overviewSlot,
    ),
    panel(
      "Agent 执行链路：9 个阶段分别在用什么",
      {
        actions: el("span", {
          className: "muted small",
          text: "LLM 规划 / RAG 召回 / 重排 / Skills 的精确位置",
        }),
      },
      stagesSlot,
    ),
    panel(
      "RAG 实验台：召回 → 重排 → 检索增强生成",
      {
        actions: el("span", {
          className: "muted small",
          text: "POST /api/v1/insights/rag-trace",
        }),
      },
      ragToolbar,
      ragSlot,
      ragMetaSlot,
    ),
    panel(
      "Skills 触发规则与规划预览模拟器",
      {
        actions: el("span", {
          className: "muted small",
          text: "POST /api/v1/insights/plan-preview",
        }),
      },
      planToolbar,
      planSlot,
      triggersSlot,
    ),
    panel(
      "最近 Agent 运行剖析（真实事件回放）",
      {
        actions: el("div", { className: "chip-row" }, refreshRuns),
      },
      runsSlot,
    ),
  );

  await Promise.all([loadOverview(), loadRuns()]);
}
