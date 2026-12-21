"""抓取阿里云帮助中心文档并写入知识库目录（可增量入库 Milvus）。

用法：
    uv run python scripts/import_aliyun_docs.py                 # 抓取默认清单并增量入库
    uv run python scripts/import_aliyun_docs.py --fetch-only    # 只抓取落盘，不连 Milvus
    uv run python scripts/import_aliyun_docs.py --url URL ...   # 只抓取指定 URL
    uv run python scripts/import_aliyun_docs.py --list          # 打印默认 URL 清单

落盘位置：<KNOWLEDGE_DIR>/aliyun/<slug>.md，头部 front matter 记录 title/url/source，
供检索结果与问答引用展示出处链接。
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

import httpx

from finops.core.config import get_settings
from finops.db.milvus.client import MilvusUnavailable
from finops.rag import aliyun_docs, ingest
from finops.rag.loader import DocumentParseError, parse_document


@dataclass(frozen=True)
class FetchedDoc:
    requested_url: str
    final_url: str
    title: str
    markdown: str


def _normalize_url(url: str) -> str:
    url = url.strip()
    if not url:
        return url
    if urlparse(url).path in {"", "/"}:
        return url
    return url.rstrip("/")


def fetch_one(url: str, *, timeout: float = 30.0) -> FetchedDoc:
    """抓取单个帮助文档并转换为带 front matter 的 Markdown。"""
    response = httpx.get(
        url,
        follow_redirects=True,
        timeout=timeout,
        headers=aliyun_docs.HEADERS,
    )
    response.raise_for_status()
    final_url = _normalize_url(str(response.url))
    title, content_html, last_modified = aliyun_docs.extract_aliyun_document(response.text)
    body = aliyun_docs.html_to_markdown(content_html)
    if not body:
        raise ValueError(f"未提取到正文内容: {final_url}")
    if not title:
        title = aliyun_docs.slug_for_url(final_url)
    fetched_at = datetime.now(tz=UTC).isoformat(timespec="seconds")
    markdown = aliyun_docs.render_markdown(
        title=title,
        url=final_url,
        body_markdown=body,
        fetched_at=fetched_at,
        last_modified=last_modified,
    )
    return FetchedDoc(
        requested_url=url,
        final_url=final_url,
        title=title,
        markdown=markdown,
    )


def _safe_parse_markdown(path: Path) -> None:
    """用知识库实际解析器校验生成文件，确保标题与来源 URL 能被摄取。"""
    parsed = parse_document(path)
    if not parsed.text.strip():
        raise DocumentParseError(f"生成文档为空: {path.name}")


def _write_document(out_dir: Path, doc: FetchedDoc, used_slugs: set[str]) -> Path:
    base_slug = aliyun_docs.slug_for_url(doc.final_url)
    slug = base_slug
    counter = 2
    while slug in used_slugs:
        slug = f"{base_slug}-{counter}"
        counter += 1
    used_slugs.add(slug)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / f"{slug}.md"
    tmp = out_dir / f".{slug}.md.tmp"
    tmp.write_text(doc.markdown, encoding="utf-8")
    tmp.replace(target)
    _safe_parse_markdown(target)
    return target


def _fetch_many(urls: list[str], workers: int) -> list[tuple[str, FetchedDoc | Exception]]:
    results: list[tuple[str, FetchedDoc | Exception]] = []
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futures = [(url, pool.submit(fetch_one, url)) for url in urls]
        for url, future in futures:
            try:
                results.append((url, future.result()))
            except Exception as exc:  # noqa: BLE001 - 单篇失败不影响其余文档
                results.append((url, exc))
    return results


async def _index_files(paths: list[Path]) -> tuple[int, int]:
    total_chunks = 0
    indexed = 0
    for path in paths:
        stats = await ingest.index_file(path)
        indexed += 1
        total_chunks += int(stats.get("chunks", 0))
        print(f"  已入库 {path.name}: {stats.get('chunks', 0)} chunks")
    return indexed, total_chunks


async def _run(args: argparse.Namespace) -> int:
    if args.list:
        for url in aliyun_docs.DEFAULT_URLS:
            print(url)
        return 0

    urls: list[str] = []
    for item in args.url or []:
        urls.extend(part.strip() for part in item.split(",") if part.strip())
    if not urls:
        urls = list(aliyun_docs.DEFAULT_URLS)

    knowledge_dir = Path(args.knowledge_dir) if args.knowledge_dir else get_settings().knowledge_dir
    out_dir = knowledge_dir / "aliyun"
    print(f"抓取 {len(urls)} 篇阿里云帮助文档 -> {out_dir}")

    results = _fetch_many(urls, args.workers)
    written: list[Path] = []
    used_slugs: set[str] = set()
    failed = 0
    for url, result in results:
        if isinstance(result, Exception):
            failed += 1
            print(f"[跳过] {url}: {type(result).__name__}: {result}")
            continue
        path = _write_document(out_dir, result, used_slugs)
        written.append(path)
        print(f"[完成] {result.title} -> {path.name}")

    print(f"抓取完成：成功 {len(written)} 篇，失败 {failed} 篇。")

    if args.fetch_only or args.no_index:
        print("已跳过向量入库（--fetch-only/--no-index）；可执行 make index 重建知识索引。")
        return 0 if written else 1

    if not written:
        return 1
    try:
        indexed, chunks = await _index_files(written)
    except MilvusUnavailable as exc:
        print(f"Milvus 不可用，文档已落盘但未入库：{exc}", file=sys.stderr)
        print("请先启动 Milvus 后执行 make index 或重跑本脚本。", file=sys.stderr)
        return 1
    print(f"增量入库完成：{indexed} 篇，{chunks} chunks。")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="抓取阿里云帮助中心文档到知识库")
    parser.add_argument("--url", action="append", help="指定文档 URL（可重复或逗号分隔）")
    parser.add_argument("--fetch-only", action="store_true", help="只抓取落盘，不写入 Milvus")
    parser.add_argument("--no-index", action="store_true", help="同 --fetch-only")
    parser.add_argument("--list", action="store_true", help="打印默认 URL 清单后退出")
    parser.add_argument("--workers", type=int, default=4, help="并发抓取数（默认 4）")
    parser.add_argument(
        "--knowledge-dir", default="", help="覆盖知识库目录（默认取 KNOWLEDGE_DIR）"
    )
    args = parser.parse_args()
    raise SystemExit(asyncio.run(_run(args)))


if __name__ == "__main__":
    main()
