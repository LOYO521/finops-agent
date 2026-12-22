/**
 * API 文档预览弹层：按产品 code 直接查静态 JSON（api-docs.json），
 * 展示 summary / 参数表 / 返回字段 / 错误码，并保留阿里云外链。
 *
 * 不走 /knowledge/search：向量检索对短产品 code 区分度太低（cms/cdn 等在
 * top-20 都找回不到自己），直接查静态表更准也更省一次 LLM 调用。
 */
import { el } from "../components/dom.js";

const DOCS_URL = "./src/data/api-docs.json";

let docsCache = null;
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

async function loadDocs() {
  if (docsCache) return docsCache;
  const resp = await fetch(DOCS_URL, { cache: "no-store" });
  if (!resp.ok) throw new Error(`加载接口文档失败（HTTP ${resp.status}）`);
  docsCache = await resp.json();
  return docsCache;
}

function paramTable(params) {
  const head = el(
    "tr",
    {},
    el("th", { text: "参数" }),
    el("th", { text: "类型" }),
    el("th", { text: "必填" }),
    el("th", { text: "说明" }),
  );
  const rows = params.map((p) =>
    el(
      "tr",
      {},
      el("td", { className: "mono", text: p.name }),
      el("td", { className: "mono small", text: p.type || "" }),
      el("td", { text: p.required ? "是" : "否" }),
      el("td", { className: "small", text: p.desc || "" }),
    ),
  );
  return el("div", { className: "table-wrap" }, el("table", {}, el("thead", {}, head), el("tbody", {}, rows)));
}

function kvList(items, keyName, valName) {
  return el(
    "ul",
    { className: "list" },
    items.map((it) =>
      el("li", {}, el("code", { text: it[keyName] || "" }), ` : ${it[valName] || ""}`),
    ),
  );
}

function renderDoc(container, rec, fallbackUrl) {
  container.replaceChildren();

  const head = el(
    "div",
    { className: "doc-head" },
    rec.summary ? el("p", { text: rec.summary }) : null,
    el(
      "div",
      { className: "chip-row small muted" },
      rec.methods ? el("span", { text: rec.methods }) : null,
      rec.version ? el("span", { text: `版本 ${rec.version}` }) : null,
    ),
  );
  container.append(head);

  if (rec.description) {
    container.append(el("p", { className: "small", text: rec.description }));
  }

  if (rec.params && rec.params.length) {
    container.append(el("h4", { text: "请求参数" }));
    container.append(paramTable(rec.params));
  }

  if (rec.responses && rec.responses.length) {
    container.append(el("h4", { text: "返回字段" }));
    container.append(kvList(rec.responses, "name", "desc"));
  }

  if (rec.errors && rec.errors.length) {
    container.append(el("h4", { text: "错误码" }));
    container.append(kvList(rec.errors, "code", "message"));
  }

  const url = rec.doc_url || fallbackUrl;
  if (url) {
    container.append(
      el("a", {
        className: "link",
        href: url,
        target: "_blank",
        rel: "noopener noreferrer",
        text: "在阿里云查看完整文档 ↗",
      }),
    );
  }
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

  body.append(el("div", { className: "muted small", text: "加载接口文档…" }));
  document.body.append(overlay);
  currentModal = overlay;
  document.addEventListener("keydown", onEsc);

  try {
    const docs = await loadDocs();
    const rec = (((docs || {})[product] || {}).apis || {})[apiName];
    if (!rec) {
      body.replaceChildren(
        el("p", {
          className: "muted small",
          text: "静态文档表里没有这个接口，请用外链查看官方文档。",
        }),
        el("a", {
          className: "link",
          href: docUrl,
          target: "_blank",
          rel: "noopener noreferrer",
          text: "在阿里云查看完整文档 ↗",
        }),
      );
      return;
    }
    renderDoc(body, rec, docUrl);
  } catch (err) {
    body.replaceChildren(
      el("div", { className: "muted small", text: `加载失败：${err.message || err}` }),
    );
  }
}
