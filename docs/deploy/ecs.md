# ECS 公网部署（Nginx + HTTPS）

> 目标形态：单台阿里云 ECS（CentOS 7.9，公网 `8.137.15.247`）上以 Docker 运行 FinOps Agent，Nginx 按域名分站点并统一 HTTPS。
> Nginx 配置模板见 [`deploy/ecs/nginx/`](../../deploy/ecs/nginx/)；容器镜像与依赖同 [docker.md](docker.md)。

## 1. 站点规划（已上线）

| 域名 | 用途 | 后端 |
| --- | --- | --- |
| `ai.wuluyang.top` | FinOps Agent（FastAPI，含 SSE 流式对话）+ Milvus WebUI | Nginx 反代 `http://127.0.0.1:8010` |
| `attu.wuluyang.top` | Milvus 中文可视化管理台（Attu v3.0.0） | Docker 容器 `attu`，Nginx 反代 `http://127.0.0.1:3011` |
| `job.wuluyang.top` | career-ops Web UI（Next.js，开源 AI 求职看板）+ `/job-recommendation/` 静态岗位推荐页 | Docker 容器，Nginx 反代 `http://127.0.0.1:3010`；静态子路径指向 `/var/www/job-recommendation` |
| `en.wuluyang.top` | 英语学习站静态站（原 `/usr/share/nginx/html/ielts` 迁移） | `/var/www/en` |
| `wuluyang.top` / `www.wuluyang.top` | 个人门户导航页 | `/var/www/portal` |

- DNS：阿里云云解析免费版，全部 A 记录指向 `8.137.15.247`；安全组入方向放行 80 / 443。
- 所有站点 80 端口统一 301 跳转 HTTPS（保留 `/.well-known/acme-challenge/` 给证书续期）。

## 2. 运行时（Docker 手工栈）

ECS 上 `/opt/finops/` 为源码与数据目录，容器通过 `docker run` 启动并加入自定义网络 `finops-net`（未使用 compose，compose 会生成 `finops-xxx-1` 容器并与既有容器抢占端口）：

```bash
docker run -d --name finops-api --network finops-net --restart unless-stopped \
  --env-file /opt/finops/.env \
  -p 127.0.0.1:8010:8000 \
  -v /opt/finops/data:/data \
  finops-agent:0.1.3
```

- 其余依赖容器：`milvus`、`minio`、`etcd`（均仅绑定 `127.0.0.1`，同网络 `finops-net`）。
- Milvus 访问地址：容器网络内 `milvus:19530`（SDK gRPC）；宿主机 `127.0.0.1:19530`（SDK）与 `127.0.0.1:9091`（HTTP 指标/健康检查/WebUI），均不对公网直接开放。
- 公网展示：Milvus 内置只读 WebUI 通过 `https://ai.wuluyang.top/milvus/` 访问（Nginx 反代 `127.0.0.1:9091/webui/`，见 2.2）；中文可视化管理请用 Attu：**https://attu.wuluyang.top/**（见 2.3）。
- `/opt/finops/.env` 中 `API_HOST_PORT=127.0.0.1:8010` 仅用于与 compose 端口变量保持一致，实际端口由 `docker run -p` 决定。
- 升级代码流程：上传源码覆盖 `/opt/finops` → `docker build -t finops-agent:<版本> .` → `docker rm -f finops-api` → 按上面命令重建容器。

### 2.1 career-ops Web UI（job.wuluyang.top）

