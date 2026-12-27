.PHONY: help install dev test lint fmt index import-docs sync seed up stack down clean

help:            ## 显示可用命令
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

install:         ## 安装依赖（含 dev）
	uv sync --all-extras

dev:             ## 启动开发服务器（热重载）
	uv run uvicorn finops.main:app --reload --host 0.0.0.0 --port 8000

test:            ## 运行全部测试
	uv run pytest

lint:            ## 静态检查
	uv run ruff check src tests scripts
	uv run mypy src

fmt:             ## 格式化
	uv run ruff format src tests
	uv run ruff check --fix src tests

index:           ## 重建 RAG 知识库（摄取 -> 切片 -> 向量化 -> Milvus）
	uv run python scripts/build_knowledge_base.py

import-docs:     ## 抓取阿里云帮助文档到知识目录并增量入库
	uv run python scripts/import_aliyun_docs.py

sync:            ## 同步阿里云账单与 ECS 资源（含标签比对）到 SQLite
	uv run python scripts/sync_bills.py --with-resources

seed:            ## 填充演示数据
	uv run python scripts/seed_demo_data.py

up:              ## 仅启动本地依赖（Milvus 栈），开发时配合 make dev
	docker compose up -d etcd minio milvus

stack:           ## 全栈容器化启动（api + Milvus），访问 http://127.0.0.1:8000
	docker compose up -d --build

down:            ## 停止本地容器栈
	docker compose down

clean:           ## 清理缓存与生成物
	rm -rf .pytest_cache .mypy_cache .ruff_cache dist build htmlcov
	find . -type d -name __pycache__ -exec rm -rf {} +
