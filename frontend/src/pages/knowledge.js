/** 知识库页：文档目录管理（分类筛选/批量删除）、混合检索、引用溯源问答、异步重建与 Skills 目录。 */

import { api, apiForm } from "../api/client.js";
import { el, panel } from "../components/dom.js";
import { renderMarkdown } from "../components/markdown.js";
import { emptyState, errorState, loadingState, notice } from "../components/state.js";

export const meta = {
  title: "知识库",
  subtitle: "上传 PDF / Word / Markdown 增量入库，BM25 + 向量混合检索并标注引用出处",
};

const PRESETS = [
  "闲置资源治理",
  "标签规范与分账",
  "预算与成本异常",
  "规格降配",
  "付费方式转换",
  "共享资源分摊",
  "无标签资源治理",
];

const DEFAULT_CATEGORIES = ["general", "aliyun", "upload"];
const KNOWN_CATEGORIES = new Set(DEFAULT_CATEGORIES);

const HIT_CACHE = new Map();

const STATUS_META = {
  pending: ["待处理", "muted-tag"],
  parsing: ["解析中", "warn"],
  indexed: ["已入库", "ok"],
  failed: ["失败", "bad"],
  running: ["运行中", "warn"],
  done: ["已完成", "ok"],
};

let activeModalClose = null;

function fmtBytes(size) {
  const value = Number(size);
  if (!Number.isFinite(value) || value < 0) return "-";
  if (value < 1024) return `${value} B`;
  if (value < 1024 * 1024) return `${(value / 1024).toFixed(1)} KB`;
  return `${(value / 1024 / 1024).toFixed(2)} MB`;
}

function fmtTime(iso) {
  if (!iso) return "-";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString("zh-CN", { hour12: false });
}

function pctWidth(score) {
  const value = Number(score);
  if (!Number.isFinite(value)) return 0;
  return Math.max(0, Math.min(100, Math.round(value * 100)));
}

function sourceLink(url, label = "查看出处 ↗") {
  if (!url) return "-";
  return el("a", {
    className: "link",
    href: url,
    target: "_blank",
    rel: "noopener noreferrer",
    title: url,
    text: label,
  });
}

function statusTag(status) {
  const [label, variant] = STATUS_META[status] || [status || "未知", "muted-tag"];
  return el("span", { className: `tag ${variant}`, text: label });
}

function closeModal() {
  if (activeModalClose) {
    const close = activeModalClose;
    activeModalClose = null;
    close();
  }
}