- 源码：`/opt/career-ops`（`git clone --depth 1 https://github.com/career-ops-hq/career-ops.git`，当前 `main` v1.41.0）；镜像构建文件 `deploy/ecs/career-ops/Dockerfile.web`（基于 `node:22-bookworm-slim`，仅构建 Next.js 看板，不含 Playwright Chromium/LaTeX）；AI CLI 运行时镜像由 `deploy/ecs/career-ops/Dockerfile.cli` 在 `career-ops-web:latest` 上追加 `@qwen-code/qwen-code@0.28.4`，产出 `career-ops-web:cli-qwen`（仅一层 npm 安装，约 1.5 分钟、低内存，不重跑 Next.js 构建）。
- 构建（在 `/opt/career-ops` 下）：`docker build -f Dockerfile.web -t career-ops-web:latest .`；注意 ECS 仅 2C/1.7G，Next/Turbopack 构建会吃满内存和 swap（本次约 11 分钟，期间云助手偶发 Aborted、milvus 被 OOM 重启、`finops-api` 健康检查失败），建议低峰执行，构建后检查并重启异常容器。
- 追加 AI CLI 层（在 `/opt/career-ops-deploy` 下放 `Dockerfile.cli`）：`docker build -f Dockerfile.cli -t career-ops-web:cli-qwen .`；旧的无 CLI 镜像保留标签 `career-ops-web:pre-cli-20261218` 可回滚。
- AI CLI 配置：宿主机 `/opt/career-ops-qwen/settings.json`（目录 `chmod 700`、文件 `chmod 600`，挂载为容器内 `/root/.qwen`）：
  - `security.auth.selectedType=openai`；`model.name=deepseek-v4-pro`；`modelProviders.openai` 注册 DeepSeek（`baseUrl=https://api.deepseek.com/v1`、`envKey=DEEPSEEK_API_KEY`，可另加 `deepseek-flash`）；`env.DEEPSEEK_API_KEY` 复用 `/opt/finops/.env` 中的 Key，按需注入、不写入镜像。
  - `tools.approvalMode=yolo`：`qwen -p` 无头模式默认不开放写文件/执行命令工具（会拒绝读写 cv/report），只能在 settings.json 直接设 yolo 才能在 career-ops 中完成写文件；`QWEN_CODE_SUPPRESS_YOLO_WARNING=1` 可静默无沙箱警告。
  - `model.reasoningEffort="none"` 与 `memory.enableManagedAutoMemory=false`：`deepseek-v4-pro` 默认开启深度思考，单次简历转换会消耗约 2 万 thoughts tokens、耗时近 3 分钟，且每轮结束后还会触发 `managed-auto-memory-extractor` 二次请求（约 35s），总耗时逼近 career-ops `POST /api/cv/ingest` 的 240s 超时（超时后静默失败）。关闭思考与托管记忆后单次转换约 6s（实测 `/api/cv/ingest` 5.9s）。
  - 记住所选 CLI：容器环境变量与 `/opt/career-ops/.env` 均写 `CAREER_OPS_CLI=qwen`（`/api/clis` 返回 `remembered: qwen`）。
  - 关闭权限告警：`CAREER_OPS_HIDE_FENCE_NOTICE=1` 时 `web/src/lib/cli-fencing.mjs` 的 `fencingReport()` 不再输出 “Qwen CLI cannot be permission-restricted — this agent runs with its default access” 告警（未设置时与上游一致）；`web/src/lib/i18n/cli-messages.ts` 展示时去掉历史会话里已保存的英文告警行，`worker-card.tsx` / `assistant-console.tsx` 统一经 `localizeServerText` 清理。
  - 中文界面下助手提示词本地化：`onboarding-progress.tsx` / `onboarding-banner.tsx` 的 kickoff 提示词与 `assistant-console.tsx` 建议芯片的 `send` 文案改为 `t(...)`，`zh.mjs` 增补个人化分区标题（Target Roles 等 9 项）与这些提示词的译文，使助手收到中文请求并用中文回答。`app/actions/registry.ts` 的确认卡 `tx(ctx, ...)` 文案（保存个人化/资料/扫描目标等 27 条）与 `"✓ saved"` 状态也补齐了 zh 词条，个人化确认卡里的分区名改用翻译后的标题。上述 ECS 定制改动前的文件备份在 `/opt/career-ops-backup-zh2/`（第一/二轮）与 `/opt/career-ops-backup-zh3/`（第三轮 tx 词条）。
- 运行：

