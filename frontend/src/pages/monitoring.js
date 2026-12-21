/** 系统监控页：LLM 与 Milvus 调用指标、状态明细与连通性测试。 */

import { fetchMonitoring, pingLlm } from "../api/client.js";
import { el, panel } from "../components/dom.js";
import { kpiGrid } from "../components/kpi.js";
import { errorState } from "../components/state.js";
import { dataTable } from "../components/table.js";

export const meta = {
  title: "系统监控",
  subtitle: "LLM / Milvus 调用指标与连通性，含按模型、API Key 的 Token 消费与估算费用",
};

const REFRESH_MS = 5000;

function fmtMs(value) {
  return value === null || value === undefined ? "-" : `${value} ms`;
}

function fmtRate(value) {
  return value === null || value === undefined ? "-" : `${(Number(value) * 100).toFixed(1)}%`;
}

function fmtCost(value) {
  if (value === null || value === undefined) return "未定价";
  const num = Number(value);
  if (!Number.isFinite(num)) return "-";
  if (num === 0) return "0.00";
  if (Math.abs(num) < 0.01) return num.toFixed(6);
  return num.toFixed(4);
}

function fmtTokens(value) {
  return value === null || value === undefined ? "-" : Number(value).toLocaleString("zh-CN");
}

function fmtTs(text) {
  if (!text) return "-";
  const normalized = String(text).replace(/([+-]\d{2})(\d{2})$/, "$1:$2");
  const date = new Date(normalized);
  return Number.isNaN(date.getTime())
    ? String(text)
    : date.toLocaleString("zh-CN", { hour12: false });
}

function statusCell(ok) {
  return el(
    "span",
    {},
    el("span", {
      className: `dot ${ok ? "ok" : "down"}`,
      style: { marginRight: "6px" },
    }),
    ok ? "成功" : "失败",
  );
}

function kvTable(rows) {
  const body = el("tbody");
  for (const [label, value] of rows) {
    body.append(
      el(
        "tr",
        {},
        el("th", {
          text: label,
          style: { width: "150px", textAlign: "left", fontWeight: "500" },
        }),
        el("td", {}, value),
      ),
    );
  }
  return el("div", { className: "table-wrap" }, el("table", {}, body));
}

function llmKpis(llm) {
  const stats = llm.stats || {};
  const usage = llm.usage || {};
  const costLabel = usage.complete === false ? "估算消费（部分模型未定价）" : "估算消费（按单价估算）";
  return kpiGrid([
    { label: "LLM 调用次数", value: stats.calls ?? 0, unit: "次" },
    { label: "成功率", value: fmtRate(stats.success_rate), unit: "" },
    { label: "平均延迟", value: fmtMs(stats.avg_latency_ms), unit: "" },
    { label: "累计 Tokens（入/出）", value: `${fmtTokens(stats.input_tokens ?? 0)} / ${fmtTokens(stats.output_tokens ?? 0)}`, unit: "" },
    // unit 不用 "元"，避免 kpiCard 以两位小数 fmtMoney 格式化小额估算费用
    { label: costLabel, value: `¥${fmtCost(usage.total_cost ?? 0)}`, unit: "" },
  ]);
}

function milvusKpis(milvus) {
  const stats = milvus.stats || {};
  return kpiGrid([
    { label: "检索次数", value: stats.searches ?? 0, unit: "次" },
    { label: "失败次数", value: stats.failed ?? 0, unit: "次" },
    { label: "平均延迟", value: fmtMs(stats.avg_latency_ms), unit: "" },
    { label: "向量行数", value: milvus.row_count ?? "-", unit: "条" },
  ]);
}

