/** 知识库页：文档上传管理、RAG 检索、带引用问答、索引重建与 Skills 目录。 */

import { api, apiForm, pollJob } from "../api/client.js";
import { el, panel } from "../components/dom.js";
import { renderMarkdown } from "../components/markdown.js";
import { emptyState, errorState, loadingState, notice } from "../components/state.js";

export const meta = {
  title: "知识库",
  subtitle: "上传 PDF / Word / Markdown 增量入库，Milvus 向量检索并标注引用出处",
};

const PRESETS = ["闲置资源治理", "标签规范与分账", "预算与成本异常"];

function fmtBytes(size) {
  const value = Number(size);
  if (!Number.isFinite(value) || value < 0) return "-";
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / 1024 / 1024).toFixed(2)} MB`;
}

function fmtTime(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso || "-";
  return date.toLocaleString("zh-CN", { hour12: false });
}

function sourceLink(url) {
  if (!url) return "-";
  return el("a", {
    className: "link",
    href: url,
    target: "_blank",
    rel: "noopener noreferrer",
    title: url,
    text: "查看原文 ↗",
  });
}

function hitCard(hit) {
  return el(
    "div",
    { className: "hit" },
    el(
      "div",
      { className: "hit-head" },
      el("span", { text: `${hit.title || "未命名片段"} · ${hit.source || "-"}` }),
      el("span", { className: "mono", text: `score ${Number(hit.score).toFixed(4)}` }),
    ),
    hit.url ? el("div", {}, sourceLink(hit.url)) : null,
    el("div", { className: "hit-text", text: hit.text }),
    el("div", { className: "muted small mono", text: hit.chunk_id }),
  );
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

export async function render(view) {
  /* ---------- 文档管理（上传 / 列表 / 删除） ---------- */
  const fileInput = el("input", {
    type: "file",
    accept: ".md,.markdown,.txt,.pdf,.docx",
    "aria-label": "选择知识文档",
  });
  const uploadButton = el("button", { className: "btn primary", type: "button" }, "上传并入库");
  const refreshButton = el("button", { className: "btn small", type: "button" }, "刷新列表");
  const docStatus = el("span", { className: "muted small" });
  const docSlot = el("div", { style: { marginTop: "12px" } });

  const setDocStatus = (text, isError = false) => {
    docStatus.textContent = text || "";
    docStatus.className = isError ? "small status-error" : "muted small";
  };

  const loadDocuments = async () => {
    docSlot.replaceChildren(loadingState("加载文档列表…"));
    try {
      const data = await api("/knowledge/documents");
      if (!data.items.length) {
        docSlot.replaceChildren(emptyState("知识目录暂无文档，请上传文档或执行 make index"));
        return;
      }
      docSlot.replaceChildren(
        el(
          "div",
          { className: "table-wrap" },
          el(
            "table",
            {},
            el(
              "thead",
              {},
              el(
                "tr",
                {},
                el("th", { text: "标题" }),
                el("th", { text: "来源路径" }),
                el("th", { text: "类型" }),
                el("th", { text: "大小" }),
                el("th", { text: "更新时间" }),
                el("th", { text: "出处" }),
                el("th", { text: "操作" }),
              ),
            ),
            el(
              "tbody",
              {},
              data.items.map((item) => {
                const deleteButton = el("button", { className: "btn small", type: "button" }, "删除");
                deleteButton.addEventListener("click", async () => {
                  const name = item.title || item.name;
                  if (!window.confirm(`确定删除文档「${name}」并从向量库移除吗？`)) return;
                  deleteButton.disabled = true;
                  setDocStatus(`正在删除 ${item.source}…`);
                  try {
                    await api("/knowledge/documents", {
                      method: "DELETE",
                      query: { source: item.source },
                    });
                    setDocStatus(`已删除 ${item.source}`);
                    await loadDocuments();
                  } catch (error) {
                    setDocStatus(`删除失败：${error.message}`, true);
                    deleteButton.disabled = false;
                  }
                });
                return el(
                  "tr",
                  {},
                  el("td", { text: item.title || item.name }),
                  el("td", {}, el("span", { className: "mono", text: item.source })),
                  el("td", { text: String(item.kind || "").toUpperCase() }),
                  el("td", { className: "mono", text: fmtBytes(item.size_bytes) }),
                  el("td", { className: "small", text: fmtTime(item.updated_at) }),
                  el("td", {}, sourceLink(item.url)),
                  el("td", {}, deleteButton),
                );
              }),
            ),
          ),
        ),
      );
    } catch (error) {
      docSlot.replaceChildren(errorState(error, loadDocuments));
    }
  };

  uploadButton.addEventListener("click", async () => {
    const file = fileInput.files && fileInput.files[0];
    if (!file) {
      setDocStatus("请先选择 Markdown / TXT / PDF / Word(.docx) 文件", true);
      return;
    }
    const form = new FormData();
    form.append("file", file, file.name);
    uploadButton.disabled = true;
    setDocStatus(`正在上传并解析 ${file.name}…`);
    try {
      const data = await apiForm("/knowledge/documents", form);
      setDocStatus(`上传成功：${data.source}（${data.chunks} 个切片），已增量入库`);
      fileInput.value = "";
      await loadDocuments();
    } catch (error) {
      setDocStatus(`上传失败：${error.message}`, true);
    } finally {
      uploadButton.disabled = false;
    }
  });
  refreshButton.addEventListener("click", loadDocuments);

  /* ---------- 检索 ---------- */
  const searchInput = el("input", {
    type: "search",
    placeholder: "例如：闲置 ECS 如何治理？",
    "aria-label": "检索关键词",
  });
  searchInput.value = PRESETS[0];
  const searchTopK = el(
    "select",
    { "aria-label": "返回条数" },
    [3, 5, 10].map((value) =>
      el("option", { value: String(value), selected: value === 5 }, `Top ${value}`),
    ),
  );
  const searchSlot = el("div", { style: { display: "grid", gap: "10px" } });

  const doSearch = async () => {
    const query = searchInput.value.trim();
    if (!query) return;
    searchSlot.replaceChildren(loadingState("检索中…"));
    try {
      const data = await api("/knowledge/search", {
        method: "POST",
        body: { query, top_k: Number(searchTopK.value) },
      });
      searchSlot.replaceChildren(
        ...(data.hits.length
          ? data.hits.map(hitCard)
          : [emptyState("未检索到相关片段，请先执行 make index 构建知识库")]),
      );
    } catch (error) {
      searchSlot.replaceChildren(errorState(error, doSearch));
    }
  };

  /* ---------- 问答 ---------- */
  const askInput = el("input", {
    type: "search",
    placeholder: "例如：如何设计标签分账体系？",
    "aria-label": "问答问题",
  });
  askInput.value = "如何设计标签分账体系？";
  const askSlot = el(
    "div",
    { style: { display: "grid", gap: "10px" } },
    el("p", { className: "muted small", text: "回答基于检索片段生成；未配置 LLM 时返回检索结果原文。" }),
  );

  const doAsk = async () => {
    const question = askInput.value.trim();
    if (!question) return;
    askSlot.replaceChildren(loadingState("检索并生成回答…"));
    try {
      const data = await api("/knowledge/ask", {
        method: "POST",
        body: { question, top_k: 5 },
      });
      const answer = el("div", { className: "answer" }, renderMarkdown(data.answer || ""));
      const citations = citationsView(data.citations);
      askSlot.replaceChildren(answer, citations || el("span"));
    } catch (error) {
      askSlot.replaceChildren(errorState(error, doAsk));
    }
  };

  /* ---------- Skills 目录 ---------- */
  const skillsSlot = el("div");

  const loadSkills = async () => {
    skillsSlot.replaceChildren(loadingState());
    try {
      const data = await api("/skills");
      skillsSlot.replaceChildren(
        el(
          "div",
          { className: "table-wrap" },
          el(
            "table",
            {},
            el(
              "thead",
              {},
              el(
                "tr",
                {},
                el("th", { text: "Skill" }),
                el("th", { text: "说明" }),
                el("th", { text: "文档" }),
              ),
            ),
            el(
              "tbody",
              {},
              data.items.map((item) =>
                el(
                  "tr",
                  {},
                  el("td", {}, el("span", { className: "mono", text: item.name })),
                  el("td", { text: item.description }),
                  el("td", {}, el("span", { className: "muted small mono", text: item.doc })),
                ),
              ),
            ),
          ),
        ),
      );
    } catch (error) {
      skillsSlot.replaceChildren(errorState(error, loadSkills));
    }
  };

  /* ---------- 索引重建 ---------- */
  const indexStatus = el("span", { className: "muted small" });
  const reindexButton = el(
    "button",
    {
      className: "btn small",
      type: "button",
      onClick: async () => {
        reindexButton.disabled = true;
        indexStatus.textContent = "提交重建作业…";
        try {
          const accepted = await api("/knowledge/reindex", { method: "POST" });
          indexStatus.textContent = `作业 ${accepted.job_id.slice(0, 8)} 执行中…`;
          const job = await pollJob(accepted.job_id, { timeoutMs: 120000 });
          indexStatus.textContent =
            job.status === "success" ? `重建完成（${job.detail || "ok"}）` : `重建失败：${job.detail}`;
        } catch (error) {
          indexStatus.textContent = `重建失败：${error.message}`;
        } finally {
          reindexButton.disabled = false;
        }
      },
    },
    "重建索引",
  );

  view.append(
    panel(
      "知识文档管理（上传 / 删除）",
      {
        actions: el("span", {
          className: "muted small",
          text: "支持 Markdown / TXT / PDF / Word(.docx)，上传后自动解析切片并增量入库",
        }),
      },
      el(
        "div",
        { className: "toolbar" },
        el(
          "div",
          { className: "field", style: { flex: "1 1 320px" } },
          "选择文档",
          fileInput,
        ),
        uploadButton,
        refreshButton,
        docStatus,
      ),
      docSlot,
    ),
    panel(
      "知识库检索（RAG）",
      { actions: el("div", { className: "chip-row" }, reindexButton, indexStatus) },
      el(
        "div",
        { className: "toolbar", style: { marginBottom: "12px" } },
        el("label", { style: { flex: "1 1 320px" } }, "检索词", searchInput),
        el("label", {}, "条数", searchTopK),
        el("button", { className: "btn primary", type: "button", onClick: doSearch }, "检索"),
        el(
          "div",
          { className: "chip-row" },
          PRESETS.map((preset) =>
            el(
              "button",
              {
                className: "chip",
                type: "button",
                onClick: () => {
                  searchInput.value = preset;
                  doSearch();
                },
              },
              preset,
            ),
          ),
        ),
      ),
      searchSlot,
    ),
    panel(
      "知识库问答",
      { actions: el("span", { className: "muted small", text: "回答必须带引用，不编造来源" }) },
      el(
        "div",
        { className: "toolbar", style: { marginBottom: "12px" } },
        el("label", { style: { flex: "1 1 320px" } }, "问题", askInput),
        el("button", { className: "btn primary", type: "button", onClick: doAsk }, "提问"),
      ),
      askSlot,
    ),
    panel(
      "Skills 目录",
      {
        actions: el("span", {
          className: "muted small",
          text: "GET /api/v1/skills · 文档位于 docs/skills/",
        }),
      },
      notice("Skills 是 Agent 唯一的数据访问入口；每个 Skill 的输入模型会在运行时做 Pydantic 校验。"),
      el("div", { style: { marginTop: "12px" } }, skillsSlot),
    ),
  );

  await Promise.all([loadDocuments(), loadSkills()]);
}
