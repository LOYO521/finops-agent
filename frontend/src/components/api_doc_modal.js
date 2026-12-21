/**
 * API 文档预览弹层：点 API chip 时调知识库检索，展示该接口的参数说明。
 * 同时保留「在阿里云打开」的外链。
 */
import { el } from "../components/dom.js";
import { api } from "../api/client.js";

let currentModal = null;

function onEsc(e) {
  if (e.key === "Escape") closeModal();
}

function closeModal() {
  if (currentModal) {
    currentModal.remove();
    currentModal = null;
    document.removeEventListener("keydown", onEsc);
  }
}

/** 去重取前 N 条片段 */
function pickSnippets(hits, limit = 4) {
  const out = [];
  for (const h of hits || []) {
    const t = String(h.text || "").trim();
    if (!t || out.includes(t)) continue;
    out.push(t);
    if (out.length >= limit) break;
  }
  return out;
}

export async function openApiDoc({ api: apiName, product, productName, docUrl }) {
  closeModal();

  const body = el("div", { className: "modal-body" });
  const overlay = el(
    "div",
    {
      className: "modal-overlay",
      onClick: (e) => {
        if (e.target === overlay) closeModal();
      },
    },
    el(
      "div",
      { className: "modal-card" },
      el(
        "div",
        { className: "modal-head" },
        el(
          "div",
          {},
          el("strong", { text: apiName }),
          el("div", { className: "muted small", text: `${productName || ""}（${product}）` }),
        ),
        el("button", {
          className: "chip",
          type: "button",
          text: "✕",
          title: "关闭",
          onClick: closeModal,
        }),
      ),
      body,
    ),
  );

  body.append(el("div", { className: "muted small", text: "正在检索接口文档…" }));
  document.body.append(overlay);
  currentModal = overlay;
  document.addEventListener("keydown", onEsc);

  try {
    const data = await api("/knowledge/search", {
      method: "POST",
      body: { query: `${apiName} ${product} 参数`, top_k: 6 },
    });

    // 优先保留该产品的文档片段
    const all = data.hits || [];
    const mine = all.filter((h) => String(h.source || "").includes(product));
    const snippets = pickSnippets(mine.length ? mine : all);

    body.replaceChildren();

    if (docUrl) {
      body.append(
        el("a", {
          className: "link",
          href: docUrl,
          target: "_blank",
          rel: "noopener noreferrer",
          text: "在阿里云查看完整文档 ↗",
        }),
      );
    }

    if (snippets.length) {
      body.append(el("h4", { text: "知识库检索片段" }));
      for (const s of snippets) {
        body.append(el("pre", { className: "doc-snippet", text: s }));
      }
    } else {
      body.append(
        el("p", { className: "muted small", text: "知识库中暂未检索到该接口文档，可点上方链接查看官方文档。" }),
      );
    }
  } catch (err) {
    body.replaceChildren(
      el("div", { className: "muted small", text: `检索失败：${err.message || err}` }),
    );
  }
}
