/** 通用状态视图：加载 / 错误 / 空态 / 提示。 */

import { el } from "./dom.js";

const HINTS = {
  BILL_NOT_SYNCED: "当前账期没有账单数据，请先执行 make seed（演示数据）或 make sync（阿里云账单同步）。",
  MILVUS_UNAVAILABLE: "Milvus 不可用：请启动向量库（docker compose up -d）并执行 make index 构建知识库。",
  UNAUTHORIZED: "API Key 缺失或错误，请在右上角「连接设置」中填写与后端 .env 一致的 API_KEY。",
  NETWORK_ERROR: "后端未启动或 API Base 配置错误。",
};

export function loadingState(text = "加载中…") {
  return el("div", { className: "state" }, el("span", { className: "spinner" }), text);
}

export function emptyState(text = "暂无数据") {
  return el("div", { className: "state" }, text);
}

export function notice(text) {
  return el("div", { className: "notice" }, text);
}

export function errorState(error, onRetry = null) {
  const code = error?.code || "";
  const hint = HINTS[code];
  const actions = el(
    "div",
    { className: "chip-row" },
    onRetry
      ? el("button", { className: "btn small", type: "button", onClick: onRetry }, "重试")
      : null,
  );
  return el(
    "div",
    { className: "state error" },
    el(
      "div",
      {},
      el("div", { text: `加载失败：${error?.message || error}` }),
      hint ? el("div", { className: "small", text: hint }) : null,
      code ? el("div", { className: "small mono", text: code }) : null,
    ),
    actions,
  );
}

/** 把异步渲染的容器包装成「加载 -> 成功 / 失败」结构。 */
export async function withLoading(container, loader) {
  container.replaceChildren(loadingState());
  try {
    const view = await loader();
    container.replaceChildren(view);
  } catch (error) {
    container.replaceChildren(
      errorState(error, () => {
        withLoading(container, loader);
      }),
    );
  }
}
