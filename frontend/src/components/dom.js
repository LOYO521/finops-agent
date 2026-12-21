/**
 * 轻量 DOM 工具：零构建、零依赖，供页面与组件复用。
 */

const SVG_NS = "http://www.w3.org/2000/svg";

function applyProps(node, props) {
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "className") {
      node.setAttribute("class", value);
    } else if (key === "text") {
      node.textContent = value;
    } else if (key === "html") {
      node.innerHTML = value;
    } else if (key === "dataset") {
      Object.assign(node.dataset, value);
    } else if (key === "style" && typeof value === "object") {
      Object.assign(node.style, value);
    } else if (key.startsWith("on") && typeof value === "function") {
      node.addEventListener(key.slice(2).toLowerCase(), value);
    } else if (value === true) {
      node.setAttribute(key, "");
    } else {
      node.setAttribute(key, String(value));
    }
  }
}

function appendChildren(node, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
}

/** 创建 HTML 元素。 */
export function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  applyProps(node, props);
  appendChildren(node, children);
  return node;
}

/** 创建 SVG 元素（需独立命名空间）。 */
export function svgEl(tag, attrs = {}, ...children) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [key, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue;
    // SVG 用 class 属性挂样式，兼容调用方传入 className
    node.setAttribute(key === "className" ? "class" : key, String(value));
  }
  appendChildren(node, children);
  return node;
}

/** 清空节点。 */
export function clear(node) {
  node.replaceChildren();
  return node;
}

/** 面板容器：标题 + 可选右侧操作区。 */
export function panel(title, { actions = null, className = "" } = {}, ...children) {
  const head = el(
    "div",
    { className: "panel-head" },
    el("h2", { text: title }),
    actions,
  );
  return el("section", { className: `panel ${className}`.trim() }, head, ...children);
}

/** HTML 转义，供 innerHTML 之前使用。 */
export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
