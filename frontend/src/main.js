/** 前端入口：hash 路由、连接设置与依赖健康状态。 */

import { fetchHealth, getConfig, saveConfig } from "./api/client.js";
import { el } from "./components/dom.js";
import { errorState } from "./components/state.js";
import * as overview from "./pages/overview.js";
import * as bills from "./pages/bills.js";
import * as costcenters from "./pages/costcenters.js";
import * as allocation from "./pages/allocation.js";
import * as analysis from "./pages/analysis.js";
import * as knowledge from "./pages/knowledge.js";
import * as insights from "./pages/insights.js";
import * as monitoring from "./pages/monitoring.js";
import * as resources from "./pages/resources.js";
import * as graph from "./pages/graph.js";
import * as tagSupport from "./pages/tag_support.js";
import * as evals from "./pages/evals.js";

const ROUTES = {
  "/": overview,
  "/bills": bills,
  "/cost-centers": costcenters,
  "/resources": resources,
  "/allocation": allocation,
  "/analysis": analysis,
  "/knowledge": knowledge,
  "/graph": graph,
  "/insights": insights,
  "/monitoring": monitoring,
  "/tag-support": tagSupport,
  "/evals": evals,
};

const DEP_LABELS = {
  sqlite: "SQLite",
  milvus: "Milvus",
  llm: "LLM",
};

let cleanup = null;
let renderToken = 0;

function currentPath() {
  const raw = (window.location.hash || "#/").replace(/^#/, "");
  const path = raw.split("?")[0] || "/";
  return ROUTES[path] ? path : "/";
}

function setActiveNav(path) {
  for (const link of document.querySelectorAll("#nav a")) {
    link.classList.toggle("active", link.dataset.route === path);
  }
}

async function navigate() {
  const path = currentPath();
  const page = ROUTES[path];
  const host = document.getElementById("view");

  document.getElementById("page-title").textContent = page.meta.title;
  document.getElementById("page-subtitle").textContent = page.meta.subtitle;
  document.title = `${page.meta.title} · FinOps Agent`;
  setActiveNav(path);

  const token = renderToken + 1;
  renderToken = token;

  if (cleanup) {
    try {
      cleanup();
    } catch {
      /* 页面清理失败不阻塞路由 */
    }
    cleanup = null;
  }

  const container = el("div", { style: { display: "grid", gap: "16px" } });
  host.replaceChildren(container);
  window.scrollTo({ top: 0, behavior: "instant" });

  try {
    const result = await page.render(container);
    if (typeof result === "function") {
      if (token === renderToken) cleanup = result;
      else result();
    }
  } catch (error) {
    if (token === renderToken) {
      container.replaceChildren(errorState(error, () => navigate()));
    }
  }
}

async function refreshHealth() {
  const dots = document.querySelectorAll("#health .dot");
  const apply = (dep, state, hint) => {
    for (const dot of dots) {
      if (dot.dataset.dep !== dep) continue;
      dot.classList.remove("ok", "warn", "down");
      dot.classList.add(state);
      dot.title = `${DEP_LABELS[dep] || dep}: ${hint}`;
    }
  };
  try {
    const health = await fetchHealth();
    apply("sqlite", health.sqlite === "ok" ? "ok" : "down", health.sqlite);
    apply("milvus", health.milvus === "ok" ? "ok" : "warn", health.milvus);
    apply("llm", health.llm === "configured" ? "ok" : "warn", health.llm);
  } catch {
    apply("sqlite", "down", "unreachable");
    apply("milvus", "down", "unreachable");
    apply("llm", "down", "unreachable");
  }
}

function setupSettings() {
  const form = document.getElementById("settings-form");
  const baseInput = document.getElementById("api-base");
  const keyInput = document.getElementById("api-key");
  const details = form.closest("details");
  const config = getConfig();
  baseInput.value = config.base;
  keyInput.value = config.key;

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    saveConfig({ base: baseInput.value, key: keyInput.value });
    if (details) details.open = false;
    await refreshHealth();
    await navigate();
  });
}

function setupHealthPolling() {
  refreshHealth();
  window.setInterval(refreshHealth, 60000);
}

window.addEventListener("hashchange", () => navigate());
window.addEventListener("DOMContentLoaded", () => {
  setupSettings();
  setupHealthPolling();
  navigate();
});