function llmStatusPanel(llm, pingState) {
  const embedding = llm.embedding || {};
  const keyNode = llm.configured
    ? el(
        "span",
        {},
        el("span", { className: "dot ok", style: { marginRight: "6px" } }),
        el("span", { className: "mono", text: llm.key_masked || "已配置" }),
        llm.key_name ? el("span", { className: "muted small", text: ` · ${llm.key_name}` }) : null,
      )
    : el("span", {}, el("span", { className: "dot warn", style: { marginRight: "6px" } }), "未配置");
  const embedKeyNode = embedding.configured
    ? el(
        "span",
        {},
        el("span", { className: "mono", text: embedding.key_masked || "已配置" }),
        el("span", { className: "muted small", text: ` · ${embedding.key_name || "DASHSCOPE_API_KEY"}` }),
      )
    : el("span", { className: "muted small", text: "未配置" });

  const pingResult = el("span", { className: "muted small", text: pingState.text || "" });
  const pingBtn = el(
    "button",
    {
      className: "btn small",
      type: "button",
      onClick: async () => {
        pingBtn.disabled = true;
        pingResult.textContent = "测试中…";
        try {
          const result = await pingLlm();
          const text = result.ok
            ? `连通正常（${result.latency_ms} ms，回复：${result.reply || "-"}）`
            : `测试失败：${result.error}`;
          pingResult.textContent = text;
          pingState.text = text;
        } catch (error) {
          const text = `请求失败：${error.message}`;
          pingResult.textContent = text;
          pingState.text = text;
        } finally {
          pingBtn.disabled = false;
        }
      },
    },
    "测试 LLM 连通性",
  );

  const degraded = embedding.degraded
    ? el("span", { className: "muted small", text: "（未配置百炼 Key，RAG 降级为 Hash 向量）" })
    : null;

  return panel(
    "LLM 状态",
    { actions: el("span", { className: "muted small", text: llm.provider }) },
    kvTable([
      ["提供商", el("span", { text: llm.provider })],
      ["对话模型", el("span", { className: "mono", text: llm.model })],
      ["Base URL", el("span", { className: "mono", text: llm.base_url })],
      ["对话 Key（掩码）", keyNode],
      [
        "Embedding",
        el("span", { className: "mono", text: `${embedding.model} · ${embedding.dim} 维` }),
        degraded,
      ],
      ["Embedding Key（掩码）", embedKeyNode],
    ]),
    el("div", { className: "toolbar", style: { marginTop: "10px" } }, pingBtn, pingResult),
  );
}

function milvusStatusPanel(milvus) {
  const available = Boolean(milvus.available);
  const rows = [
    ["地址", el("span", { className: "mono", text: `${milvus.host}:${milvus.port}` })],
    ["集合", el("span", { className: "mono", text: milvus.collection })],
    [
      "可用性",
      el(
        "span",
        {},
        el("span", { className: `dot ${available ? "ok" : "down"}`, style: { marginRight: "6px" } }),
        available ? "可用" : "不可用",
      ),
    ],
    ["向量行数", el("span", { text: milvus.row_count ?? "-" })],
  ];
  if (milvus.error) {
    rows.push(["错误", el("span", { className: "small", style: { color: "var(--danger)" }, text: milvus.error })]);
  }
  return panel(
    "Milvus 状态",
    { actions: el("span", { className: "muted small", text: "每 5 秒探测" }) },
    kvTable(rows),
    el(
      "p",
      { className: "muted small", style: { marginTop: "10px" } },
      "冷启动排查：docker compose ps 确认 etcd / minio / milvus 为 healthy，或 docker compose up -d etcd minio milvus。",
    ),
  );
}