```bash
docker run -d --name career-ops-web --restart unless-stopped \
  -p 127.0.0.1:3010:3000 \
  -v /opt/career-ops:/data \
  -v /opt/career-ops-qwen:/root/.qwen \
  -e CAREER_OPS_ROOT=/data \
  -e CAREER_OPS_CODE_ROOT=/app \
  -e CAREER_OPS_WEB_ALLOWED_HOSTS=job.wuluyang.top \
  -e CAREER_OPS_ALLOWED_ORIGINS=https://job.wuluyang.top \
  -e CAREER_OPS_LOCALE=zh \
  -e CAREER_OPS_CLI=qwen \
  -e QWEN_CODE_SUPPRESS_YOLO_WARNING=1 \
  -e CAREER_OPS_HIDE_FENCE_NOTICE=1 \
  --memory=1024m --memory-swap=2048m --oom-score-adj=500 \
  --log-driver json-file --log-opt max-size=10m --log-opt max-file=3 \
  career-ops-web:cli-qwen
```

- 中文界面：Web UI 内置 i18n（`web/src/lib/i18n/`，语言包 `locales/zh.mjs`），`Dockerfile.web` 中 `ENV CAREER_OPS_LOCALE=zh` 为默认语言；访客可在顶栏语言按钮切换中/英（cookie `career-ops-locale` 优先于环境变量）。`deploy/ecs/career-ops/Dockerfile.web` 为随仓库维护的镜像构建模板，更新时同步到 `/opt/career-ops/Dockerfile.web`。
- Explore 免费扫描默认来源与耗时：上游默认同时扫 Greenhouse / Lever / Ashby / Workday 四源，web 层每源预算 230s（`scan-timeout.mjs`，可用 `config/profile.yml` 的 `scan.timeout_seconds` 调整）；Workday 企业看板分页极慢（全量需数小时），230s 内必被截断，导致默认扫描每次都要等满 ~230s 且始终提示 "Workday didn't finish within 230s"。ECS 定制（备份 `/opt/career-ops-backup-scan/`）：`web/src/lib/explore.ts` 新增 `DEFAULT_ATS = ["greenhouse","lever","ashby"]`（`DEFAULT_FILTERS.ats` 与 `cleanAts` 兜底改用它；`filtersToParams` 仅在非默认集合时写 `ats=` 参数），`scan.ts` 的 `runDiscovery` 兜底同步改用它，`discovering-state.tsx` 只渲染本次实际扫描的来源 chip。默认扫描实测 ~90s 完成、无 incomplete 告警；Workday 仍可在「来源」开关或 `?ats=workday,...` 显式勾选（走完整 230s 预算，会如实提示部分结果）。补丁前镜像保留标签 `career-ops-web:pre-scan-20261219` / `career-ops-web:cli-qwen-pre-scan-20261219` 可回滚。

- 数据：`/opt/career-ops` 以 `/data` 挂载为 `CAREER_OPS_ROOT`，`cv.md`、`config/profile.yml`、`data/`、`reports/` 等都写回宿主机；镜像内 `/app` 只提供代码。
- 安全：career-ops 设计为本地优先、无登录；`CAREER_OPS_WEB_ALLOWED_HOSTS=job.wuluyang.top` 只放行该域名（Host 过滤），容器端口仅发布到 `127.0.0.1:3010`，公网访问由 Nginx 代理。容器内已配置 Qwen CLI + DeepSeek Key（`/opt/career-ops-qwen/settings.json` 仅 root 可读），且 `tools.approvalMode=yolo` 允许 CLI 无确认读写 `/data` 与执行容器内命令；**公网无鉴权，任何访客都能触发消耗 DeepSeek tokens**，建议在 Nginx 加 Basic Auth 或 IP 白名单。
- 原 `/var/www/job/index.html` 占位页已不再被 Nginx 使用（保留在磁盘）。
- 更新代码：`cd /opt/career-ops && git pull` → 重新 `docker build -f Dockerfile.web -t career-ops-web:latest .` → `cd /opt/career-ops-deploy && docker build -f Dockerfile.cli -t career-ops-web:cli-qwen .` → `docker rm -f career-ops-web` → 按上面 `docker run` 重建。

### 2.2 Milvus WebUI（ai.wuluyang.top/milvus/）

