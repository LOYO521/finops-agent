# Docker 部署

## 1. 产物

| 文件 | 作用 |
| --- | --- |
| `Dockerfile` | 多阶段缓存的运行镜像：python:3.12-slim + uv 安装依赖，非 root（uid 10001），内置 HEALTHCHECK |
| `.dockerignore` | 裁剪构建上下文：排除 `.venv`、`tests`、`docs`、`data/sqlite`、`.env` 等 |
| `docker-compose.yml` | `api` + `etcd` + `minio` + `milvus` 一体化栈，SQLite 落命名卷 `finops_data` |

镜像内固定：`APP_ENV=prod`、`SQLITE_PATH=/data/sqlite/finops.db`、`MILVUS_HOST=milvus`；前端静态文件由 FastAPI 同源托管，无需额外 Nginx。Milvus 相关镜像标签与本地缓存对齐（milvus v2.6.9 / etcd v3.5.25 / minio 2024-12-18）。

## 2. 构建

```bash
docker build -t finops-agent:0.1.2 .
# 或
docker compose build api
```

依赖层利用 `uv sync --frozen --no-dev --no-install-project` 先装依赖，源码变更不触发重新解析依赖。

> 若构建在本机卡在 `resolve image config for docker-image://docker/dockerfile:1`，说明 Docker Desktop 的 registry mirror 已失效；Dockerfile 已移除非必需的 `# syntax=docker/dockerfile:1` 指令，直接使用内置前端即可。

## 3. 单容器运行（不依赖 Milvus）

```bash
docker run -d --name finops-api -p 8000:8000 \
  -e API_KEY=change-me \
  -e DASHSCOPE_API_KEY="$DASHSCOPE_API_KEY" \
  -e DEEPSEEK_API_KEY="$DEEPSEEK_API_KEY" \
  -v finops_data:/data \
  finops-agent:0.1.2

docker exec finops-api python scripts/seed_demo_data.py
curl http://127.0.0.1:8000/healthz           # {"status":"ok"}
```

未配置任何 LLM Key（`DASHSCOPE_API_KEY` / `DEEPSEEK_API_KEY`）时 Agent 自动使用启发式规划；知识库检索返回 `MILVUS_UNAVAILABLE`，报告会在「数据说明」中标注。LLM 提供商由 `LLM_PROVIDER` 切换：`dashscope`（百炼，默认）或 `deepseek`（DeepSeek 国内版，Key 用 `DEEPSEEK_API_KEY`）。

## 4. 全栈运行

```bash
cp .env.example .env                          # 填 AK/SK 与 DASHSCOPE_API_KEY（可选）
docker compose up -d --build                  # 启动 api + etcd + minio + milvus
docker compose exec api python scripts/seed_demo_data.py        # 或导入真实库，见第 5 节
docker compose exec api python scripts/build_knowledge_base.py  # 需 Milvus healthy
```

访问：

- 看板 <http://127.0.0.1:8000/>（可用 `API_HOST_PORT` 覆盖宿主机端口，见下）
- OpenAPI <http://127.0.0.1:8000/docs>
- Milvus 健康 <http://127.0.0.1:9091/healthz>

> 看板右上角「设置」填写 API Key（与 compose 中 `API_KEY` 一致）后，其余页面才能取数。

**宿主机端口冲突**：compose 端口为 `"${API_HOST_PORT:-8000}:8000"`。若 8000 已被其他容器或进程占用（本机为 Kuboard），用 `$env:API_HOST_PORT=18000; docker compose up -d` 启动后访问 <http://127.0.0.1:18000/>。

## 5. 导入真实账单库（可选）

本机已用 aliyun CLI 凭证同步出真实库 `data/sqlite/real.db`。导入容器卷：

```bash
docker compose stop api
docker cp data/sqlite/real.db finops-api:/data/sqlite/finops.db
docker exec -u 0 finops-api sh -c "chown 10001:10001 /data/sqlite/finops.db && \
  : > /data/sqlite/finops.db-wal && : > /data/sqlite/finops.db-shm"
docker compose start api
```

> 必须 `chown 10001:10001` 并把 WAL/SHM 替换为零长度文件，否则非 root 容器写库报 `attempt to write a readonly database`（分账重算等写接口失败）。

## 6. 已验证事实（本机，2026-12）

- `docker compose build api` 成功产出 `finops-agent:0.1.2`；全栈 4 个容器均 `healthy`。
- 宿主机 8000 被本地 Kuboard 容器占用（`docker ps` 可见 `kuboard-v4-kuboard-1` 映射 `127.0.0.1:8000->80`），compose 无法绑定，改用 `API_HOST_PORT=18000` 验证：<http://127.0.0.1:18000/>。
- `GET /api/v1/health/deps` 返回 `{sqlite: ok, milvus: ok, llm: configured}`。
- 导入真实库后 `GET /dashboard/overview?period=2026-11` 总成本 **18.23 元**（与 aliyun CLI 22 条明细合计一致）；标签分账同样为 18.23（100% 未分配，账单未开启分账标签）。
- **RAG 端到端已验证**：`build_knowledge_base.py` 建索引成功，`POST /knowledge/search` 命中 2 条（score 0.52–0.64）。
- **Agent 分析已验证**：`POST /analysis/runs` 使用 LLM 规划，6/6 工具调用成功，报告含 2 条引用，金额与库内一致。
- 分账写库曾因卷内 DB 属主为 root 报 `readonly database`，按第 5 节修复后恢复。
- 0.1.2 新增「成本中心」页（`#/cost-centers`）与 `/api/v1/tags/cost-centers`：演示库 3126 下 FDE/CRM 两个 AppCode，FDE 涉及 ECS+百炼（当天/当月）；真实库因账单未开启分账标签全部归入未分配。

## 7. 运维

```bash
docker compose logs -f api
docker compose exec api python -c "import sqlite3;print(sqlite3.connect('/data/sqlite/finops.db').execute('select count(*) from bills').fetchone())"
docker compose down            # 保留卷
docker compose down -v         # 连数据一起删除（会丢账单与运行记录）
```
