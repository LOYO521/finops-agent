# ADR 0001：DDD 六边形架构与依赖方向

- 状态：已采纳
- 日期：2026-12

## 背景

FinOps 的系统边界很碎：账单接口、资源同步、标签分账、RAG、图谱、Agent 编排、前端看板。
初期很容易把 SQL、阿里云 SDK 调用、业务规则混在 service 里，结果是：

- 改一个 SQL 就牵连业务逻辑
- 单元测试必须起数据库
- 换存储（SQLite → MySQL，向量库 Milvus → 别的）要动业务代码

## 决策

采用 **DDD 六边形（Ports & Adapters）**，依赖方向严格向内：

```
api/  →  application/  →  domain/  ←  infrastructure/
```

| 层 | 职责 | 禁则 |
|---|---|---|
| `api/v1/` | FastAPI 路由、出入参 Pydantic | 不写业务逻辑，不碰 SQL |
| `application/` | 用例编排（Service），调用 domain + 端口 | 不直接 import 具体 adapter |
| `domain/` | 领域模型 + **ports（协议）**，纯 Python | 不依赖 FastAPI/SQLAlchemy/阿里云 SDK |
| `infrastructure/` | adapter：SQLite repo、阿里云客户端、Neo4j gateway | 只被 application 通过端口调用 |

**关键点**：`domain/` 里定义的是「接口」（例如 `domain/graph/ports.py`），
`infrastructure/` 提供实现（`neo4j_gateway.py`）；换实现只改 `composition/container.py` 的装配。

## 后果

✅ 优点
- domain 可以纯 Python 单元测试（当前 46 个测试都是这么跑的，不需要 DB）
- RAG、图谱、账单三块可以并行演进，互不踩脚
- 换 Milvus/Neo4j 只影响 adapter 层

⚠️ 代价
- 文件数量明显多（`api` / `application` / `domain` / `infrastructure` 四层各一堆小文件）
- 「一件事要改 4 个地方」的仪式感；小改动也要走完分层

## 复盘的边界

不把所有代码都塞进 DDD。像 `rag/`（检索链路）、`skills/`（工具集）这类**算法/工具**模块
保持扁平结构，因为它们的领域模型就是流水线本身，强行分四层只会增加噪声。
