/** 通用表格：列定义驱动，支持自定义渲染与空态。 */

import { el } from "./dom.js";

export function dataTable({ columns, rows = [], empty = "暂无数据", className = "" }) {
  const head = el(
    "thead",
    {},
    el(
      "tr",
      {},
      columns.map((column) =>
        el("th", {
          className: column.align === "num" ? "num" : "",
          text: column.label,
        }),
      ),
    ),
  );

  const body = el("tbody");
  if (!rows.length) {
    body.append(
      el(
        "tr",
        { className: "empty-row" },
        el("td", { colspan: String(columns.length) }, empty),
      ),
    );
  } else {
    for (const row of rows) {
      body.append(
        el(
          "tr",
          {},
          columns.map((column) =>
            el(
              "td",
              { className: column.align === "num" ? "num" : "" },
              column.render
                ? column.render(row)
                : el("span", { text: String(row[column.key] ?? "-") }),
            ),
          ),
        ),
      );
    }
  }

  return el("div", { className: `table-wrap ${className}`.trim() }, el("table", {}, head, body));
}