- Milvus v2.6.9 内置只读监控面板（`http://127.0.0.1:9091/webui/`），通过 `ai.wuluyang.top` 子路径对外展示：**https://ai.wuluyang.top/milvus/**（`/milvus` 自动 301 到 `/milvus/`）。
- Nginx 实现（见 `deploy/ecs/nginx/ai.wuluyang.top.conf`）：
  - `/milvus/assets/` → `127.0.0.1:9091/webui/assets/`；`/milvus/` → `127.0.0.1:9091/webui/`，并用 `sub_filter` 在 `<head>` 注入 `<base href="/milvus/">` 与 `window.basename="/milvus"`（WebUI 路由 basename 默认为 `webui`，不注入会白屏）。
  - SPA 深链（如 `/milvus/collections`）刷新时后端返回 404，由 `error_page 404 = @milvus_webui_index` 回退到 `/webui/` 并同样注入 `<base>`/`basename`。
  - WebUI 的 axios `baseURL` 固定为绝对路径 `/api/v1`，故在同一 server 中把 Milvus 9091 的只读接口（`/api/v1/_cluster|_collection|_db|_dc|_dn|_index|_qc|_qn/...`、`/api/v1/collections|configs|tasks|slow_requests`）反代到 `9091`；与 FinOps 的 `/api/v1/*` 路由不重叠，且 `limit_except GET { deny all; }` 仅放行 GET/HEAD。
- 首页红色横幅“Your Cluster is experiencing issues!”来自 Milvus 自身 `/api/v1/_cluster/dependencies` 自检（etcd 成员 `127.0.0.1:2379` 探测超时），不影响集合/监控页展示，`/api/v1/health/deps` 仍返回 `milvus: ok`。

### 2.3 Attu 中文可视化管理台（attu.wuluyang.top）

