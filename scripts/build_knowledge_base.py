"""重建 RAG 知识库：data/raw/knowledge → 切片 → 向量 → Milvus。

用法：
    uv run python scripts/build_knowledge_base.py
    uv run python scripts/build_knowledge_base.py --no-reset   # 增量 upsert
"""

from __future__ import annotations

import argparse
import asyncio
import sys

from finops.db.milvus.client import MilvusUnavailable
from finops.rag.ingest import build_index


async def _run(reset: bool) -> int:
    try:
        stats = await build_index(reset=reset)
    except MilvusUnavailable as exc:
        print(f"Milvus 不可用：{exc}", file=sys.stderr)
        print(
            "请先执行 make up 启动 Milvus（docker compose），再重试 make index。", file=sys.stderr
        )
        return 1
    print(f"索引完成：{stats['files']} 个文件，{stats['chunks']} 个切片。")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="构建 FinOps 知识库索引")
    parser.add_argument("--no-reset", action="store_true", help="不删除集合，增量 upsert")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(_run(reset=not args.no_reset)))


if __name__ == "__main__":
    main()