function openModal({ title, subtitle = "", text = "", url = "", meta = [] }) {
  closeModal();
  const metaRow = meta.filter((item) => item && item[1] !== undefined && item[1] !== "");
  const dialog = el(
    "div",
    { className: "modal", role: "dialog", "aria-modal": "true", "aria-label": title || "查看原文" },
    el(
      "div",
      { className: "modal-head" },
      el(
        "div",
        {},
        el("strong", { text: title || "查看原文" }),
        subtitle ? el("div", { className: "muted small mono", text: subtitle }) : null,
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
    metaRow.length
      ? el(
          "div",
          { className: "modal-meta" },
          metaRow.map(([key, value]) =>
            el(
              "div",
              { className: "modal-meta-item" },
              el("span", { className: "muted small", text: key }),
              el("span", { className: "small mono", text: String(value) }),
            ),
          ),
        )
      : null,
    url ? el("div", { className: "small" }, sourceLink(url)) : null,
    el(
      "div",
      { className: "modal-body" },
      text ? renderMarkdown(text) : el("span", { className: "muted small", text: "暂无原文内容" }),
    ),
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
}

function rememberHits(hits) {
  for (const hit of hits || []) {
    if (!hit) continue;
    for (const key of [hit.doc_id, hit.chunk_id, hit.source]) {
      if (key) HIT_CACHE.set(String(key), hit);
    }
  }
}

function openHitModal(hit) {
  if (!hit) return;
  const docId = hit.doc_id || hit.chunk_id || "";
  const title = hit.doc_title || hit.title || docId || "原文";
  openModal({
    title,
    subtitle: [hit.source, hit.category, hit.product, hit.phase].filter(Boolean).join(" · "),
    text: hit.text || hit.excerpt || "",
    url: hit.url || "",
    meta: [
      ["doc_id", docId],
      ["chunk_id", hit.chunk_id || "-"],
      ["score", Number(hit.score || 0).toFixed(4)],
      ["rrf", Number(hit.rrf_score || 0).toFixed(4)],
      ["vector", Number(hit.vector_score || 0).toFixed(4)],
      ["bm25", Number(hit.bm25_score || 0).toFixed(4)],
      ["tags", (hit.tags || []).join(", ") || "-"],
      ["updated_at", fmtTime(hit.updated_at)],
    ],
  });
}

async function openCitation(citation) {
  const item = citation || {};
  const docId = item.doc_id || item.chunk_id || "";
  const cached = docId ? HIT_CACHE.get(String(docId)) : null;
  if (cached) {
    openHitModal(cached);
    return;
  }
  if (docId) {
    try {
      const data = await api("/knowledge/search", {
        method: "POST",
        body: {
          query: item.title || item.source || docId,
          top_k: 3,
          filters: { doc_id: String(docId) },
        },
      });
      rememberHits(data.hits || []);
      const hit = (data.hits || []).find((h) => String(h.doc_id) === String(docId)) || data.hits?.[0];
      if (hit && hit.text) {
        openHitModal(hit);
        return;
      }
    } catch {
      // 回退到引用元数据弹窗
    }
  }
  openModal({
    title: item.title || item.doc_title || docId || "引用原文",
    subtitle: item.source || "",
    text: "",
    url: item.url || "",
    meta: [
      ["doc_id", docId || "-"],
      ["chunk_id", item.chunk_id || "-"],
      ["source", item.source || "-"],
      ["title", item.title || "-"],
    ],
  });
}

function hitCard(hit) {
  const score = Number(hit.score || 0);
  const width = pctWidth(score);
  const docId = hit.doc_id || hit.chunk_id || "";
  const title = hit.doc_title || hit.title || "未命名片段";
  const viewButton = el(
    "button",
    { className: "btn small", type: "button", onClick: () => openHitModal(hit) },
    "查看原文",
  );
  const metaParts = [
    hit.category ? `分类 ${hit.category}` : "",
    hit.product && hit.product !== "general" ? `产品 ${hit.product}` : "",
    hit.phase && hit.phase !== "general" ? `阶段 ${hit.phase}` : "",
  ].filter(Boolean);
  return el(
    "div",
    { className: "hit" },
    el(
      "div",
      { className: "hit-head" },
      el("span", { text: `${title} · ${hit.source || "-"}` }),
      el("span", { className: "mono", text: `score ${score.toFixed(4)}` }),
    ),
    el(
      "div",
      { className: "score-row" },
      el("span", { className: "small muted", text: "score" }),
      el(
        "div",
        { className: "progress", role: "progressbar", "aria-valuenow": String(width) },
        el("div", { className: "progress-bar", style: { width: `${width}%` } }),
      ),
      el("span", { className: "small mono", text: score.toFixed(4) }),
    ),
    el(
      "div",
      { className: "hit-meta small muted" },
      el("span", { className: "mono", text: `doc_id: ${docId || "-"}` }),
      metaParts.length ? el("span", { text: metaParts.join(" · ") }) : null,
      (hit.tags || []).length
        ? el("span", { text: `标签: ${(hit.tags || []).join(", ")}` })
        : null,
      el("span", {
        className: "mono",
        text: `rrf ${Number(hit.rrf_score || 0).toFixed(4)} · vector ${Number(
          hit.vector_score || 0,
        ).toFixed(4)} · bm25 ${Number(hit.bm25_score || 0).toFixed(4)}`,
      }),
    ),
    el("div", { className: "hit-text", text: hit.text || hit.excerpt || "" }),
    el(
      "div",
      { className: "chip-row" },
      viewButton,
      hit.url ? sourceLink(hit.url) : null,
      el("span", { className: "muted small mono", text: hit.chunk_id || "" }),
    ),
  );
}

function resultNotices(data) {
  const nodes = [];
  if (data?.hint === "coverage_low") {
    nodes.push(notice("知识库覆盖不足，建议补充文档"));
  }
  if (data?.degraded) {
    const info = data.embedding || {};
    const provider = info.provider || "hash";
    nodes.push(
      notice(
        `当前为降级检索（degraded）：未配置 Embedding Key，使用 Hash 向量（provider=${provider}），仅保证链路可跑通。`,
      ),
    );
  }
  return nodes;
}

function citationsView(items) {
  const rows = (items || []).filter(Boolean);
  if (!rows.length) return null;
  return el(
    "div",
    { className: "citations" },
    el("div", { className: "kpi-label", text: `引用来源（${rows.length}）` }),
    rows.map((item, index) => {
      const docId = item.doc_id || item.chunk_id || "";
      const openButton = el(
        "button",
        { className: "btn small", type: "button", onClick: () => openCitation(item) },
        "查看原文",
      );
      return el(
        "div",
        { className: "small citation-row" },
        `[${index + 1}] ${item.title || "-"}${item.source ? ` · ${item.source}` : ""}`,
        docId ? el("span", { className: "mono muted", text: ` · ${docId}` }) : null,
        " ",
        openButton,
        item.url ? el("span", {}, " ", sourceLink(item.url)) : null,
      );
    }),
  );
}

function fillCategoryOptions(select, { allLabel = "全部分类" } = {}) {
  const current = select.value;
  const categories = Array.from(KNOWN_CATEGORIES);
  const options = [
    el("option", { value: "" }, allLabel),
    ...categories.map((category) => el("option", { value: category }, category)),
  ];
  select.replaceChildren(...options);
  select.value = categories.includes(current) || current === "" ? current : "";
}

export async function render(view) {
  let disposed = false;
  let rebuildTimer = null;
  const stopRebuildPolling = () => {
    if (rebuildTimer) {
      clearTimeout(rebuildTimer);
      rebuildTimer = null;
    }
  };

  /* ---------- 文档管理（上传 / 分类筛选 / 批量删除） ---------- */
  const fileInput = el("input", {
    type: "file",
    accept: ".md,.markdown,.txt,.pdf,.docx",
    "aria-label": "选择知识文档",
  });
  const uploadCategory = el(
    "select",
    { "aria-label": "上传分类" },
    el("option", { value: "" }, "自动识别"),
    ...DEFAULT_CATEGORIES.map((category) => el("option", { value: category }, category)),
  );
  const docCategoryFilter = el("select", { "aria-label": "文档分类筛选" });
  fillCategoryOptions(docCategoryFilter, { allLabel: "全部分类" });
  const uploadButton = el("button", { className: "btn primary", type: "button" }, "上传并入库");
  const refreshButton = el("button", { className: "btn small", type: "button" }, "刷新列表");
  const bulkDeleteButton = el(
    "button",
    { className: "btn small", type: "button", disabled: true },
    "批量删除（0）",
  );
  const docStatus = el("span", { className: "muted small" });
  const docSlot = el("div", { style: { marginTop: "12px" } });
  const selectedDocs = new Map();

  const setDocStatus = (text, isError = false) => {
    docStatus.textContent = text || "";
    docStatus.className = isError ? "small status-error" : "muted small";
  };

  const updateBulkButton = () => {
    bulkDeleteButton.textContent = `批量删除（${selectedDocs.size}）`;
    bulkDeleteButton.disabled = selectedDocs.size === 0;
  };

  const deleteDocById = async (doc) => {
    const docId = doc.doc_id || doc.source;
    await api(`/knowledge/${encodeURIComponent(docId)}`, { method: "DELETE" });
  };

  const loadDocuments = async () => {
    docSlot.replaceChildren(loadingState("加载文档列表…"));
    try {
      const category = docCategoryFilter.value;
      const data = await api("/knowledge/list", {
        query: category ? { category } : undefined,
      });
      const items = data.items || [];
      for (const item of items) {
        if (item.category) KNOWN_CATEGORIES.add(item.category);
      }
      fillCategoryOptions(docCategoryFilter, { allLabel: "全部分类" });
      fillCategoryOptions(searchCategory, { allLabel: "全部分类" });
      const availableCategories = Array.from(KNOWN_CATEGORIES);
      fillCategoryOptions(uploadCategory, { allLabel: "自动识别" });
      if (!availableCategories.includes(uploadCategory.value)) uploadCategory.value = "";
      selectedDocs.clear();
      updateBulkButton();
      if (!items.length) {
        docSlot.replaceChildren(
          emptyState("知识目录暂无文档，请上传文档或执行重建索引"),
        );
        return;
      }
      const selectAll = el("input", {
        type: "checkbox",
        "aria-label": "全选当前文档",
      });
      selectAll.addEventListener("change", () => {
        for (const item of items) {
          const docId = item.doc_id || item.source;
          const box = docSlot.querySelector(`input[data-doc-id="${CSS.escape(docId)}"]`);
          if (box) box.checked = selectAll.checked;
          if (selectAll.checked) selectedDocs.set(docId, item);
          else selectedDocs.delete(docId);
        }
        updateBulkButton();
      });
      const rows = items.map((item) => {
        const docId = item.doc_id || item.source;
        const checkbox = el("input", {
          type: "checkbox",
          "aria-label": `选择文档 ${item.title || item.name || docId}`,
          "data-doc-id": docId,
        });
        checkbox.addEventListener("change", () => {
          if (checkbox.checked) selectedDocs.set(docId, item);
          else selectedDocs.delete(docId);
          updateBulkButton();
        });
        const deleteButton = el("button", { className: "btn small", type: "button" }, "删除");
        deleteButton.addEventListener("click", async () => {
          const name = item.title || item.name || item.source;
          if (!window.confirm(`确定删除文档「${name}」并从向量库移除吗？`)) return;
          deleteButton.disabled = true;
          setDocStatus(`正在删除 ${item.source || docId}…`);
          try {
            await deleteDocById(item);
            setDocStatus(`已删除 ${item.source || docId}`);
            await loadDocuments();
          } catch (error) {
            setDocStatus(`删除失败：${error.message}`, true);
            deleteButton.disabled = false;
          }
        });
        const statusCell = el("td", {}, statusTag(item.status));
        if (item.status === "failed" && item.failure_reason) {
          statusCell.append(
            el("div", {
              className: "small status-error",
              title: item.failure_reason,
              text: item.failure_reason,
            }),
          );
        }
        return el(
          "tr",
          {},
          el("td", {}, checkbox),
          el(
            "td",
            {},
            el("div", { text: item.title || item.name || "-" }),
            el("span", {
              className: "muted small mono cell-wrap",
              title: item.source || "",
              text: item.source || "",
            }),
          ),
          el("td", {}, el("span", { className: "mono cell-ellipsis", title: docId, text: docId })),
          el("td", { text: item.category || "general" }),
          statusCell,
          el("td", { className: "num mono", text: String(item.chunk_count ?? 0) }),
          el("td", { className: "num mono", text: fmtBytes(item.size_bytes) }),
          el(
            "td",
            { className: "small", text: fmtTime(item.indexed_at || item.updated_at || item.created_at) },
          ),
          el("td", {}, sourceLink(item.url)),
          el("td", {}, deleteButton),
        );
      });
      docSlot.replaceChildren(
        el(
          "div",
          { className: "table-wrap docs-table" },
          el(
            "table",
            {},
            el(
              "thead",
              {},
              el(
                "tr",
                {},
                el("th", {}, selectAll),
                el("th", { text: "标题 / 来源" }),
                el("th", { text: "doc_id" }),
                el("th", { text: "分类" }),
                el("th", { text: "状态" }),
                el("th", { className: "num", text: "切片数" }),
                el("th", { className: "num", text: "大小" }),
                el("th", { text: "入库时间" }),
                el("th", { text: "出处" }),
                el("th", { text: "操作" }),
              ),
            ),
            el("tbody", {}, rows),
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
    if (uploadCategory.value) form.append("category", uploadCategory.value);
    uploadButton.disabled = true;
    setDocStatus(`正在上传并解析 ${file.name}…`);
    try {
      const data = await apiForm("/knowledge/upload", form);
      const chunks = data.chunk_count ?? data.chunks ?? 0;
      setDocStatus(`上传成功：${data.source}（${chunks} 个切片，状态 ${data.status || "indexed"}）`);
      fileInput.value = "";
      await loadDocuments();
    } catch (error) {
      setDocStatus(`上传失败：${error.message}`, true);
    } finally {
      uploadButton.disabled = false;
    }
  });

  docCategoryFilter.addEventListener("change", loadDocuments);
  refreshButton.addEventListener("click", loadDocuments);
  bulkDeleteButton.addEventListener("click", async () => {
    if (!selectedDocs.size) return;
    const docs = Array.from(selectedDocs.values());
    if (!window.confirm(`确定删除选中的 ${docs.length} 个文档并从向量库移除吗？`)) return;
    bulkDeleteButton.disabled = true;
    const failures = [];
    let done = 0;
    for (const doc of docs) {
      const label = doc.source || doc.doc_id;
      setDocStatus(`正在批量删除（${done + 1}/${docs.length}）${label}…`);
      try {
        await deleteDocById(doc);
        done += 1;
      } catch (error) {
        failures.push(`${label}: ${error.message}`);
      }
    }
    if (failures.length) {
      setDocStatus(`批量删除完成 ${done} 个，失败 ${failures.length} 个：${failures[0]}`, true);
    } else {
      setDocStatus(`已批量删除 ${done} 个文档`);
    }
    await loadDocuments();
  });

  /* ---------- 检索 ---------- */
  const searchInput = el("input", {
    type: "search",
    placeholder: "例如：闲置 ECS 如何治理？",
    "aria-label": "检索关键词",
  });
  searchInput.value = PRESETS[0];
  const searchCategory = el("select", { "aria-label": "分类筛选" });
  fillCategoryOptions(searchCategory, { allLabel: "全部分类" });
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
    searchSlot.replaceChildren(loadingState("混合检索中…"));
    try {
      const body = { query, top_k: Number(searchTopK.value) };
      if (searchCategory.value) body.filters = { category: searchCategory.value };
      const data = await api("/knowledge/search", { method: "POST", body });
      rememberHits(data.hits || []);
      const notices = resultNotices(data);
      const cards = data.hits.length
        ? data.hits.map(hitCard)
        : [emptyState("未检索到相关片段，请先执行 make index 或上传文档构建知识库")];
      searchSlot.replaceChildren(...notices, ...cards);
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
  const traceToggle = el("input", {
    type: "checkbox",
    "aria-label": "引用溯源",
  });
  const askSlot = el(
    "div",
    { style: { display: "grid", gap: "10px" } },
    el("p", {
      className: "muted small",
      text: "回答基于检索片段生成；未配置 LLM 时返回检索结果原文，引用可溯源到原文片段。",
    }),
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
      const nodes = resultNotices(data);
      const answerBox = el(
        "div",
        { className: "answer" },
        renderMarkdown(data.answer || ""),
      );
      if (traceToggle.checked && (data.citations || []).length) {
        const seen = new Set();
        const chips = [];
        for (const citation of data.citations) {
          const docId = citation.doc_id || citation.chunk_id || citation.source || "";
          if (!docId || seen.has(docId)) continue;
          seen.add(docId);
          chips.push(
            el(
              "button",
              {
                className: "cite-chip",
                type: "button",
                title: `查看 ${docId} 原文`,
                onClick: () => openCitation(citation),
              },
              `[引用:${docId}]`,
            ),
          );
        }
        if (chips.length) {
          answerBox.append(
            el(
              "div",
              { className: "trace-refs" },
              el("span", { className: "small muted", text: "引用溯源：" }),
              ...chips,
            ),
          );
        }
      }
      const citations = citationsView(data.citations);
      askSlot.replaceChildren(...nodes, answerBox, citations || el("span"));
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

  /* ---------- 索引重建（异步任务轮询） ---------- */
  const indexStatus = el("span", { className: "muted small" });
  const reindexButton = el(
    "button",
    {
      className: "btn small",
      type: "button",
    },
    "重建索引",
  );

  const pollRebuild = async (taskId) => {
    if (disposed) return;
    try {
      const task = await api(`/knowledge/tasks/${encodeURIComponent(taskId)}`);
      const total = Number(task.total_files || 0);
      const processed = Number(task.processed_files || 0);
      const chunks = Number(task.total_chunks || 0);
      indexStatus.textContent = `任务 ${taskId.slice(0, 8)} ${task.status}：已处理 ${processed}/${total}，切片 ${chunks}${
        task.detail ? `（${task.detail}）` : ""
      }`;
      indexStatus.className =
        task.status === "failed" ? "small status-error" : "muted small";
      if (task.status === "done" || task.status === "failed") {
        reindexButton.disabled = false;
        if (task.status === "done") {
          await loadDocuments();
        }
        return;
      }
      rebuildTimer = setTimeout(() => {
        pollRebuild(taskId);
      }, 800);
    } catch (error) {
      indexStatus.textContent = `查询重建任务失败：${error.message}`;
      indexStatus.className = "small status-error";
      reindexButton.disabled = false;
    }
  };

  reindexButton.addEventListener("click", async () => {
    stopRebuildPolling();
    reindexButton.disabled = true;
    indexStatus.textContent = "提交重建任务…";
    try {
      const accepted = await api("/knowledge/rebuild", { method: "POST", body: {} });
      indexStatus.textContent = `任务 ${String(accepted.task_id).slice(0, 8)} ${accepted.status || "pending"}…`;
      await pollRebuild(accepted.task_id);
    } catch (error) {
      indexStatus.textContent = `重建失败：${error.message}`;
      indexStatus.className = "small status-error";
      reindexButton.disabled = false;
    }
  });

  view.append(
    panel(
      "知识文档管理（上传 / 分类筛选 / 批量删除）",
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
          { className: "field", style: { flex: "1 1 280px" } },
          "选择文档",
          fileInput,
        ),
        el("div", { className: "field" }, "上传分类（可选）", uploadCategory),
        el("div", { className: "field" }, "按分类筛选", docCategoryFilter),
        uploadButton,
        refreshButton,
        bulkDeleteButton,
        docStatus,
      ),
      docSlot,
    ),
    panel(
      "知识库检索（混合检索 BM25 + 向量 + RRF）",
      { actions: el("div", { className: "chip-row" }, reindexButton, indexStatus) },
      el(
        "div",
        { className: "toolbar", style: { marginBottom: "12px" } },
        el(
          "div",
          { className: "field", style: { flex: "1 1 280px" } },
          "检索词",
          searchInput,
        ),
        el("div", { className: "field" }, "分类", searchCategory),
        el("div", { className: "field" }, "条数", searchTopK),
        el("button", { className: "btn primary", type: "button", onClick: doSearch }, "检索"),
        el(
          "div",
          { className: "chip-row", style: { flexBasis: "100%" } },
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
      {
        actions: el("span", {
          className: "muted small",
          text: "回答必须带引用，不编造来源；Milvus 不可用时返回 503",
        }),
      },
      el(
        "div",
        { className: "toolbar", style: { marginBottom: "12px" } },
        el(
          "div",
          { className: "field", style: { flex: "1 1 320px" } },
          "问题",
          askInput,
        ),
        el(
          "div",
          { className: "field", style: { flexDirection: "row", alignItems: "center", gap: "6px", paddingBottom: "8px" } },
          el("span", { text: "引用溯源" }),
          traceToggle,
        ),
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

  return () => {
    disposed = true;
    stopRebuildPolling();
    closeModal();
  };
}
