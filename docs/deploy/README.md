# 部署总览

> 本文是部署入口：形态选择、环境变量、数据初始化、健康检查与排障。
> 各形态的实测细节：[Docker / compose](docker.md) · [Kubernetes](kubernetes.md) · [ECS 公网 Nginx + HTTPS](ecs.md) · [deploy/k8s/README.md](../../deploy/k8s/README.md)

## 1. 部署形态选择

| 形态 | 适用场景 | 命令 | 访问 |
| --- | --- | --- | --- |
| 本地源码（uvicorn） | 开发调试、验证新功能 | `make install && make seed && make dev` | <http://127.0.0.1:8000/> |
| Docker 单容器 | 快速体验（不依赖 Milvus） | `docker run ... finops-agent:0.1.2`（见 docker.md §3） | `:8000` |
| docker compose 全栈 | 完整体验（RAG + Agent） | `docker compose up -d --build` | `:8000`（可被 `API_HOST_PORT` 覆盖） |
| Kubernetes | 本地集群演示（docker-desktop/kind） | `kubectl apply -k deploy/k8s`（见 kubernetes.md） | `port-forward svc/finops-api` |
| ECS 公网（Nginx + HTTPS） | 公网展示（含 Milvus WebUI / Attu 中文管理台） | 见 [ecs.md](ecs.md) | `https://ai.wuluyang.top/`、`https://attu.wuluyang.top/` |

前后端同源：看板静态文件由 FastAPI 托管，**无需**单独部署 Nginx 或 Node 构建。唯一可选外部依赖是 Milvus（RAG 需要；不可用时接口返回 `MILVUS_UNAVAILABLE` 并如实披露）。

## 2. 环境变量

全部经环境变量 / `.env` 注入（模板见 [`.env.example`](../../.env.example)），Docker、K8s、本地三种形态变量名一致。

| 变量 | 默认 | 说明 | 必填 |
| --- | --- | --- | --- |
| `ALIBABA_CLOUD_ACCESS_KEY_ID` | — | 只读 RAM 子账号 AK（账单/资源同步、云上标签修复） | 真实数据时必填 |
| `ALIBABA_CLOUD_ACCESS_KEY_SECRET` | — | 对应 SK | 同上 |
| `ALIBABA_CLOUD_REGION_ID` | `cn-hangzhou` | 地域 | 否 |
| `ALIBABA_CLOUD_SITE` | `china` | 站定（国内/国际） | 否 |
| `LLM_PROVIDER` | `dashscope` | 对话提供商：`dashscope`（阿里云百炼）/ `deepseek`（DeepSeek 国内版） | 否 |
| `DASHSCOPE_API_KEY` | — | 百炼 Key：对话（provider=dashscope 时）+ Embedding；缺失时启发式规划 + Hash 向量 | 否 |
| `DEEPSEEK_API_KEY` | — | DeepSeek 国内版 Key（provider=deepseek 时生效，不回退百炼 Key） | 否 |
| `DEEPSEEK_BASE_URL` / `DEEPSEEK_MODEL` | `https://api.deepseek.com/v1` / `deepseek-chat` | DeepSeek 端点与模型 | 否 |
| `LLM_MODEL` | `qwen-plus` | 百炼对话模型（provider=dashscope 时生效） | 否 |
| `EMBEDDING_MODEL` / `EMBEDDING_DIM` | `text-embedding-v3` / `1024` | 向量模型与维度（需与已建索引一致） | 否 |
| `SQLITE_PATH` | `data/sqlite/finops.db` | 结构化库路径（容器内 `/data/sqlite/finops.db`） | 否 |
| `MILVUS_HOST` / `MILVUS_PORT` | `127.0.0.1` / `19530` | Milvus 地址（compose 内为 `milvus`） | 否 |
| `MILVUS_COLLECTION` | `finops_knowledge` | Collection 名 | 否 |
| `API_KEY` | `change-me` | 业务接口鉴权（`X-API-Key`），`/healthz` 除外 | 建议修改 |
| `APP_ENV` / `APP_HOST` / `APP_PORT` / `LOG_LEVEL` | `dev` / `0.0.0.0` / `8000` / `INFO` | 应用运行参数 | 否 |
| `API_HOST_PORT` | `8000` | 仅 compose：宿主机映射端口 | 否 |

RAM 最小权限建议：`bss:DescribeInstanceBill`（账单）、`ecs:DescribeInstances`（资源清单）、`ecs:TagResources` / `ecs:UntagResources`（仅当允许云上标签修复）。

## 3. 数据初始化

三种路径，按需选择：

```bash
# ① 演示数据（可复现，含标签样例与新增资源时间分布）
uv run python scripts/seed_demo_data.py --days 90

# ② 真实账单（+资源），默认同步上一自然月
uv run python scripts/sync_bills.py --period 2026-11 --with-resources

# ③ 导入现成真实库文件（容器）
docker cp data/sqlite/real.db finops-agent-api-1:/data/sqlite/finops.db
docker exec -u 0 finops-agent-api-1 sh -c \
  "chown 10001:10001 /data/sqlite/finops.db && : > /data/sqlite/finops.db-wal && : > /data/sqlite/finops.db-shm"
docker restart finops-agent-api-1
```

