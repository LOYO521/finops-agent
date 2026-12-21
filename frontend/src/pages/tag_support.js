/**
 * 标签支持度查询页：哪些云产品支持标签 API、哪些支持按资源粒度分账。
 *
 * 结论列只有两个：
 *   - 支持标签：✅ 支持 / ❌ 不支持（用户关心的直接答案）
 *   - 支持分账：✅ 实例型按实例分账 / ✅ 分拆型按资源粒度分账 / ❌ 不支持
 *
 * 数据来源（静态 JSON，随前端一起发布，无需后端接口）：
 *   /src/data/tag-support.json
 *     - tag API：aliyun-cli v3.7.1 内嵌 OpenAPI 元数据离线导出
 *     - 分拆型分账：阿里云「分账明细」官方文档原表
 */

import { el, panel } from "../components/dom.js";
import { kpiCard } from "../components/kpi.js";
import { emptyState, errorState, loadingState } from "../components/state.js";
import { dataTable } from "../components/table.js";
import { openApiDoc } from "../components/api_doc_modal.js";

export const meta = {
  title: "标签支持度",
  subtitle: "哪些云产品支持标签、哪些能按资源粒度分账（数据来自官方 OpenAPI 元数据与分账明细文档）",
};

const DATA_URL = "./src/data/tag-support.json";

let cache = null;

async function loadData() {
  if (cache) return cache;
  const resp = await fetch(DATA_URL, { cache: "no-store" });
  if (!resp.ok) throw new Error(`加载标签支持度数据失败（HTTP ${resp.status}）`);
  cache = await resp.json();
  return cache;
}

function apiChip(api, cls, url, row) {
  if (!url) return el("span", { className: `chip ${cls || "ok"} mono`, text: api });
  return el("button", {
    className: `chip ${cls || "ok"} mono`,
    type: "button",
    title: `查看 ${api} 接口文档`,
    text: api,
    onClick: () =>
      openApiDoc({
        api,
        product: row ? row.code : "",
        productName: row ? row.name : "",
        docUrl: url,
      }),
  });
}

function apiChips(apis, cls, row) {
  if (!apis || !apis.length) return el("span", { className: "muted", text: "-" });
  const docs = (row && row.api_docs) || {};
  return el(
    "span",
    { className: "chip-row" },
    apis.map((a) => apiChip(a, cls, docs[a], row)),
  );
}

function queryChips(row) {
  return apiChips(row.query_apis, "ok", row);
}

function writeChips(row) {
  return apiChips(row.write_apis, "warn", row);
}


function codeCell(row) {
  return el("span", { className: "mono", text: row.code });
}

function cnCell(row) {
  const label = row.name || row.split_name || "";
  if (!label) return el("span", { className: "muted", text: "—" });
  return el("span", { text: label });
}

function yesChip(text) {
  return el("span", { className: "chip ok", text });
}

function noChip(text) {
  return el("span", { className: "chip bad", text });
}

/** 第一列：支持标签（是/否），一眼可判。 */
function tagVerdictCell(row) {
  if (row.tag_supported) return yesChip("✅ 支持");
  return noChip("❌ 不支持");
}

/** 第二列：支持分账，区分实例型 / 分拆型 / 不支持。 */
function billVerdictCell(row) {
  if (row.bill_mode === "split") return yesChip("✅ 分拆型");
  if (row.bill_mode === "instance") return yesChip("✅ 实例型");
  return noChip("❌ 不支持");
}

/** 补充说明：分账粒度。 */
function billDetailCell(row) {
  if (row.bill_mode === "split") {
    return el("span", { className: "muted small", text: `按 ${row.split_item || "资源"} 拆分` });
  }
  if (row.bill_mode === "instance") {
    return el("span", { className: "muted small", text: "按实例分账" });
  }
  return el("span", { className: "muted", text: "—" });
}

function renderTable(rows) {
  return dataTable({
    columns: [
      { key: "tag_supported", label: "标签 API", render: (r) => tagVerdictCell(r) },
      { key: "bill_supported", label: "标签分账", render: (r) => billVerdictCell(r) },
      { key: "code", label: "产品 / 商品 code", render: (r) => codeCell(r) },
      { key: "name", label: "产品中文名", render: (r) => cnCell(r) },
      { key: "bill_detail", label: "分账粒度", render: (r) => billDetailCell(r) },
      { key: "query_apis", label: "① 查询 API（按 ARN）", render: (r) => queryChips(r) },
      { key: "write_apis", label: "② 修改 API", render: (r) => writeChips(r) },
      { key: "legacy_apis", label: "旧式标签 API", render: (r) => apiChips(r.legacy_apis, "ok", r) },
    ],
    rows,
    empty: "没有匹配的产品",
  });
}

function filterRows(rows, keyword, mode) {
  let out = rows;
  if (mode === "tag_yes") out = out.filter((r) => r.tag_supported);
  if (mode === "tag_no") out = out.filter((r) => !r.tag_supported);
  if (mode === "bill_yes") out = out.filter((r) => r.bill_supported);
  if (mode === "bill_no") out = out.filter((r) => !r.bill_supported);
  if (mode === "split") out = out.filter((r) => r.bill_mode === "split");
  if (mode === "query_only") out = out.filter((r) => (r.query_apis || []).length && !(r.write_apis || []).length);
  if (mode === "write_only") out = out.filter((r) => (r.write_apis || []).length && !(r.query_apis || []).length);

  const kw = keyword.trim().toLowerCase();
  if (!kw) return out;
  return out.filter(
    (r) =>
      String(r.code || "").toLowerCase().includes(kw) ||
      String(r.name || "").toLowerCase().includes(kw) ||
      String(r.split_name || "").toLowerCase().includes(kw),
  );
}

