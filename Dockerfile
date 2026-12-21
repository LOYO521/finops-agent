# FinOps Agent 运行镜像：FastAPI + Agent/Skills + RAG 客户端，前端由 FastAPI 同源托管。
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

# uv 负责依赖解析与安装；如需完全可复现构建，可将 latest 固定为具体版本
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# 依赖层：先只复制清单，源码变更不会让依赖缓存失效
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# 源码层：应用、提示词、闲置规则、前端静态资源、运维脚本、知识库原文
COPY src ./src
COPY prompts ./prompts
COPY config ./config
COPY frontend ./frontend
COPY scripts ./scripts
COPY data/raw ./data/raw

RUN uv sync --frozen --no-dev \
    && useradd --create-home --uid 10001 finops \
    && mkdir -p /data/sqlite /data/knowledge \
    && cp -r /app/data/raw/knowledge/. /data/knowledge/ \
    && chown -R finops:finops /app /data

# 容器内固定使用 /data 持久化 SQLite；Milvus 通过环境变量指向外部服务
ENV APP_ENV=prod \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000 \
    SQLITE_PATH=/data/sqlite/finops.db \
    KNOWLEDGE_DIR=/data/knowledge

VOLUME ["/data"]
EXPOSE 8000

USER finops

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"

CMD ["uvicorn", "finops.main:app", "--host", "0.0.0.0", "--port", "8000"]
