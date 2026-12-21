/**
 * 知识图谱页：把「资源 → 产品 → 账期」的多跳关系画成手写 SVG，
 * 并提供成本中心分账、未打标资源、资源标签链三块明细。
 *
 * 数据来自 /api/v1/graph/*（Neo4j，白名单 Cypher 模板），不暴露 DB 细节。
 * 零构建：只依赖 dom.js / kpi.js / table.js / state.js。
 */

import { api, fmtMoney } from "../api/client.js";
import { el, panel, svgEl } from "../components/dom.js";
import { kpiCard } from "../components/kpi.js";
import { emptyState, errorState, loadingState } from "../components/state.js";
import { dataTable } from "../components/table.js";

export const meta = {
  title: "知识图谱",
  subtitle: "Neo4j 里的多跳归属链：资源 → 产品 → 账期 → 成本中心，配向量/BM25 之外的第三路检索",
};

const GRAPH_HEALTH = "/graph/health";
const GRAPH_ALLOCATION = "/graph/allocation";
const GRAPH_UNTAGGED = "/graph/untagged";
const GRAPH_TAGS = (id) => `/graph/resources/${encodeURIComponent(id)}/tags`;
const GRAPH_CHAIN = (id) => `/graph/resources/${encodeURIComponent(id)}/chain`;

const DEFAULT_RESOURCE_ID = "i-2vcerzwurqu57v0dunic";

/* ---------------- 小工具 ---------------- */

function shortId(id, keep = 18) {
  const text = String(id ?? "");
  if (text.length <= keep * 2 + 1) return text;
  return `${text.slice(0, keep)}…${text.slice(-8)}`;
}

function svgText(x, y, text, { anchor = "start", cls = "", size = 11 } = {}) {
  const node = svgEl("text", {
    x,
    y,
    "text-anchor": anchor,
    "font-size": size,
    fill: "currentColor",
  });
  if (cls) node.setAttribute("class", cls);
  node.textContent = text;
  return node;
}

/* ---------------- 画像：资源 → 产品 → 账期 ---------------- */

/**
 * 画一条归属链，横向四段：Resource → Product → Period → CostCenter。
 * 用曲线做「边」，节点用圆角矩形，边标签压在路径中点上。
 * CostCenter 可能有多个（AppCode / CostCenter 两个标签各分一次账），
 * 此时在第四列纵向堆叠，边从 Period 分叉出去。
 */