export async function render(container) {
  container.replaceChildren(loadingState("加载标签支持度数据…"));

  let data;
  try {
    data = await loadData();
  } catch (err) {
    container.replaceChildren(errorState(err, () => render(container)));
    return;
  }

  const rows = data.products || [];
  const counts = data.counts || {};
  const notes = data.notes || {};

  const kpis = el(
    "div",
    { className: "grid kpis" },
    kpiCard({ label: "支持标签 API", value: counts.tag_supported ?? "-" }),
    kpiCard({ label: "有标签 API（标准）", value: counts.tag_std ?? "-" }),
    kpiCard({ label: "不支持标签", value: counts.tag_unsupported ?? "-" }),
    kpiCard({ label: "支持分账", value: counts.bill_supported ?? "-" }),
    kpiCard({ label: "其中分拆型", value: counts.bill_split ?? "-" }),
    kpiCard({ label: "只查询无修改", value: counts.query_only ?? "-" }),
    kpiCard({ label: "只修改无查询", value: counts.write_only ?? "-" }),
  );

  const filtered = { rows };
  const tableHost = el("div");
  const countLabel = el("span", { className: "muted small" });
  let currentMode = "all";

  function redraw(keyword) {
    filtered.rows = filterRows(rows, keyword || "", currentMode);
    tableHost.replaceChildren(renderTable(filtered.rows));
    countLabel.textContent = `共 ${filtered.rows.length} 条`;
  }

  const searchInput = el("input", {
    className: "input",
    type: "search",
    placeholder: "按产品中文名或 code 过滤，例如 ECS / 对象存储 / Redis / oss",
    onInput: (e) => redraw(e.target.value),
  });

  const modes = [
    { id: "all", label: "全部" },
    { id: "tag_yes", label: "✅ 支持标签" },
    { id: "tag_no", label: "❌ 不支持标签" },
    { id: "bill_yes", label: "✅ 支持分账" },
    { id: "bill_no", label: "❌ 不支持分账" },
    { id: "split", label: "分拆型" },
    { id: "query_only", label: "只查询无修改" },
    { id: "write_only", label: "只修改无查询" },
  ];

  const modeButtons = modes.map((m) =>
    el("button", {
      className: "chip",
      text: m.label,
      type: "button",
      onClick: () => {
        currentMode = m.id;
        for (const b of modeButtons) b.classList.remove("active");
        modeButtons.find((b) => b.textContent === m.label).classList.add("active");
        redraw(searchInput.value);
      },
    }),
  );
  modeButtons[0].classList.add("active");

  const searchPanel = panel(
    "产品标签 / 分账支持度查询",
    { actions: el("div", { className: "chip-row" }, countLabel) },
    el("div", { className: "toolbar" }, searchInput),
    el("div", { className: "chip-row" }, modeButtons),
    tableHost,
  );

  const notesPanel = panel(
    "说明",
    {},
    el(
      "ul",
      { className: "list" },
      el("li", { text: "点任意 API 名称可直接跳转阿里云官方接口文档（api.aliyun.com，带该产品的 apiVersion）。" }),
      el("li", { text: "调用顺序：① 先用「查询 API」按 ARN 查出资源 ID 与已有标签（ListTagResources / DescribeTags 等）；② 再调「修改 API」打标或解标（TagResources / UntagResources）。" }),
      el("li", { text: "① 查询 API（绿色）= 只读，按 ARN 过滤；② 修改 API（橙色）= 写操作，需传资源 ID。" }),
      el("li", { text: "「标签 API」= 产品是否提供打标接口。✅ 支持 = 能打标签；❌ 不支持 = 该产品没有标签能力。" }),
      el("li", { text: "⚠️ 「只查询无修改」：能查标签但改不了（如 bpstudio / dbfs / ddoscoo / oceanbasepro / resourcecenter，多为旧式 DescribeTagKeys 这类接口）。「只修改无查询」：只能凭资源 ID 直接打标、没法按 ARN 先查（arms / bssopenapi / dlfnext / milvus / pai-dlc / selectdb / starrocks），不适合「先查后改」自动化。" }),
      el("li", { text: "「标签分账」两种模式：实例型 = 按实例粒度默认分账（ECS/SLB/EIP/RDS 等）；分拆型 = 出账粒度粗于资源粒度，官方按资源自动拆分（如 OSS 拆到 bucket）。" }),
      el("li", { text: "⚠️ 本表只收录了「有标签 API」与「官方分拆清单」两类，因此不含「两项都不支持」的产品（如域名、云监控按量项）。未见某个产品名 ≠ 一定不支持，请先按 code 搜索确认。" }),
      el("li", { text: notes.limitation || "TAG_BILL_SUPPORT 能力位属运行时数据，需 ListSupportResourceTypes 权限查询。" }),
    ),
    el(
      "p",
      { className: "muted small" },
      `数据源：${data.sources?.tag_api || "aliyun-cli 内嵌 OpenAPI 元数据"} · `,
      data.sources?.split_bill
        ? el("a", {
            className: "link",
            href: data.sources.split_bill,
            target: "_blank",
            rel: "noopener noreferrer",
            text: "分账明细文档 ↗",
          })
        : null,
    ),
  );

  redraw("");

  container.replaceChildren(kpis, searchPanel, notesPanel);

  // 无清理逻辑
  if (!rows.length) container.append(emptyState("标签支持度数据为空"));
}
