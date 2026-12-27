/** 分账规则工作区：左侧成本中心树 CRUD（≤4 级）+ 右侧规则构造器（优先级/AND-OR 条件）。 */

import { api } from "../api/client.js";
import { el, panel } from "./dom.js";
import { notice } from "./state.js";
import { dataTable } from "./table.js";

const ALLOCATION_TYPES = [
  { value: "manual", label: "手动分配", priority: "最高优先级" },
  { value: "associated", label: "关联资源分配", priority: "次优先级" },
  { value: "auto", label: "自动分配", priority: "最低优先级" },
];

const TYPE_LABELS = Object.fromEntries(ALLOCATION_TYPES.map((item) => [item.value, item.label]));

function parseList(text) {
  return String(text || "")
    .split(/[,，\s]+/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function parseTags(text) {
  const tags = {};
  for (const part of String(text || "").split(/[,，;；]/)) {
    const trimmed = part.trim();
    if (!trimmed) continue;
    const index = trimmed.indexOf("=");
    if (index <= 0) {
      tags[trimmed] = "";
    } else {
      tags[trimmed.slice(0, index).trim()] = trimmed.slice(index + 1).trim();
    }
  }
  return tags;
}

function tagsToText(tags) {
  return Object.entries(tags || {})
    .map(([key, value]) => `${key}=${value}`)
    .join(", ");
}

function conditionsSummary(conditions) {
  const parts = [];
  if (conditions?.account_ids?.length) parts.push(`账号: ${conditions.account_ids.join(", ")}`);
  if (conditions?.resource_group_ids?.length) {
    parts.push(`资源组: ${conditions.resource_group_ids.join(", ")}`);
  }
  if (conditions?.region_ids?.length) parts.push(`地域: ${conditions.region_ids.join(", ")}`);
  const tagEntries = Object.entries(conditions?.tags || {});
  if (tagEntries.length) {
    parts.push(`标签: ${tagEntries.map(([key, value]) => `${key}=${value}`).join(", ")}`);
  }
  return parts.length ? parts.join("；") : "-";
}

function typeChip(type) {
  const tone = type === "manual" ? "ok" : type === "associated" ? "warn" : "";
  return el("span", {
    className: `chip ${tone}`.trim(),
    title: ALLOCATION_TYPES.find((item) => item.value === type)?.priority || "",
    text: `${TYPE_LABELS[type] || type}（${type}）`,
  });
}

export function createRulesWorkspace({ onChange = null } = {}) {
  let centers = [];
  let tree = [];
  let rules = [];
  let editingCenter = null;
  let editingRule = null;
  let loadToken = 0;

  const centerStatus = el("span", { className: "muted small" });
  const centerFormHost = el("div");
  const treeHost = el("div");
  const ruleStatus = el("span", { className: "muted small" });
  const ruleFormHost = el("div");
  const rulesHost = el("div");

  function centerById(id) {
    return centers.find((item) => item.id === id) || null;
  }

  function descendantIds(id) {
    const result = new Set([id]);
    let changed = true;
    while (changed) {
      changed = false;
      for (const center of centers) {
        if (center.parent_id && result.has(center.parent_id) && !result.has(center.id)) {
          result.add(center.id);
          changed = true;
        }
      }
    }
    return result;
  }

  function renderTreeNodes(nodes, depth = 0) {
    return el(
      "div",
      { className: "tree" },
      nodes.map((node) => {
        const actions = el(
          "div",
          { className: "tree-actions" },
          el(
            "button",
            {
              className: "btn small",
              type: "button",
              onClick: () => {
                editingCenter = { mode: "edit", item: node };
                renderCenterForm();
              },
            },
            "编辑",
          ),
          node.level < 4
            ? el(
                "button",
                {
                  className: "btn small",
                  type: "button",
                  onClick: () => {
                    editingCenter = { mode: "create", parent_id: node.id };
                    renderCenterForm();
                  },
                },
                "加子级",
              )
            : null,
          el(
            "button",
            {
              className: "btn small",
              type: "button",
              onClick: async () => {
                if (!window.confirm(`确认删除成本中心 ${node.name}（${node.id}）？`)) return;
                try {
                  await api(`/cost-centers/${encodeURIComponent(node.id)}`, { method: "DELETE" });
                  centerStatus.textContent = `已删除成本中心 ${node.id}`;
                  if (editingCenter?.mode === "edit" && editingCenter.item.id === node.id) {
                    editingCenter = null;
                    renderCenterForm();
                  }
                  await reload();
                  onChange?.();
                } catch (error) {
                  centerStatus.textContent = `删除失败[${error?.code || "ERROR"}]：${error?.message || error}`;
                }
              },
            },
            "删除",
          ),
        );
        const metaParts = [];
        if (node.project) metaParts.push(`项目 ${node.project}`);
        if (node.department) metaParts.push(`部门 ${node.department}`);
        return el(
          "div",
          { className: "tree-node" },
          el(
            "div",
            { className: "tree-row", style: { paddingLeft: `${depth * 16}px` } },
            el("span", { className: "tree-level", text: `L${node.level}` }),
            el("strong", { text: node.name }),
            el("span", { className: "mono muted small", text: node.id }),
            node.enabled === false ? el("span", { className: "chip warn", text: "停用" }) : null,
            actions,
          ),
          metaParts.length
            ? el("div", {
                className: "muted small",
                style: { paddingLeft: `${depth * 16 + 26}px` },
                text: metaParts.join(" · "),
              })
            : null,
          node.children?.length ? renderTreeNodes(node.children, depth + 1) : null,
        );
      }),
    );
  }

  function renderTreeHost() {
    if (!tree.length) {
      treeHost.replaceChildren(
        el("div", { className: "muted small", text: "暂无成本中心，请点击右上角「新增根成本中心」创建（最多 4 级）" }),
      );
      return;
    }
    treeHost.replaceChildren(renderTreeNodes(tree, 0));
  }

  function renderCenterForm() {
    if (!editingCenter) {
      centerFormHost.replaceChildren();
      return;
    }
    const isEdit = editingCenter.mode === "edit";
    const item = isEdit
      ? editingCenter.item
      : {
          id: "",
          name: "",
          parent_id: editingCenter.parent_id || "",
          project: "",
          department: "",
          description: "",
          enabled: true,
        };
    const excluded = isEdit ? descendantIds(item.id) : new Set();
    const parentOptions = [el("option", { value: "", text: "无（根节点）" })];
    for (const center of centers) {
      if (excluded.has(center.id)) continue;
      parentOptions.push(
        el("option", {
          value: center.id,
          selected: (item.parent_id || "") === center.id,
          text: `${center.name}（${center.id} · L${center.level}）`,
        }),
      );
    }

    const idInput = el("input", {
      type: "text",
      value: item.id,
      placeholder: "如 cc-platform",
      "aria-label": "成本中心 ID",
      disabled: isEdit,
      style: { width: "150px" },
    });
    const nameInput = el("input", {
      type: "text",
      value: item.name,
      placeholder: "成本中心名称",
      "aria-label": "成本中心名称",
      style: { width: "170px" },
    });
    const parentSelect = el("select", { "aria-label": "父成本中心" }, parentOptions);
    parentSelect.value = item.parent_id || "";
    const projectInput = el("input", {
      type: "text",
      value: item.project || "",
      placeholder: "项目（用于项目维度）",
      "aria-label": "项目",
      style: { width: "150px" },
    });
    const departmentInput = el("input", {
      type: "text",
      value: item.department || "",
      placeholder: "部门（用于部门维度）",
      "aria-label": "部门",
      style: { width: "150px" },
    });
    const descInput = el("input", {
      type: "text",
      value: item.description || "",
      placeholder: "描述（可选）",
      "aria-label": "描述",
      style: { width: "180px" },
    });
    const enabledInput = el("input", { type: "checkbox", checked: item.enabled !== false });
    const enabledText = el("span", { text: "启用" });
    enabledText.addEventListener("click", () => {
      enabledInput.checked = !enabledInput.checked;
    });

    const saveBtn = el(
      "button",
      {
        className: "btn primary",
        type: "button",
        onClick: async () => {
          const id = idInput.value.trim();
          const name = nameInput.value.trim();
          if (!id || !name) {
            centerStatus.textContent = "请填写成本中心 ID 与名称";
            return;
          }
          const payload = {
            name,
            parent_id: parentSelect.value || null,
            project: projectInput.value.trim(),
            department: departmentInput.value.trim(),
            description: descInput.value.trim(),
            enabled: enabledInput.checked,
          };
          saveBtn.disabled = true;
          try {
            if (isEdit) {
              await api(`/cost-centers/${encodeURIComponent(item.id)}`, {
                method: "PUT",
                body: payload,
              });
              centerStatus.textContent = `已更新成本中心 ${item.id}`;
            } else {
              await api("/cost-centers", { method: "POST", body: { id, ...payload } });
              centerStatus.textContent = `已创建成本中心 ${id}`;
            }
            editingCenter = null;
            renderCenterForm();
            await reload();
            onChange?.();
          } catch (error) {
            centerStatus.textContent = `保存失败[${error?.code || "ERROR"}]：${error?.message || error}`;
          } finally {
            saveBtn.disabled = false;
          }
        },
      },
      "保存",
    );
    const cancelBtn = el(
      "button",
      {
        className: "btn",
        type: "button",
        onClick: () => {
          editingCenter = null;
          renderCenterForm();
        },
      },
      "取消",
    );

    centerFormHost.replaceChildren(
      el(
        "div",
        { className: "form-card" },
        el("div", { className: "subsection-title", text: isEdit ? `编辑成本中心 ${item.id}` : "新建成本中心" }),
        el(
          "div",
          { className: "toolbar" },
          el("div", { className: "field" }, el("span", { text: "ID" }), idInput),
          el("div", { className: "field" }, el("span", { text: "名称" }), nameInput),
          el("div", { className: "field" }, el("span", { text: "父节点" }), parentSelect),
          el("div", { className: "field" }, el("span", { text: "项目" }), projectInput),
          el("div", { className: "field" }, el("span", { text: "部门" }), departmentInput),
          el("div", { className: "field" }, el("span", { text: "描述" }), descInput),
          el("div", { className: "check-field" }, enabledInput, enabledText),
          saveBtn,
          cancelBtn,
        ),
      ),
    );
  }

  function renderRulesHost() {
    rulesHost.replaceChildren(
      dataTable({
        columns: [
          { key: "name", label: "规则名称" },
          {
            key: "cost_center_id",
            label: "目标成本中心",
            render: (row) => {
              const center = centerById(row.cost_center_id);
              return el("span", {
                title: row.cost_center_id,
                text: center ? `${center.name}（${row.cost_center_id}）` : row.cost_center_id,
              });
            },
          },
          { key: "allocation_type", label: "分配类型", render: (row) => typeChip(row.allocation_type) },
          {
            key: "match_mode",
            label: "匹配模式",
            render: (row) => el("span", { className: "chip", text: row.match_mode === "or" ? "OR（任一）" : "AND（全部）" }),
          },
          {
            key: "conditions",
            label: "条件（账号+资源组+地域+标签）",
            render: (row) =>
              el("span", {
                className: "cell-wrap",
                title: conditionsSummary(row.conditions),
                text: conditionsSummary(row.conditions),
              }),
          },
          { key: "priority", label: "priority", align: "num" },
          {
            key: "enabled",
            label: "状态",
            render: (row) =>
              row.enabled
                ? el("span", { className: "chip ok", text: "启用" })
                : el("span", { className: "chip", text: "停用" }),
          },
          {
            key: "actions",
            label: "操作",
            render: (row) =>
              el(
                "div",
                { className: "chip-row" },
                el(
                  "button",
                  {
                    className: "btn small",
                    type: "button",
                    onClick: () => {
                      editingRule = { mode: "edit", item: row };
                      renderRuleForm();
                    },
                  },
                  "编辑",
                ),
                el(
                  "button",
                  {
                    className: "btn small",
                    type: "button",
                    onClick: async () => {
                      if (!window.confirm(`确认删除分账规则「${row.name}」？`)) return;
                      try {
                        await api(`/allocation-rules/${encodeURIComponent(row.rule_id)}`, {
                          method: "DELETE",
                        });
                        ruleStatus.textContent = `已删除规则 ${row.name}`;
                        if (editingRule?.mode === "edit" && editingRule.item.rule_id === row.rule_id) {
                          editingRule = null;
                          renderRuleForm();
                        }
                        await reload();
                        onChange?.();
                      } catch (error) {
                        ruleStatus.textContent = `删除失败[${error?.code || "ERROR"}]：${error?.message || error}`;
                      }
                    },
                  },
                  "删除",
                ),
              ),
          },
        ],
        rows: rules,
        empty: "暂无分账规则；请先创建成本中心，再点击右上角「新建规则」",
      }),
    );
  }

  function renderRuleForm() {
    if (!editingRule) {
      ruleFormHost.replaceChildren();
      return;
    }
    if (!centers.length) {
      ruleFormHost.replaceChildren(notice("请先在左侧创建成本中心，再配置分账规则"));
      editingRule = null;
      return;
    }
    const editing = editingRule.mode === "edit" ? editingRule.item : null;
    const conditions = editing?.conditions || {
      account_ids: [],
      resource_group_ids: [],
      region_ids: [],
      tags: {},
    };
    const centerOptions = centers.map((center) =>
      el("option", {
        value: center.id,
        selected: (editing?.cost_center_id || centers[0]?.id) === center.id,
        text: `${center.name}（${center.id}）`,
      }),
    );
    const typeOptions = ALLOCATION_TYPES.map((item) =>
      el("option", {
        value: item.value,
        selected: (editing?.allocation_type || "auto") === item.value,
        text: `${item.label}（${item.value} · ${item.priority}）`,
      }),
    );
    const matchOptions = [
      el("option", { value: "and", selected: (editing?.match_mode || "and") === "and", text: "AND（全部条件都满足）" }),
      el("option", { value: "or", selected: editing?.match_mode === "or", text: "OR（任一条件满足）" }),
    ];

    const nameInput = el("input", {
      type: "text",
      value: editing?.name || "",
      placeholder: "规则名称",
      "aria-label": "规则名称",
      style: { width: "180px" },
    });
    const centerSelect = el("select", { "aria-label": "目标成本中心" }, centerOptions);
    centerSelect.value = editing?.cost_center_id || centers[0]?.id || "";
    const typeSelect = el("select", { "aria-label": "分配类型" }, typeOptions);
    typeSelect.value = editing?.allocation_type || "auto";
    const matchSelect = el("select", { "aria-label": "匹配模式" }, matchOptions);
    matchSelect.value = editing?.match_mode || "and";
    const accountsInput = el("input", {
      type: "text",
      value: (conditions.account_ids || []).join(", "),
      placeholder: "账号 ID，如 100001, 100002",
      "aria-label": "账号条件",
      style: { width: "190px" },
    });
    const groupsInput = el("input", {
      type: "text",
      value: (conditions.resource_group_ids || []).join(", "),
      placeholder: "资源组 ID，如 rg-platform",
      "aria-label": "资源组条件",
      style: { width: "190px" },
    });
    const regionsInput = el("input", {
      type: "text",
      value: (conditions.region_ids || []).join(", "),
      placeholder: "地域，如 cn-hangzhou",
      "aria-label": "地域条件",
      style: { width: "180px" },
    });
    const tagsInput = el("input", {
      type: "text",
      value: tagsToText(conditions.tags),
      placeholder: "标签 K=V，如 AppCode=FDE, BU=CD",
      "aria-label": "标签条件",
      style: { width: "240px" },
    });
    const priorityInput = el("input", {
      type: "number",
      value: String(editing?.priority ?? 0),
      min: "0",
      step: "1",
      "aria-label": "同类型优先级",
      style: { width: "100px" },
    });
    const enabledInput = el("input", { type: "checkbox", checked: editing?.enabled !== false });
    const enabledText = el("span", { text: "启用" });
    enabledText.addEventListener("click", () => {
      enabledInput.checked = !enabledInput.checked;
    });

    const saveBtn = el(
      "button",
      {
        className: "btn primary",
        type: "button",
        onClick: async () => {
          const name = nameInput.value.trim();
          if (!name) {
            ruleStatus.textContent = "请填写规则名称";
            return;
          }
          if (!centerSelect.value) {
            ruleStatus.textContent = "请选择目标成本中心";
            return;
          }
          const priorityText = priorityInput.value.trim();
          const priority = priorityText === "" ? 0 : Number.parseInt(priorityText, 10);
          if (Number.isNaN(priority)) {
            ruleStatus.textContent = "优先级须为整数";
            return;
          }
          const payload = {
            name,
            cost_center_id: centerSelect.value,
            allocation_type: typeSelect.value,
            match_mode: matchSelect.value,
            conditions: {
              account_ids: parseList(accountsInput.value),
              resource_group_ids: parseList(groupsInput.value),
              region_ids: parseList(regionsInput.value),
              tags: parseTags(tagsInput.value),
            },
            priority,
            enabled: enabledInput.checked,
          };
          saveBtn.disabled = true;
          try {
            if (editing) {
              await api(`/allocation-rules/${encodeURIComponent(editing.rule_id)}`, {
                method: "PUT",
                body: payload,
              });
              ruleStatus.textContent = `已更新规则 ${name}`;
            } else {
              await api("/allocation-rules", { method: "POST", body: payload });
              ruleStatus.textContent = `已创建规则 ${name}`;
            }
            editingRule = null;
            renderRuleForm();
            await reload();
            onChange?.();
          } catch (error) {
            ruleStatus.textContent = `保存失败[${error?.code || "ERROR"}]：${error?.message || error}`;
          } finally {
            saveBtn.disabled = false;
          }
        },
      },
      "保存规则",
    );
    const cancelBtn = el(
      "button",
      {
        className: "btn",
        type: "button",
        onClick: () => {
          editingRule = null;
          renderRuleForm();
        },
      },
      "取消",
    );

    ruleFormHost.replaceChildren(
      el(
        "div",
        { className: "form-card" },
        el("div", { className: "subsection-title", text: editing ? `编辑规则 ${editing.name}` : "新建分账规则" }),
        el(
          "div",
          { className: "toolbar" },
          el("div", { className: "field" }, el("span", { text: "规则名称" }), nameInput),
          el("div", { className: "field" }, el("span", { text: "目标成本中心" }), centerSelect),
          el("div", { className: "field" }, el("span", { text: "分配类型" }), typeSelect),
          el("div", { className: "field" }, el("span", { text: "匹配模式" }), matchSelect),
        ),
        el(
          "div",
          { className: "toolbar" },
          el("div", { className: "field" }, el("span", { text: "账号（逗号分隔）" }), accountsInput),
          el("div", { className: "field" }, el("span", { text: "资源组（逗号分隔）" }), groupsInput),
          el("div", { className: "field" }, el("span", { text: "地域（逗号分隔）" }), regionsInput),
          el("div", { className: "field" }, el("span", { text: "标签（K=V，逗号分隔）" }), tagsInput),
          el("div", { className: "field" }, el("span", { text: "同类型 priority" }), priorityInput),
          el("div", { className: "check-field" }, enabledInput, enabledText),
          saveBtn,
          cancelBtn,
        ),
      ),
    );
  }

  async function reload() {
    const token = ++loadToken;
    try {
      const [centerData, ruleData] = await Promise.all([
        api("/cost-centers"),
        api("/allocation-rules"),
      ]);
      if (token !== loadToken) return;
      centers = centerData.items || [];
      tree = centerData.tree || [];
      rules = ruleData.items || [];
      renderCenterForm();
      renderTreeHost();
      renderRuleForm();
      renderRulesHost();
      centerStatus.textContent = `共 ${centers.length} 个成本中心（≤4 级）`;
      ruleStatus.textContent = `共 ${rules.length} 条规则 · 按优先级排序`;
    } catch (error) {
      centerStatus.textContent = `加载失败[${error?.code || "ERROR"}]：${error?.message || error}`;
      ruleStatus.textContent = "";
      treeHost.replaceChildren(el("div", { className: "muted small", text: centerStatus.textContent }));
      rulesHost.replaceChildren(el("div", { className: "muted small", text: centerStatus.textContent }));
    }
  }

  const newRootBtn = el(
    "button",
    {
      className: "btn small",
      type: "button",
      onClick: () => {
        editingCenter = { mode: "create", parent_id: null };
        renderCenterForm();
      },
    },
    "新增根成本中心",
  );
  const newRuleBtn = el(
    "button",
    {
      className: "btn small",
      type: "button",
      onClick: () => {
        if (!centers.length) {
          ruleStatus.textContent = "请先在左侧创建成本中心";
          return;
        }
        editingRule = { mode: "create" };
        renderRuleForm();
      },
    },
    "新建规则",
  );

  const centerPanel = panel(
    "成本中心树（≤4 级）",
    { actions: el("div", { className: "toolbar" }, centerStatus, newRootBtn) },
    centerFormHost,
    treeHost,
  );
  const rulePanel = panel(
    "分账规则构造器",
    { actions: el("div", { className: "toolbar" }, ruleStatus, newRuleBtn) },
    notice(
      "优先级（固定，不可被 priority 越过）：手动分配（manual） > 关联资源分配（associated） > 自动分配（auto）；" +
        "同类型按 priority 降序、rule_id 升序。条件 AND/OR 支持账号 + 资源组 + 地域 + 标签。",
    ),
    ruleFormHost,
    rulesHost,
  );

  const node = el("div", { className: "grid split" }, centerPanel, rulePanel);

  return {
    node,
    reload,
    getCenters: () => centers,
  };
}