function chainDiagram(chain) {
  const row = chain?.[0];
  if (!row) return emptyState("该资源在图谱里没有归属链");

  const centers = (row.cost_centers || []).filter((c) => c && c.cost_center);
  const maxNodes = Math.max(1, centers.length);

  const width = 1180;
  const boxH = 74;
  const top = 78;
  const rowGap = 18;
  const height = top + boxH + (maxNodes - 1) * (boxH + rowGap) + 70;

  const svg = svgEl("svg", {
    viewBox: `0 0 ${width} ${height}`,
    role: "img",
    "aria-label": "资源到产品到账期到成本中心的归属链",
    style: { width: "100%", height: "auto", display: "block", color: "var(--text)" },
  });

  const boxW = 200;
  const colX = [40, 320, 600, 880];

  // 前三列基准节点
  const baseCols = [
    { label: "Resource", title: shortId(row.resource, 14), sub: "资源实例" },
    { label: "Product", title: row.product || "-", sub: "产品线" },
    { label: "Period", title: row.period || "-", sub: "账期 + 金额" },
  ];

  const boxes = [];
  baseCols.forEach((col, index) => {
    const x = colX[index];
    boxes.push({
      ...col,
      x,
      y: top,
      w: boxW,
      h: boxH,
      cx: x + boxW / 2,
      cy: top + boxH / 2,
      emphasis: index === 0,
    });
  });

  // 第四列：成本中心，多个则纵向堆叠
  const centerBoxes = [];
  if (centers.length) {
    centers.forEach((center, index) => {
      const x = colX[3];
      const y = top + index * (boxH + rowGap);
      centerBoxes.push({
        x,
        y,
        w: boxW,
        h: boxH,
        cx: x + boxW / 2,
        cy: y + boxH / 2,
        label: "CostCenter",
        title: String(center.cost_center ?? "-"),
        sub: `¥${fmtMoney(center.cost)} · ${center.tag_key}=${center.tag_value}`,
        emphasis: false,
      });
    });
  } else {
    const x = colX[3];
    centerBoxes.push({
      x,
      y: top,
      w: boxW,
      h: boxH,
      cx: x + boxW / 2,
      cy: top + boxH / 2,
      label: "CostCenter",
      title: "未分账",
      sub: "该资源没有 ALLOCATED_TO 边",
      emphasis: false,
    });
  }

  // 画矩形
  [...boxes, ...centerBoxes].forEach((box) => {
    svg.appendChild(
      svgEl("rect", {
        x: box.x,
        y: box.y,
        width: box.w,
        height: box.h,
        rx: 12,
        fill: box.emphasis ? "var(--accent-soft)" : "#fff",
        stroke: box.emphasis ? "var(--accent)" : "var(--border)",
        "stroke-width": 1.5,
      }),
    );
  });

  // 边：前三段是单线，第三段（Period → CostCenter）按 centers 数量分叉
  const drawEdge = (fromBox, toBox, label, { dashed = false } = {}) => {
    const startX = fromBox.x + fromBox.w;
    const startY = fromBox.cy;
    const endX = toBox.x;
    const endY = toBox.cy;
    const bend = Math.max(40, (endX - startX) / 3);

    svg.appendChild(
      svgEl("path", {
        d: `M ${startX} ${startY} C ${startX + bend} ${startY}, ${endX - bend} ${endY}, ${endX} ${endY}`,
        fill: "none",
        stroke: "var(--accent)",
        "stroke-width": 1.5,
        "stroke-dasharray": dashed ? "5 4" : "0",
      }),
    );
    svg.appendChild(
      svgEl("polygon", {
        points: `${endX},${endY} ${endX - 9},${endY - 5} ${endX - 9},${endY + 5}`,
        fill: "var(--accent)",
      }),
    );
    if (label) {
      const text = svgEl("text", {
        x: (startX + endX) / 2,
        y: (startY + endY) / 2 - 12,
        "text-anchor": "middle",
        "font-size": 11,
        fill: "var(--muted)",
      });
      text.textContent = label;
      svg.appendChild(text);
    }
  };

  drawEdge(boxes[0], boxes[1], "INSTANCE_OF");
  drawEdge(boxes[1], boxes[2], "BILLED_IN");
  drawEdge(boxes[2], centerBoxes[0], "ALLOCATED_TO", { dashed: true });
  for (let index = 1; index < centerBoxes.length; index += 1) {
    drawEdge(boxes[2], centerBoxes[index], "", { dashed: true });
  }

  // 文字最后画，避免被线压
  [...boxes, ...centerBoxes].forEach((box) => {
    const label = svgEl("text", {
      x: box.cx,
      y: box.y - 14,
      "text-anchor": "middle",
      "font-size": 10,
      fill: "var(--muted)",
    });
    label.textContent = box.label;
    svg.appendChild(label);

    const title = svgEl("text", {
      x: box.cx,
      y: box.cy + 4,
      "text-anchor": "middle",
      "font-size": 13,
      "font-weight": 600,
      fill: "var(--text)",
    });
    title.textContent = box.title;
    svg.appendChild(title);

    const sub = svgEl("text", {
      x: box.cx,
      y: box.cy + 22,
      "text-anchor": "middle",
      "font-size": 11,
      fill: "var(--muted)",
    });
    sub.textContent =
      box.label === "Period" && row.cost !== null && row.cost !== undefined
        ? `¥${fmtMoney(row.cost)}`
        : box.sub;
    svg.appendChild(sub);
  });

  return el(
    "div",
    {
      className: "graph-canvas",
      style: {
        border: "1px solid var(--border)",
        borderRadius: "12px",
        padding: "8px",
        background: "#fbfcfe",
        overflowX: "auto",
      },
    },
    svg,
  );
}

/* ---------------- 图谱规模 ---------------- */

function graphStats(health) {
  return el(
    "div",
    { className: "grid kpis" },
    kpiCard({ label: "节点", value: String(health.node_count ?? 0), unit: "个" }),
    kpiCard({ label: "关系", value: String(health.rel_count ?? 0), unit: "条" }),
    kpiCard({
      label: "图谱状态",
      value: health.ok ? "OK" : "DOWN",
    }),
  );
}

/* ---------------- 页面 ---------------- */