function llmRecentTable(llm) {
  return dataTable({
    columns: [
      { key: "ts", label: "时间", render: (row) => el("span", { className: "small", text: fmtTs(row.ts) }) },
      { key: "kind", label: "类型" },
      { key: "model", label: "模型", render: (row) => el("span", { className: "mono", text: row.model }) },
      {
        key: "key",
        label: "API Key（掩码）",
        render: (row) =>
          el("span", {
            className: "mono small",
            text: row.key_masked || "-",
            title: row.key_name || "",
          }),
      },
      { key: "ok", label: "状态", render: (row) => statusCell(row.ok) },
      { key: "latency_ms", label: "耗时", align: "num", render: (row) => el("span", { text: fmtMs(row.latency_ms) }) },
      {
        key: "tokens",
        label: "Tokens（入/出）",
        align: "num",
        render: (row) =>
          el("span", {
            text:
              row.input_tokens !== null && row.input_tokens !== undefined
                ? `${row.input_tokens ?? 0} / ${row.output_tokens ?? 0}`
                : row.tokens ?? "-",
          }),
      },
      {
        key: "error",
        label: "错误",
        render: (row) =>
          el("span", { className: "small muted", text: row.error ? String(row.error).slice(0, 80) : "-" }),
      },
    ],
    rows: llm.recent || [],
    empty: "暂无 LLM 调用记录（发起一次 Agent 分析或知识库问答后出现）",
  });
}

function usageNote(usage) {
  if (usage.complete === false && usage.unpriced_models?.length) {
    return `按 config/llm_pricing.yaml 估算 · 未定价模型：${usage.unpriced_models.join("、")}`;
  }
  return "按 config/llm_pricing.yaml 估算，实际扣费以云厂商账单为准";
}

function usageByModelTable(usage) {
  return dataTable({
    columns: [
      { key: "kind", label: "类型", render: (row) => el("span", { className: "chip", text: row.kind }) },
      { key: "model", label: "模型", render: (row) => el("span", { className: "mono", text: row.model }) },
      { key: "provider", label: "提供商" },
      { key: "calls", label: "调用", align: "num" },
      {
        key: "tokens",
        label: "Tokens（入/出）",
        align: "num",
        render: (row) =>
          el("span", {
            className: "mono small",
            text: `${fmtTokens(row.input_tokens)} / ${fmtTokens(row.output_tokens)}`,
          }),
      },
      {
        key: "unit_price",
        label: "单价（元/千 tokens）",
        render: (row) =>
          row.unit_price
            ? el("span", {
                className: "mono small",
                text: `入 ${row.unit_price.input_per_1k} / 出 ${row.unit_price.output_per_1k}`,
              })
            : el("span", { className: "muted small", text: "未定价" }),
      },
      {
        key: "cost",
        label: "估算费用",
        align: "num",
        render: (row) =>
          el("span", { className: "mono", text: row.priced ? `¥${fmtCost(row.cost)}` : "未定价" }),
      },
    ],
    rows: usage.by_model || [],
    empty: "暂无模型消费记录（发起一次 Agent 分析或知识库问答后出现）",
  });
}

function usageByKeyTable(usage) {
  return dataTable({
    columns: [
      {
        key: "key_name",
        label: "Key 名称",
        render: (row) => el("span", { className: "mono", text: row.key_name || "-" }),
      },
      {
        key: "key_masked",
        label: "API Key（掩码）",
        render: (row) => el("span", { className: "mono", text: row.key_masked || "-" }),
      },
      {
        key: "providers",
        label: "提供商",
        render: (row) => el("span", { text: (row.providers || []).join(", ") || "-" }),
      },
      {
        key: "models",
        label: "模型",
        render: (row) => el("span", { className: "mono small", text: (row.models || []).join(", ") || "-" }),
      },
      { key: "calls", label: "调用", align: "num" },
      {
        key: "tokens",
        label: "Tokens（入/出）",
        align: "num",
        render: (row) =>
          el("span", {
            className: "mono small",
            text: `${fmtTokens(row.input_tokens)} / ${fmtTokens(row.output_tokens)}`,
          }),
      },
      {
        key: "cost",
        label: "估算费用",
        align: "num",
        render: (row) =>
          row.cost === null || row.cost === undefined
            ? el("span", { className: "muted small", text: "未定价" })
            : el("span", { className: "mono", text: `¥${fmtCost(row.cost)}${row.priced ? "" : "*"}` }),
      },
    ],
    rows: usage.by_key || [],
    empty: "暂无 API Key 消费记录（发起一次 Agent 分析或知识库问答后出现）",
  });
}

