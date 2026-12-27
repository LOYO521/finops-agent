# 验收清单与验证记录

> 原则：只记录**实际执行过**的验证；未执行项明确标注「未验证」及原因，不以设计代替证据。
> 本轮新增：本地 `aliyun` CLI 真实账单接入、Milvus 端到端 RAG、compose 全栈、docker-desktop Kubernetes 实机部署。

## 1. 代码质量门禁

| 项 | 命令 | 结果 |
| --- | --- | --- |
| 静态检查 | `ruff check src tests scripts` | 通过（0 error） |
| 单元/集成测试 | `pytest -q` | **55 passed**，覆盖率 **84%** |
| 关键回归 | `pytest tests/unit/test_agent_planner.py tests/unit/test_idle_rules.py tests/unit/test_aliyun_client.py` | 通过（pin_steps / recommendations 过滤 / 资源类型大小写 / 账单 Tag 解析） |

## 2. 真实数据同步（本地 aliyun CLI）

| 项 | 验证方式 | 结果 |
| --- | --- | --- |
| CLI 凭证 | `aliyun configure list` | `default` profile（AK 模式，cn-hangzhou）有效；`aliyun-tag` profile 为过期 AK |
| 账单同步 | `scripts/sync_bills.py --period 2026-08..2026-12`（`SQLITE_PATH=data/sqlite/real.db`） | 5 个账期写入成功 |
| 交叉核对 | CLI `DescribeInstanceBill` vs SQLite | 2026-11：CLI 22 条合计 18.23 元 = 库内按（日期,产品,实例）聚合 20 行合计 18.23 元；2026-09/10：CLI 2 条合计 0 元 = 库内 3 行合计 0 元（含 0 元计费项） |
| 真实金额 | SQLite 聚合 | 2026-08/09/10 = 0 元；**2026-11 = 18.23 元**；**2026-12 = 128.91 元**（ecs 99.00 + lingma 29.90 + agentteams 17.58 + …） |
| 资源同步 | `--with-resources`（ECS DescribeInstances） | **失败**：RAM 子账号缺 `ecs:DescribeInstances`（403 ImplicitDeny），`sync_jobs` 记录失败原因，资源表 0 行 |
| 幂等 | 重复同步同一账期 | 唯一键 upsert，金额不重复累计 |

## 3. 应用启动与接口（真实账单库）

| 项 | 验证方式 | 结果 |
| --- | --- | --- |
| 应用启动 | `uvicorn`（`SQLITE_PATH=data/sqlite/real.db`） | 成功，`/healthz` 200 |
| 鉴权 | 无 `X-API-Key` 调用业务接口 | 401 `UNAUTHORIZED` |
| 看板总览 | `GET /dashboard/overview?period=2026-11` | 200，`synced=true`，`total_cost=18.23 元`，`top_products` 含 agentteams 96.43% |
| 分账 | `GET /tags/allocation?period=2026-11&tag_key=department` | 200，`total=18.23`，`unallocated=18.23`（真实账单未开启分账标签，100% 未分配） |
| 资源 | `GET /resources` | 200，`total=0`（与 RAM 权限限制一致） |
| Skills 清单 | `GET /skills` | 200，8 个 Skill |
| 依赖健康 | `GET /health/deps`（带 Key） | `{"sqlite":"ok","milvus":"ok","llm":"configured"}` |

## 4. Agent 行为（真实数据，3 次运行）

| 项 | 预期 | 结果 |
| --- | --- | --- |
| 本机运行 | `POST /analysis/runs`（real.db） | done，6 次工具调用全部成功、0 警告、2 条引用 |
| K8s 运行 | 同上（Pod 内 Milvus） | done，6/6 成功、2 条引用，报告总成本 18.23 元 |
| compose 运行 | 同上（Docker 全栈） | done，6/6 成功、2 条引用，报告总成本 18.23 元 |
| 规划参数 | 账期/维度不被 LLM 改写 | evidence：`summarize_cost{period:2026-11}`、`detect_anomaly{dimension:product}`、`allocate_cost{tag_key:department}` |
| 报告口径 | 金额只来自 Skill | 报告 18.23 / 17.58(96.43%) / 100% 未分配 与接口返回逐项一致 |
| 降级披露 | Milvus 不可用时写警告 | 单测 `test_runtime_reports_tool_failure_without_inventing_numbers`（注入不可用）通过 |

## 5. RAG（Milvus 端到端）

| 项 | 验证方式 | 结果 |
| --- | --- | --- |
| 向量库 | `docker compose up -d etcd minio milvus`（本地镜像 milvus v2.6.9 / etcd 3.5.25 / minio 2024-12-18） | 三容器 healthy，`/healthz:9091` 正常 |
| 建索引 | `scripts/build_knowledge_base.py` | 1 个文件 6 个切片写入集合 `finops_knowledge`（DashScope text-embedding-v3） |
| 检索 | `POST /knowledge/search`（宿主机 / K8s / compose） | 均返回 2 条命中：`常见成本优化手段` score 0.643、`标签规范` score 0.520（不同运行 0.619–0.716） |
| Agent 引用 | 分析报告「参考资料」 | 2 条引用来自 `finops-basics.md`，与检索结果一致 |
| 切片幂等 | 单测（sha1 chunk_id） | 通过 |
| SAG2 可选引擎 | 单测 `tests/unit/test_sag2.py`（12 项：三路 RRF、hybrid 降级、sag2-only 元数据/过滤/失败传播、CLI 参数与 JSON 解析、ensure_ready 自动 add/config、Windows .cmd 包装、网关错误映射）+ 本机 CLI 验证 | 全量 658 passed；本机已安装 `@zleap-ai/sag@1.0.3`，`sag check` 正常；未做真实语料的 Milvus vs SAG2 召回对比评测，默认仍为 `RAG_ENGINE=milvus` |