- 工具选型：官方 [Attu](https://github.com/zilliztech/attu) **v3.0.0**，官方兼容表明确支持 Milvus 2.6.x（当前 `v2.6.9`），自带 i18n **简体中文**（`设置 → 语言 → 中文`，浏览器为中文时自动切换）；支持数据库/集合/数据浏览、Schema 与索引查看、向量检索、监控、备份、AI 助手等。注意 Attu v3 起变为专有软件，v2.5.x 才开源但不支持 Milvus 2.6。
- 运行（镜像 `zilliz/attu:v3.0.0`，约 350MB；实测常驻内存约 55–100MB）：

```bash
docker run -d --name attu --restart unless-stopped \
  --network finops-net \
  -p 127.0.0.1:3011:3000 \
  --memory=512m --memory-swap=1g --cpus=0.5 \
  -e PORT=3000 \
  -e MILVUS_ADDRESS=milvus:19530 \
  -e MILVUS_NAME='FinOps Milvus' \
  -e MILVUS_DATABASE=default \
  -e ATTU_DB_PATH=/data/attu.db \
  -v attu-data:/data \
  zilliz/attu:v3.0.0
```

- 连接：启动时按 `MILVUS_ADDRESS=milvus:19530` 自动创建默认连接 `FinOps Milvus`（同 `finops-net` 网络，容器端口仅发布到 `127.0.0.1:3011`，不对公网直接开放）。数据/连接/偏好保存在 Docker 卷 `attu-data`（`/data/attu.db`）。
- 访问：**https://attu.wuluyang.top/**；首次打开为**创建管理员账号**页（已用 Nginx `sub_filter` 轻量汉化），设置用户名与密码（8–128 位，至少含大写/小写/数字/符号中三种）后进入；之后每次访问用该账号登录。官网登录页服务端模板无中文，其余主界面为 Attu 内置中文。
- Nginx 模板：`deploy/ecs/nginx/attu.wuluyang.top.conf`（`/login` 用 `sub_filter` 替换登录/初始化页文案；其余路径整站反代 `127.0.0.1:3011`，含 `X-Forwarded-Proto https` 让 Attu 正确设置 Secure Cookie）。
- 重置管理员：删除数据卷后重建容器即可回到首次初始化；`docker rm -f attu && docker volume rm attu-data`，再执行上面的 `docker run`。

### 2.4 job-recommendation 静态子路径（job.wuluyang.top/job-recommendation/）

- 内容：开源项目 `github.com/zhengrui0207-png/job-recommendation`（Boss 直聘岗位推荐纯静态单页，无后端、无外部请求），与 career-ops 同域不同路径：**https://job.wuluyang.top/job-recommendation/**。
- 落地位置：`/var/www/job-recommendation/`，三个文件按源仓库 `main` 原样落地：`index.html`(71028B)、`jobs.js`(99545B)、`scripts/job_data.json`(99409B)；相对路径（`jobs.js`、`fetch('scripts/job_data.json')`）在带尾斜杠的子路径下可直接工作。
- 拉取（ECS 可直连 `raw.githubusercontent.com`，校验 sha256 与源一致）：

```bash
mkdir -p /var/www/job-recommendation/scripts
base=https://raw.githubusercontent.com/zhengrui0207-png/job-recommendation/main
curl -fsSL -o /var/www/job-recommendation/index.html "$base/index.html"
curl -fsSL -o /var/www/job-recommendation/jobs.js "$base/jobs.js"
curl -fsSL -o /var/www/job-recommendation/scripts/job_data.json "$base/scripts/job_data.json"
```

- Nginx（模板 `deploy/ecs/nginx/job.wuluyang.top.conf`）：`location = /job-recommendation` 301 补斜杠，`location ^~ /job-recommendation/` alias 到 `/var/www/job-recommendation/` 并 `Cache-Control: no-cache`；不影响 `location /` 反代 career-ops。
- 更新：重新执行上面的 curl 覆盖（不要带 `.git`）；注意页面内含个人简历信息（姓名/手机号/邮箱），公网可访问前确认符合预期；迁移时备份旧配置到 `/root/nginx-backup-<时间戳>-job.wuluyang.top.conf`。


## 3. Nginx 配置

- 站点配置：`/etc/nginx/conf.d/{ai,attu,job,en,portal}.wuluyang.top.conf`，内容与 `deploy/ecs/nginx/*.conf` 一致；`ai.wuluyang.top.conf` 含从 `/opt/finops/.env` 替换出的 `X-API-Key`（`chmod 600`），浏览器同源访问看板无需手填 Key。
- `job.wuluyang.top` 反代 `127.0.0.1:3010`（career-ops Web UI），保留 `Host $host` 以通过其 Host 白名单校验；关闭缓冲、超时 600s。同域名下 `/job-recommendation/` 为静态 alias 子路径（`/var/www/job-recommendation`，见 2.4），不经过 career-ops 容器。
- `ai.wuluyang.top` 反代关闭缓冲与缓存（`proxy_buffering off; proxy_cache off; proxy_request_buffering off;`）、超时 600s，保证 SSE 逐条推送；同时承载 `/milvus/`（Milvus WebUI）与 Milvus 只读监控 API。
- `attu.wuluyang.top` 反代 `127.0.0.1:3011`（Attu），`location = /login` 关闭压缩并用 `sub_filter` 汉化登录/初始化页；`client_max_body_size 100m` 供导入/备份上传。
- 静态站对 `/.` 隐藏文件 `deny all`，避免 `.git` 等泄露。
- 变更前旧配置备份在 `/root/nginx-backup-<时间戳>/`；校验与生效：`nginx -t && systemctl reload nginx`。

## 4. HTTPS 证书（acme.sh + webroot HTTP-01）

- 工具：`/root/.acme.sh/acme.sh`（v3.x，安装时自动写入 crontab，每天 1/7/13/19 点检查续期）。
- 证书：Let's Encrypt，单证书多 SAN（`wuluyang.top`、`www.wuluyang.top`、`ai.wuluyang.top`、`attu.wuluyang.top`、`job.wuluyang.top`、`en.wuluyang.top`），ECC ec-256（2026-12-18 为加入 `attu.wuluyang.top` 重签）。
- 校验方式：**webroot HTTP-01**（`/var/www/acme`），而非 DNS-01。原因：域名下已有 `_acme-challenge` 与 `_acme-challenge.www` 的 CNAME 记录（指向 httpsok 自动证书服务），DNS-01 无法在同一主机记录上再添加 TXT，`dns_ali` 会报 `Error adding TXT record`。HTTP-01 不受该 CNAME 影响。
- 签发与安装：

```bash
acme.sh --issue --webroot /var/www/acme --force \
  -d wuluyang.top -d www.wuluyang.top -d ai.wuluyang.top -d attu.wuluyang.top -d job.wuluyang.top -d en.wuluyang.top \
  --server letsencrypt --keylength ec-256
acme.sh --install-cert -d wuluyang.top --ecc \
  --fullchain-file /etc/nginx/ssl/wuluyang.top.fullchain.pem \
  --key-file /etc/nginx/ssl/wuluyang.top.key \
  --reloadcmd "systemctl reload nginx"
```

- 注意：站点里 `location ^~ /.well-known/acme-challenge/` 必须带 `^~`，否则会被 `location ~ /\.` 的正则拒绝返回 403。
- 新增子域名时：补 DNS A 记录与站点配置后，重新执行 `--issue`（把新域名加入 `-d` 列表）并 `--install-cert`。

## 5. 验证

```bash
curl -I http://ai.wuluyang.top/                    # 301 → https://ai.wuluyang.top/
curl https://ai.wuluyang.top/healthz               # {"status":"ok"}
curl https://ai.wuluyang.top/api/v1/health/deps    # {"sqlite":"ok","milvus":"ok","llm":"configured"}
curl -N https://ai.wuluyang.top/api/v1/analysis/runs/<id>/stream?after=0   # SSE：plan/tool/delta/final/done
curl -I http://job.wuluyang.top/                    # 301 → https://job.wuluyang.top/
curl https://job.wuluyang.top/                      # career-ops Web UI 200（标题 career-ops — official web experience）
curl -I https://job.wuluyang.top/job-recommendation # 301 → /job-recommendation/
curl -o /dev/null -w '%{http_code} %{size_download}\n' https://job.wuluyang.top/job-recommendation/  # 200 71028
curl -o /dev/null -w '%{http_code} %{size_download}\n' https://job.wuluyang.top/job-recommendation/jobs.js  # 200 99545
curl -o /dev/null -w '%{http_code} %{size_download}\n' https://job.wuluyang.top/job-recommendation/scripts/job_data.json  # 200 99409
curl -I https://ai.wuluyang.top/milvus              # 301 → /milvus/
curl https://ai.wuluyang.top/milvus/                # Milvus WebUI 200（HTML 含 window.basename="/milvus"）
curl https://ai.wuluyang.top/api/v1/_db/list        # {"db_names":["default"],...}（Milvus 只读接口）
curl -o /dev/null -w '%{http_code}\n' -X POST https://ai.wuluyang.top/api/v1/collections  # 403（仅放行 GET）
curl -o /dev/null -w '%{http_code}\n' https://ai.wuluyang.top/milvus/collections  # 200（深链回退 index.html）
curl -I http://attu.wuluyang.top/                     # 301 → https://attu.wuluyang.top/
curl https://attu.wuluyang.top/login                   # 200（中文“创建管理员账号/登录”页）
curl -o /dev/null -w '%{http_code}\n' -H 'Accept: text/html' https://attu.wuluyang.top/  # 302 → /login
```

## 6. 本机通过云助手执行（无 SSH）

本机可用 `aliyun ecs RunCommand`（云助手，`--RegionId cn-chengdu --InstanceId.1 i-2vcerzwurqu57v0dunic`）远程执行脚本，配合 `DescribeInvocationResults` 轮询结果（Output 为 base64）。注意 `RunCommand` 的 `CommandContent` 用 `--ContentEncoding Base64` 时单条命令有大小上限，较长脚本建议拆分；查询结果时核对返回的 `InvokeId` 与本次一致，避免读到上一条调用的缓存结果。