export async function render(view) {
  const body = el("div", { style: { display: "grid", gap: "16px" } });
  const resourceInput = el("input", {
    type: "text",
    placeholder: DEFAULT_RESOURCE_ID,
    "aria-label": "资源 ID",
    value: DEFAULT_RESOURCE_ID,
    style: { width: "300px" },
  });
  const status = el("span", { className: "muted small" });

  let loadToken = 0;

  async function load() {
    const token = ++loadToken;
    const resourceId = resourceInput.value.trim() || DEFAULT_RESOURCE_ID;
    body.replaceChildren(loadingState("正在查询 Neo4j 图谱…"));
    status.textContent = "";

    try {
      const [health, allocation, untagged] = await Promise.all([
        api(GRAPH_HEALTH),
        api(GRAPH_ALLOCATION),
        api(GRAPH_UNTAGGED, { query: { limit: 5 } }),
      ]);
      if (token !== loadToken) return;

      const sections = [];
      sections.push(graphStats(health));

      // 归属链 + 标签（两个都依赖 resourceId）
      const [chain, tags] = await Promise.all([
        api(GRAPH_CHAIN(resourceId)).catch((error) => ({ error })),
        api(GRAPH_TAGS(resourceId)).catch((error) => ({ error })),
      ]);
      if (token !== loadToken) return;

      const chainData = chain?.error ? null : chain;
      const tagsData = tags?.error ? null : tags;

      sections.push(
        panel(
          `归属链 · ${shortId(resourceId, 22)}`,
          {
            actions: el("span", {
              className: "muted small",
              text: chainData ? "Resource → Product → Period → CostCenter（3 跳）" : "查询失败",
            }),
          },
          chainData ? chainDiagram(chainData.chain) : errorState(chain.error, load),
        ),
      );

      sections.push(
        panel(
          "资源标签（1 跳）",
          {
            actions: el("span", {
              className: "muted small",
              text: tagsData ? `${tagsData.tags.length} 个标签` : "",
            }),
          },
          tagsData
            ? el(
                "div",
                { className: "chip-row" },
                tagsData.tags.length
                  ? tagsData.tags.map((tag) =>
                      el("span", { className: "chip", text: `${tag.key}=${tag.value}` }),
                    )
                  : [el("span", { className: "muted small", text: "该资源在图谱中没有标签" })],
              )
            : errorState(tags.error, load),
        ),
      );

      sections.push(
        panel(
          "成本中心分账",
          {
            actions: el("span", {
              className: "muted small",
              text: allocation.period ? `账期 ${allocation.period}` : "全部账期",
            }),
          },
          allocation.note
            ? el("div", { className: "notice", text: allocation.note })
            : null,
          dataTable({
            columns: [
              { key: "tag_key", label: "标签键" },
              {
                key: "cost_center",
                label: "成本中心",
                render: (row) => el("span", { className: "mono", text: String(row.cost_center) }),
              },
              { key: "period", label: "账期" },
              {
                key: "cost",
                label: "金额",
                align: "num",
                render: (row) => el("span", { className: "mono", text: `¥${fmtMoney(row.cost)}` }),
              },
            ],
            rows: allocation.items || [],
            empty: "图谱里没有分账边（先确认 build_graph.py 已跑过）",
          }),
          (allocation.totals || []).length
            ? el(
                "div",
                { style: { marginTop: "10px" } },
                el("div", { className: "muted small", text: "去重汇总（按成本中心+账期，取最大金额）" }),
                dataTable({
                  columns: [
                    {
                      key: "cost_center",
                      label: "成本中心",
                      render: (row) => el("span", { className: "mono", text: String(row.cost_center) }),
                    },
                    { key: "period", label: "账期" },
                    {
                      key: "cost",
                      label: "金额",
                      align: "num",
                      render: (row) => el("span", { className: "mono", text: `¥${fmtMoney(row.cost)}` }),
                    },
                  ],
                  rows: allocation.totals,
                  empty: "无汇总",
                }),
              )
            : null,
        ),
      );

      // 本体拆成两类：Resource（真实云资源，要打标）与 BillingItem（账单计费项，不打标）
      const resTotal = untagged.resources ?? untagged.total + (untagged.sample || []).length;
      const billTotal = untagged.billing_items ?? 0;
      const untaggedBody =
        untagged.total > 0
          ? el(
              "ul",
              { className: "muted small", style: { margin: 0, paddingLeft: "18px" } },
              (untagged.sample || []).map((id) =>
                el("li", { className: "mono", text: shortId(id, 26) }),
              ),
            )
          : el("p", {
              className: "muted small",
              style: { margin: 0 },
              text:
                billTotal > 0
                  ? `云资源全部已打标；另有 ${billTotal} 个账单计费项（BillingItem）不打标，属于分账粒度而非标签治理问题。`
                  : "没有未打标资源。",
            });

      sections.push(
        panel(
          "未打标资源",
          {
            actions: el("span", {
              className: "muted small",
              text:
                billTotal > 0
                  ? `${untagged.total} / ${resTotal} 个资源无任何标签（另有 ${billTotal} 个计费项）`
                  : `${untagged.total} / ${resTotal} 个资源无任何标签`,
            }),
          },
          untaggedBody,
        ),
      );

      body.replaceChildren(...sections);
      status.textContent = `节点 ${health.node_count} · 关系 ${health.rel_count}`;
    } catch (error) {
      if (token !== loadToken) return;
      body.replaceChildren(errorState(error, load));
      status.textContent = "";
    }
  }

  view.append(
    panel(
      "查询条件",
      {
        actions: el("span", { className: "muted small", text: "图谱接口：/api/v1/graph/*" }),
      },
      el(
        "div",
        { className: "toolbar" },
        el("label", {}, "资源 ID", resourceInput),
        el(
          "button",
          {
            className: "btn primary",
            type: "button",
            onClick: () => load(),
          },
          "查询图谱",
        ),
        el("button", { className: "btn", type: "button", onClick: () => load() }, "刷新"),
        status,
      ),
    ),
    body,
  );

  await load();
}
