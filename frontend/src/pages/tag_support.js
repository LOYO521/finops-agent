/**
 * 标签支持度查询页：哪些云产品支持标签 API、哪些支持按资源粒度分账。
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

export const meta = {
  title: "标签支持度",
  subtitle: "哪些云产品支持标签 API、哪些能按资源粒度分账（数据来自官方 OpenAPI 元数据与分账明细文档）",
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

function apiChips(apis) {
  if (!apis || !apis.length) return el("span", { className: "muted", text: "-" });
  return el(
    "span",
    { className: "chip-row" },
    apis.map((a) => el("span", { className: "chip ok mono", text: a })),
  );
}

function splitChip(row) {
  return row.split_bill
    ? el("span", { className: "chip ok", text: `✅ 分拆到 ${row.split_item || "资源粒度"}` })
    : el("span", { className: "muted", text: "—" });
}

function codeCell(row) {
  return el("span", { className: "mono", text: row.code });
}

function cnCell(row) {
  const label = row.name || row.split_name || "";
  if (!label) return el("span", { className: "muted", text: "—" });
  return el("span", { text: label });
}

function renderTable(rows) {
  return dataTable({
    columns: [
      {
        key: "code",
        label: "产品 / 商品 code",
        render: (r) => codeCell(r),
      },
      {
        key: "name",
        label: "产品中文名",
        render: (r) => cnCell(r),
      },
      {
        key: "std_apis",
        label: "标准标签 API",
        render: (r) => apiChips(r.std_apis),
      },
      {
        key: "legacy_apis",
        label: "旧式标签 API",
        render: (r) => apiChips(r.legacy_apis),
      },
      {
        key: "split_bill",
        label: "按资源粒度分账",
        render: (r) => splitChip(r),
      },
    ],
    rows,
    empty: "没有匹配的产品",
  });
}

function filterRows(rows, keyword) {
  const kw = keyword.trim().toLowerCase();
  if (!kw) return rows;
  return rows.filter(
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
    kpiCard({ label: "有标签 API 的产品", value: counts.tag_api_products ?? "-" }),
    kpiCard({ label: "分拆型分账产品", value: counts.split_bill_products ?? "-" }),
    kpiCard({ label: "总条目", value: counts.total_rows ?? rows.length }),
    kpiCard({ label: "数据生成日", value: data.generated ?? "-" }),
  );

  const filtered = { rows };
  const tableHost = el("div");
  const countLabel = el("span", { className: "muted small" });

  function redraw(keyword) {
    filtered.rows = filterRows(rows, keyword || "");
    tableHost.replaceChildren(renderTable(filtered.rows));
    countLabel.textContent = `共 ${filtered.rows.length} 条`;
  }

  const searchInput = el("input", {
    className: "input",
    type: "search",
    placeholder: "按产品中文名或 code 过滤，例如 ECS / 对象存储 / Redis / oss",
    onInput: (e) => redraw(e.target.value),
  });

  const searchPanel = panel(
    "产品标签 / 分账支持度查询",
    { actions: el("div", { className: "chip-row" }, countLabel) },
    el("div", { className: "toolbar" }, searchInput),
    tableHost,
  );

  const notesPanel = panel(
    "说明",
    {},
    el(
      "ul",
      { className: "list" },
      el("li", { text: notes.tag_api || "标准标签 API：TagResources / UntagResources / ListTagResources" }),
      el("li", { text: notes.split_bill || "分拆型：出账粒度粗于资源粒度，官方按资源粒度自动拆分。" }),
      el("li", { text: notes.instance_level || "实例型（ECS/SLB/EIP/RDS 等）默认按实例分账，无需白名单。" }),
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
