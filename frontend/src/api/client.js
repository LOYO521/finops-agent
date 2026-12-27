/**
 * API 客户端：统一封装 fetch、错误结构、SSE 流解析与格式化。
 * 配置仅存于 localStorage（finops.base / finops.key），不上传服务端。
 */

const BASE_STORAGE = "finops.base";
const KEY_STORAGE = "finops.key";
const DEFAULT_BASE = "/api/v1";

export class ApiError extends Error {
  constructor(message, { code = "REQUEST_FAILED", status = 0 } = {}) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

export function getConfig() {
  return {
    base: localStorage.getItem(BASE_STORAGE) || DEFAULT_BASE,
    key: localStorage.getItem(KEY_STORAGE) || "",
  };
}

export function saveConfig({ base, key }) {
  localStorage.setItem(BASE_STORAGE, (base || DEFAULT_BASE).trim().replace(/\/+$/, ""));
  localStorage.setItem(KEY_STORAGE, (key || "").trim());
}

function buildQuery(query) {
  if (!query) return "";
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(query)) {
    if (value === null || value === undefined || value === "") continue;
    params.set(key, String(value));
  }
  const text = params.toString();
  return text ? `?${text}` : "";
}

function errorMessage(payload, status) {
  if (payload && typeof payload === "object") {
    return payload.message || payload.detail || `请求失败（HTTP ${status}）`;
  }
  return `请求失败（HTTP ${status}）`;
}

function buildUrl(base, path, query) {
  return `${base.replace(/\/+$/, "")}${path}${buildQuery(query)}`;
}

async function ensureOk(response) {
  if (response.ok) return;
  let payload = null;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  throw new ApiError(errorMessage(payload, response.status), {
    code: (payload && payload.code) || `HTTP_${response.status}`,
    status: response.status,
  });
}

/** 发起 API 请求并返回已解析的 JSON。 */
export async function api(path, { method = "GET", body, query, signal } = {}) {
  const { base, key } = getConfig();
  const url = buildUrl(base, path, query);
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (key) headers["X-API-Key"] = key;

  let response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
      cache: "no-store",
    });
  } catch (error) {
    if (error?.name === "AbortError") throw error;
    throw new ApiError("无法连接后端，请确认服务已启动且 API Base 正确", {
      code: "NETWORK_ERROR",
    });
  }

  await ensureOk(response);
  if (response.status === 204) return null;
  return response.json();
}

/** 发起 multipart/form-data 上传请求（不手动设置 Content-Type，交给浏览器带 boundary）。 */
export async function apiForm(path, formData, { method = "POST", query, signal } = {}) {
  const { base, key } = getConfig();
  const url = buildUrl(base, path, query);
  const headers = { Accept: "application/json" };
  if (key) headers["X-API-Key"] = key;

  let response;
  try {
    response = await fetch(url, {
      method,
      headers,
      body: formData,
      signal,
      cache: "no-store",
    });
  } catch (error) {
    if (error?.name === "AbortError") throw error;
    throw new ApiError("无法连接后端，请确认服务已启动且 API Base 正确", {
      code: "NETWORK_ERROR",
    });
  }

  await ensureOk(response);
  if (response.status === 204) return null;
  return response.json();
}

/** 触发浏览器下载异步生成的文件（带 X-API-Key 请求头）。 */
function triggerBlobDownload(blob, filename) {
  const objectUrl = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = objectUrl;
  anchor.download = filename;
  document.body.append(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(objectUrl), 1000);
}

/** 下载后端返回的文本/CSV 文件（自动附带 X-API-Key）。 */
export async function downloadFile(path, { query, filename = "export.csv" } = {}) {
  const { base, key } = getConfig();
  const url = buildUrl(base, path, query);
  const headers = {};
  if (key) headers["X-API-Key"] = key;
  let response;
  try {
    response = await fetch(url, { headers, cache: "no-store" });
  } catch {
    throw new ApiError("无法连接后端，请确认服务已启动且 API Base 正确", {
      code: "NETWORK_ERROR",
    });
  }
  await ensureOk(response);
  triggerBlobDownload(await response.blob(), filename);
}

