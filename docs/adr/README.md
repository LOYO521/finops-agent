# 架构决策记录（ADR）

记录本项目里**改了会疼**的那些决定。格式参考 Michael Nygard 的 ADR 模板：
`Context / Decision / Consequences`。

| 编号 | 标题 | 状态 |
|---|---|---|
| [0001](0001-ddd-hexagonal.md) | DDD 六边形架构与依赖方向 | 已采纳 |
| [0002](0002-amount-traceability.md) | 金额必须可追溯：LLM 不碰数字 | 已采纳 |
| [0003](0003-graph-whitelist-and-degrade.md) | 图谱查询走白名单模板 + 失败自动降级 | 已采纳 |
| [0004](0004-three-way-rrf.md) | 三路召回 + RRF 融合（向量 / BM25 / 图谱） | 已采纳 |
| [0005](0005-zero-build-frontend.md) | 前端零构建（原生 ES Modules + 手写 SVG） | 已采纳 |
| [0006](0006-llm-fact-pinning.md) | LLM 只做规划与措辞，事实参数由代码钉死 | 已采纳 |
| [0007](0007-llm-fallback-guards.md) | L2 评测驱动的 LLM 层不确定性兜底（跳过工具调用 / 漏选 skill） | 已采纳 |

## 什么时候该写一条 ADR

- 选型（库、协议、存储）且有明显备选方案
- 定了一条**约束**（「不许」「必须」），违反它会出事
- 事后想改成本很高的决定