- 演示库默认 `data/sqlite/finops.db`；真实库为 `data/sqlite/real.db`，用 `SQLITE_PATH` 切换。
- 旧库升级无需手工改表：`init_db()` 内 `ensure_schema` 幂等补列并回填。
- 导入 root 属主库文件到非 root 容器必须 `chown 10001:10001`，否则写接口报 `attempt to write a readonly database`。
- RAG 索引：Milvus 就绪后执行 `uv run python scripts/build_knowledge_base.py`（或 `POST /knowledge/reindex`）；可全量重建，幂等。

## 4. 端口与访问

| 服务 | 端口 | 说明 |
| --- | --- | --- |
| 看板 + API | `8000` | 本地 `make dev`；compose 默认映射 |
| compose 覆盖端口 | `API_HOST_PORT` | 本机 8000 被 Kuboard 占用时用 `18000`（当前容器 `finops-agent-api-1` 即 18000） |
| 源码验证实例 | `8010` | 与容器并存时用于验证源码新版（如 `SQLITE_PATH=data/sqlite/real.db`） |
| Milvus gRPC / 健康 | `19530` / `9091` | compose 与 K8s Milvus |
| OpenAPI | `/docs` | 交互式接口文档 |

看板右上角「设置」填入 `API_KEY` 后其余页面才能取数；`curl` 调用业务接口需带 `X-API-Key`。

### 公网 ECS 站点（`wuluyang.top` 子域名）

| 地址 | 用途 | 说明 |
| --- | --- | --- |
| <https://ai.wuluyang.top/> | FinOps Agent 看板 + SSE 对话 | 反代 ECS `127.0.0.1:8010` |
| <https://ai.wuluyang.top/milvus/> | Milvus 内置只读 WebUI | 反代 `127.0.0.1:9091/webui/`，子路径注入 `<base>` |
| <https://attu.wuluyang.top/> | Milvus 中文可视化管理台（Attu v3.0.0） | 反代 `127.0.0.1:3011`，首次访问需创建管理员 |
| <https://job.wuluyang.top/> | career-ops Web UI | 反代 `127.0.0.1:3010` |

部署、证书续期、Nginx 模板与验证命令见 [ecs.md](ecs.md)；模板位于 `deploy/ecs/nginx/`。

## 5. 健康检查与冒烟

```bash
curl http://127.0.0.1:8000/healthz                     # {"status":"ok"}（免鉴权）
curl -H "X-API-Key: change-me" http://127.0.0.1:8000/api/v1/health/deps
# {"sqlite":"ok","milvus":"ok","llm":"configured"}
curl -H "X-API-Key: change-me" "http://127.0.0.1:8000/api/v1/dashboard/overview?period=2026-11"
```

- `milvus: unavailable` → RAG 相关接口 503，可先跳过 Milvus 体验账单/分账/资源功能。
- `llm: not_configured` → Agent 走启发式规划，报告缺少 LLM 措辞但金额仍来自 Skill。

## 6. 故障排查

| 现象 | 原因 | 处置 |
| --- | --- | --- |
| 启动报端口占用（WinError 10048） | 8000 常被 Kuboard/其他容器占用 | compose 设 `API_HOST_PORT=18000`；本地 uvicorn 换 `--port 8010` |
| `readonly database` | 卷内 DB 属主为 root/文件只读 | `docker exec -u 0 <c> chown 10001:10001 /data/sqlite/finops.db` 后重启 |
| 容器 healthy 但新接口 404 | 镜像为旧版本（如 `finops-agent:0.1.2` 无 `/resources/new`） | 重新 `docker compose build api && docker compose up -d api` |
| 资源页恒为空 | 无云凭证或 RAM 缺 `ecs:DescribeInstances` | 配置 AK/SK 后 `sync_bills.py --with-resources`；查看 `sync_jobs` 失败原因 |
| 检索 503 `MILVUS_UNAVAILABLE` | Milvus 未启动/未建索引 | `docker compose up -d etcd minio milvus` → `build_knowledge_base.py` |
| 构建卡 `docker/dockerfile:1` | registry mirror 失效 | Dockerfile 已移除该指令；重试构建，或检查 Docker Desktop 代理 |
| PVC Pending（K8s） | 集群无默认 StorageClass | `kubectl -n finops get pvc` 后按 kubernetes.md §5 排查 |

## 7. 运维与数据安全

```bash
docker compose logs -f api          # 日志
docker compose down                 # 停止（保留 finops_data 卷）
docker compose down -v              # 连数据删除（丢账单/运行记录，慎用）
```

- 凭据只经环境变量/Secret 注入，不入库、不入日志；仓库不提交 `.env` 与 Secret 实值。
- 备份即备份 SQLite 文件（含 `-wal`/`-shm` 一致性）；Milvus 可随时重建，无需备份。
