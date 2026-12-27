# analysis.recommendations

| 字段 | 值 |
| --- | --- |
| Skill 名称 | `recommendations` |
| 实现文件 | `src/finops/skills/analysis/recommendations.py` |
| 所属模块 | analysis（成本分析） |
| 只读 | 是 |
| 需外部服务 | 无 |

## 1. Skill 名称

`recommendations` —— 把分析 findings 转成可执行优化动作，每条动作必须引用 `evidence_ref`。

## 2. 功能说明

- 做什么：按 `kind` 映射动作模板（`idle`/`anomaly`/`tag_coverage`/`knowledge`），按标题去重，输出标题、影响、投入与依据。
- 边界：不计算节省金额；不生成新证据；输入 `findings` 必须来自本 run 中已成功的 Skill 结果。
- 数据口径：`impact` 优先使用 `impact_hint`，否则用模板默认描述。

## 3. 使用场景

| 场景 | 典型提问 | 是否首选 |
| --- | --- | --- |
| 降本动作 | 「怎么优化 11 月的成本？」 | 是（在分析类 Skill 之后） |
| 标签治理 | 「如何减少未分配成本？」 | 是（需先有 `allocate_cost` 结果） |

## 4. 输入参数

| 参数 | 类型 | 必填 | 默认 | 约束 | 说明 |
| --- | --- | --- | --- | --- | --- |
| `period` | string | 是 | - | `YYYY-MM` | 账期 |
| `findings[].kind` | string | 是 | - | 非空 | `idle`/`anomaly`/`tag_coverage`/`knowledge` 或 8 条优化规则编码 |
| `findings[].summary` | string | 是 | - | 非空 | 发现描述 |
| `findings[].evidence_ref` | string | 是 | - | 非空 | 如 `idle_detection:i-2zeecs0002` |
| `findings[].impact_hint` | string? | 否 | `null` | - | 自定义影响描述 |
| `findings[].impact_amount` | string? | 否 | `null` | 两位小数字符串 | 影响金额（来自 Skill 输出） |
| `findings[].risk_level` | string? | 否 | `null` | `high`/`mid`/`low` | 风险等级 |
| `findings[].doc_id` | string? | 否 | `null` | - | 知识库引用 doc_id |

`findings` 由 `reflect()` 从 `RunMemory` 生成，**不接受 LLM 自行编造的入参**（`planner._EXECUTION_DEPENDENT_SKILLS`）。

## 5. 输出结果

```json
{
  "period": "2026-11",
  "actions": [
    {"title": "释放或降配闲置资源", "impact": "节省该资源持续产生的费用", "effort": "低", "evidence_ref": "idle_detection:i-2zeecs0002", "risk_level": "mid", "doc_id": "a1b2c3d4e5f60718", "impact_amount": "80.00"}
  ]
}
```

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `title` | string | 动作标题（同 kind 去重） |
| `impact` | string | 影响描述，不含未经验证的金额 |
| `effort` | string | 投入：低/中/高 |
| `evidence_ref` | string | 回溯到产生该结论的 Skill 或知识切片 |
| `risk_level` | string? | 风险等级（命中优化规则时透传） |
| `doc_id` | string? | 知识库引用 doc_id（命中优化规则时透传） |
| `impact_amount` | string? | 影响金额，两位小数字符串（透传） |

错误码：参数校验失败返回 `INVALID_INPUT`（由执行器统一处理）。

## 6. 调用规则

- 前置依赖：至少一个产出 findings 的 Skill（`idle_detection`、`detect_anomaly`、`allocate_cost`）。
- 不可并行：必须在本 run 的 observe 阶段之后由 `reflect()` 追加。
- 幂等与去重：同标题动作只保留第一条。
- 规划约束：LLM 规划结果中被强制过滤，禁止出现在首轮 plan 中。
- 超时与重试：20s 超时，失败重试 1 次。

## 7. 注意事项

- `evidence_ref` 必须能在报告「数据依据」或「参考资料」中找到对应项，否则视为无效建议。
- 不得输出「预计节省 XX 元」这类未经计费模型验证的数字。
- 新增 `kind` 需同步 `_KIND_RULES` 与本文档。