function csvCell(value) {
  const text = value === null || value === undefined ? "" : String(value);
  return /[",\r\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text;
}

/** 在前端生成并下载 CSV（UTF-8 BOM，Excel 可直接打开）。 */
export function downloadCsv(filename, headers, rows) {
  const lines = [headers, ...rows].map((row) => row.map(csvCell).join(","));
  const blob = new Blob([`\ufeff${lines.join("\r\n")}`], {
    type: "text/csv;charset=utf-8",
  });
  triggerBlobDownload(blob, filename);
}

/** 服务健康：sqlite / milvus / llm。 */
export function fetchHealth() {
  return api("/health/deps");
}

/** 系统监控：LLM / Milvus 运行指标。 */
export function fetchMonitoring() {
  return api("/monitoring/overview");
}

/** 主动测试 LLM 连通性（会消耗少量 token）。 */
export function pingLlm() {
  return api("/monitoring/llm/ping", { method: "POST" });
}

/** 技术透视：技术栈、阶段链路、触发规则与提示词元数据。 */
export function fetchInsightsOverview() {
  return api("/insights/overview");
}

/** 技术透视：RAG 召回 → 重排 → 生成全链路追踪。 */
export function traceRag(body) {
  return api("/insights/rag-trace", { method: "POST", body });
}

/** 技术透视：规划预览（不调用 LLM，仅启发式规则 + 反思候选）。 */
export function previewPlan(body) {
  return api("/insights/plan-preview", { method: "POST", body });
}

/** 技术透视：最近 Agent 运行的技术使用剖析。 */
export function fetchInsightRuns(limit = 10) {
  return api("/insights/runs", { query: { limit } });
}

function parseFrame(frame) {
  let event = "message";
  const dataLines = [];
  for (const line of frame.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) dataLines.push(line.slice(5).trim());
  }
  if (!dataLines.length) return null;
  try {
    return { event, data: JSON.parse(dataLines.join("\n")) };
  } catch {
    return { event, data: { raw: dataLines.join("\n") } };
  }
}

/**
 * 订阅 Agent 运行事件流（SSE over fetch，支持 X-API-Key 与断线重连）。
 * 后端会把事件逐条落库，after 参数可实现回放。
 */
export async function streamRun(runId, { onEvent, after = 0, signal } = {}) {
  const { base, key } = getConfig();
  const url = `${base.replace(/\/+$/, "")}/analysis/runs/${runId}/stream?after=${after}`;
  const headers = { Accept: "text/event-stream" };
  if (key) headers["X-API-Key"] = key;

  const response = await fetch(url, { headers, signal, cache: "no-store" });
  if (!response.ok || !response.body) {
    throw new ApiError(`事件流不可用（HTTP ${response.status}）`, {
      code: `HTTP_${response.status}`,
      status: response.status,
    });
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true }).replaceAll("\r\n", "\n");
    let index = buffer.indexOf("\n\n");
    while (index >= 0) {
      const frame = buffer.slice(0, index);
      buffer = buffer.slice(index + 2);
      const parsed = parseFrame(frame);
      if (parsed) onEvent?.(parsed);
      index = buffer.indexOf("\n\n");
    }
  }
  const tail = parseFrame(buffer);
  if (tail) onEvent?.(tail);
}

export function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

/** 轮询异步作业直到 success / failed。 */
export async function pollJob(jobId, { intervalMs = 700, timeoutMs = 60000 } = {}) {
  const started = Date.now();
  while (Date.now() - started < timeoutMs) {
    const job = await api(`/jobs/${jobId}`);
    if (job.status === "success" || job.status === "failed") return job;
    await sleep(intervalMs);
  }
  throw new ApiError("作业执行超时，请稍后重试", { code: "JOB_TIMEOUT" });
}

/* ---------------- 格式化 ---------------- */

export function fmtMoney(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return String(value ?? "-");
  return number.toLocaleString("zh-CN", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
}

export function fmtPct(value, digits = 1) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "-";
  return `${number.toLocaleString("zh-CN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  })}%`;
}

export function fmtInt(value) {
  const number = Number(value);
  return Number.isFinite(number) ? number.toLocaleString("zh-CN") : String(value ?? "-");
}

export function isoDate(date = new Date()) {
  const year = date.getFullYear();
  const month = `${date.getMonth() + 1}`.padStart(2, "0");
  const day = `${date.getDate()}`.padStart(2, "0");
  return `${year}-${month}-${day}`;
}

export function daysAgo(days) {
  const date = new Date();
  date.setDate(date.getDate() - days);
  return isoDate(date);
}

/** 上一自然月，与后端 previous_month() 对齐。 */
export function periodDefault() {
  const now = new Date();
  const date = new Date(now.getFullYear(), now.getMonth() - 1, 1);
  return `${date.getFullYear()}-${`${date.getMonth() + 1}`.padStart(2, "0")}`;
}

/** 当前自然月（成本中心页默认“当月”）。 */
export function currentPeriod() {
  const now = new Date();
  return `${now.getFullYear()}-${`${now.getMonth() + 1}`.padStart(2, "0")}`;
}

export function shortDate(iso) {
  const text = String(iso ?? "");
  return text.length >= 10 ? text.slice(5, 10) : text;
}