function milvusRecentTable(milvus) {
  return dataTable({
    columns: [
      { key: "ts", label: "时间", render: (row) => el("span", { className: "small", text: fmtTs(row.ts) }) },
      { key: "ok", label: "状态", render: (row) => statusCell(row.ok) },
      { key: "latency_ms", label: "耗时", align: "num", render: (row) => el("span", { text: fmtMs(row.latency_ms) }) },
      { key: "hits", label: "命中数", align: "num" },
      {
        key: "error",
        label: "错误",
        render: (row) =>
          el("span", { className: "small muted", text: row.error ? String(row.error).slice(0, 80) : "-" }),
      },
    ],
    rows: milvus.recent || [],
    empty: "暂无检索记录（知识库问答或 Agent search_best_practice 调用后出现）",
  });
}

export async function render(view) {
  let alive = true;
  let timer = null;
  let inflight = false;
  let auto = true;
  const pingState = { text: "" };

  const status = el("span", { className: "muted small", text: "等待数据…" });
  const body = el("div", { className: "page-body", style: { display: "grid", gap: "16px" } });

  const refreshBtn = el(
    "button",
    { className: "btn small", type: "button", onClick: () => load(true) },
    "立即刷新",
  );
  const autoToggle = el("input", {
    type: "checkbox",
    style: { width: "auto" },
    onChange: (event) => {
      auto = event.target.checked;
      schedule();
    },
  });
  autoToggle.checked = true;

  const toolbar = panel(
    "监控范围",
    { actions: el("div", { className: "chip-row" }, refreshBtn) },
    el(
      "div",
      { className: "toolbar" },
      el("label", {}, "自动刷新（5 秒）", autoToggle),
      status,
      el("span", {
        className: "muted small",
        text: "指标与费用为进程内存统计，服务重启后清零；费用按 config/llm_pricing.yaml 单价估算，实际以云厂商账单为准。",
      }),
    ),
  );

  view.append(toolbar, body);

  function schedule() {
    if (timer) {
      clearInterval(timer);
      timer = null;
    }
    if (auto) timer = setInterval(() => load(false), REFRESH_MS);
  }

  function buildSections(data) {
    const llm = data.llm || {};
    const milvus = data.milvus || {};
    return [
      el(
        "div",
        {},
        el("h2", { className: "muted small", text: "LLM", style: { margin: "0 0 8px" } }),
        llmKpis(llm),
      ),
      el(
        "div",
        {},
        el("h2", { className: "muted small", text: "Milvus", style: { margin: "0 0 8px" } }),
        milvusKpis(milvus),
      ),
      el("div", { className: "grid two" }, llmStatusPanel(llm, pingState), milvusStatusPanel(milvus)),
      panel(
        "按模型消费统计",
        { actions: el("span", { className: "muted small", text: usageNote(llm.usage || {}) }) },
        usageByModelTable(llm.usage || {}),
      ),
      panel(
        "按 API Key 消费统计",
        { actions: el("span", { className: "muted small", text: "Key 仅展示掩码，不输出明文" }) },
        usageByKeyTable(llm.usage || {}),
      ),
      panel("LLM 最近调用", {}, llmRecentTable(llm)),
      panel("Milvus 最近检索", {}, milvusRecentTable(milvus)),
    ];
  }

  async function load(manual) {
    if (!alive || inflight) return;
    inflight = true;
    if (manual) refreshBtn.disabled = true;
    try {
      const data = await fetchMonitoring();
      if (!alive) return;
      status.textContent = `更新于 ${new Date().toLocaleTimeString("zh-CN", { hour12: false })} · 服务运行 ${Math.round(
        data.uptime_seconds ?? 0,
      )} 秒`;
      body.replaceChildren(...buildSections(data));
    } catch (error) {
      if (alive) body.replaceChildren(errorState(error, () => load(true)));
    } finally {
      inflight = false;
      refreshBtn.disabled = false;
    }
  }

  await load(true);
  schedule();

  return () => {
    alive = false;
    if (timer) clearInterval(timer);
  };
}