## 6. Docker（compose 全栈）

| 项 | 验证方式 | 结果 |
| --- | --- | --- |
| 镜像 | `docker build -t finops-agent:0.1.2 .` | 成功（依赖层缓存命中） |
| 全栈 | `docker compose up -d`（api+etcd+minio+milvus） | 4 个容器 Up，api `health=healthy` |
| 端口 | `API_HOST_PORT` 覆盖 | 本机 8000 被本地 Kuboard 容器（`kuboard-v4-kuboard-1`，`127.0.0.1:8000->80`）占用，compose 无法绑定 0.0.0.0:8000，改用 18000 验证；默认仍为 8000 |
| 真实数据 | `docker cp real.db` + `chown 10001` 后重启 | `synced=true`、`total=18.23`、分账 18.23、检索 2 条命中、分析 6/6 成功 |
| 成本中心拆分 | `GET /tags/cost-centers?period=2026-12`（0.1.2） | 真实库：128.91 全部归入未分配（账单无分账标签）；演示库：3126→FDE（ECS+百炼）/CRM 层级正确 |
| 历史账期默认日 | `GET /tags/cost-centers?period=2026-11`（不传 day，compose 与 K8s） | 自动退到账期最后一天 `2026-11-30`，返回 18.23 且全部未分配；集成测试覆盖 |
| 备注 | 首次导入 root 属主 DB 会 `readonly database` | 已记录修复：`docker exec -u 0 api chown 10001:10001 /data/sqlite/finops.db` |

## 7. Kubernetes（docker-desktop 单节点，实机）

| 项 | 验证方式 | 结果 |
| --- | --- | --- |
| 集群 | `kubectl config current-context` | `docker-desktop`，节点 Ready（v1.34.1） |
| 部署 | `kubectl apply -k deploy/k8s` + `kubectl apply -f 50-milvus-standalone.yaml` | namespace/configmap/pvc/deployment/service 创建成功 |
| Pod | `kubectl -n finops get pods` | `finops-api`、`etcd`、`minio`、`milvus` 全部 1/1 Running |
| 镜像 | Pod 实际镜像 | `finops-agent:0.1.2`，非 root uid 10001，PVC 挂载 `/data` |
| 探针 | readiness/liveness | `/healthz` 通过，rollout 成功 |
| 数据 | 将 real.db 导入 PVC 后重启 | `synced=true`，`total=18.23` |
| 访问 | `kubectl port-forward svc/finops-api 8012:80` | `/healthz` 200；`/health/deps` milvus ok；看板 18.23；检索 2 条命中；分析 6/6 成功 |
| 成本中心 | Pod 内 `GET /tags/cost-centers`（0.1.2） | 返回 200，真实库 128.91 进入未分配桶 |
| 持久化 | Docker Desktop 重启后 | Pod 自动恢复，PVC 数据保留（finops.db 90KB，含分账结果） |

## 8. 前端看板

| 项 | 验证方式 | 结果 |
| --- | --- | --- |
| 五个页面渲染 | Playwright 访问 `#/`、`#/bills`、`#/allocation`、`#/analysis`、`#/knowledge` | 全部标题正确，无 error_state |
| 控制台 | 捕获 console error | 0 条 |
| 图表 | 折线/柱状/环形图截图 | 正常渲染（SVG） |
| 真实数据 | 本轮通过 API 验证（compose/K8s） | 看板与分账页数据源为真实账单库；浏览器验证基于此前演示库 |
| 成本中心页 | Playwright 访问 `#/cost-centers`（8010 演示 / 18000 compose / 8012 K8s） | 演示库 3126→FDE（ECS/百炼）层级正确；真实库显示未分配 128.91；三端均 0 console error |

## 9. 未验证项与边界（如实说明）

- **Milvus Helm chart**：helm 未安装，`50-milvus-values.yaml` 未实际执行；K8s 中改用 `50-milvus-standalone.yaml`（emptyDir，重启丢向量，需重建索引）。
- **kind/minikube**：未安装；本轮使用 Docker Desktop 内置 Kubernetes（单节点），未验证多节点/StorageClass 差异。
- **ECS 资源真实数据**：当前 RAM 子账号无 `ecs:DescribeInstances` 权限，资源页与闲置检测仅验证了演示数据路径。
- **云上托管**：未验证云厂商托管 K8s、Ingress/TLS、对象存储版 Milvus；单台 ECS + Docker + Nginx/HTTPS 的公网展示已验证（见 `docs/deploy/ecs.md`，含 `Milvus WebUI` 与 Attu v3.0.0 中文管理台）。
- **pymilvus 3.x**：当前 3.0.4 仍可用 ORM API，已在 `pyproject.toml` 约束 `<3.1`；升级需迁移 `MilvusClient`。

## 10. 文档

| 项 | 结果 |
| --- | --- |
| `docs/skills/_template.md` + 8 份 Skill 文档 | 已生成，七节结构统一 |
| `docs/architecture/overview.md`、`docs/deploy/{docker,kubernetes,ecs}.md`、`deploy/k8s/README.md`、`deploy/ecs/nginx/` | 已生成并按实测更新 |
| `docs/adr/` | 前端零构建、LLM 事实约束两项决策 |
| `specs/` 与实现差异 | 已在 README、`specs/008` 与本文件披露 |
