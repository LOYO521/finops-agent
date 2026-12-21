"""阿里云帮助中心文档解析：页面 JSON 提取 + HTML→Markdown 转换 + URL 元信息。

help.aliyun.com 的文档页为服务端渲染，正文 HTML 位于
`window.__ICE_PAGE_PROPS__` 的 `docDetailData.storeData.data.content`；
本模块只做纯解析与转换，网络抓取与落盘由 `scripts/import_aliyun_docs.py` 负责。
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from urllib.parse import urlparse

from bs4 import BeautifulSoup, NavigableString, Tag

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

DEFAULT_URLS: tuple[str, ...] = (
    # ECS 计费方式与优化
    "https://help.aliyun.com/zh/ecs/billing-overview",
    "https://help.aliyun.com/zh/ecs/overview-of-billing-methods",
    "https://help.aliyun.com/zh/ecs/subscription",
    "https://help.aliyun.com/zh/ecs/billing-item-faqs",
    "https://help.aliyun.com/zh/ecs/cost-optimization-faqs",
    "https://help.aliyun.com/zh/ecs/change-the-billing-method-of-an-instance-"
    "from-subscription-to-pay-as-you-go-1",
    # 节省计划 / 预留实例券 / 抢占式实例
    "https://help.aliyun.com/zh/ecs/savings-plans",
    "https://help.aliyun.com/zh/ecs/savings-plan-credit-rules",
    "https://help.aliyun.com/zh/ecs/analysis-and-optimization-of-saving-plan-effect",
    "https://help.aliyun.com/zh/ecs/change-from-subscription-to-pay-as-you-go-with-savings-plans",
    "https://help.aliyun.com/zh/user-center/use-savings-plans-to-reduce-costs",
    "https://help.aliyun.com/zh/user-center/how-to-buy-a-savings-plan",
    "https://help.aliyun.com/zh/ecs/reserved-instances",
    "https://help.aliyun.com/zh/ecs/purchase-reserved-instances",
    "https://help.aliyun.com/zh/ecs/user-guide/what-is-a-spot-instance",
    "https://help.aliyun.com/zh/ecs/user-guide/create-a-spot-instance",
    # 资源包 / 流量包
    "https://help.aliyun.com/zh/scu/overview",
    "https://help.aliyun.com/zh/dtp/product-overview/what-is-a-data-transfer-plan",
    "https://help.aliyun.com/zh/dtp/product-overview/product-billing",
    # 费用与成本中心
    "https://help.aliyun.com/zh/user-center/product-overview/billings-and-costs-product-introduction",
    "https://help.aliyun.com/zh/user-center/product-overview/billing-terminology",
    "https://help.aliyun.com/zh/user-center/bill-view",
    "https://help.aliyun.com/zh/user-center/cost-summary",
    "https://help.aliyun.com/zh/user-center/cost-analysis/",
    "https://help.aliyun.com/zh/user-center/how-to-manage-a-budget",
    # 成本优化最佳实践
    "https://help.aliyun.com/zh/well-architected/cost-visualization",
    "https://help.aliyun.com/zh/well-architected/solution-144",
)

_PAGE_PROPS_MARKER = "window.__ICE_PAGE_PROPS__="
_HEADING_TAGS = {"h1": 1, "h2": 2, "h3": 3, "h4": 4, "h5": 5, "h6": 6}
_SKIP_TAGS = {"style", "script", "noscript", "iframe", "svg", "form", "button", "hetu"}
_BLOCK_TAGS = {
    "p",
    "div",
    "section",
    "main",
    "article",
    "header",
    "footer",
    "aside",
    "figure",
    "figcaption",
    "table",
    "ul",
    "ol",
    "blockquote",
    "pre",
    "dl",
    "dt",
    "dd",
    "hr",
    *_HEADING_TAGS,
}
_MULTI_BLANK_RE = re.compile(r"\n{3,}")
_SPACES_RE = re.compile(r"[ \t\u00a0]+")
_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")


def extract_page_props(html: str) -> dict | None:
    """解析 `window.__ICE_PAGE_PROPS__` 内嵌 JSON。"""
    index = html.find(_PAGE_PROPS_MARKER)
    if index < 0:
        return None
    start = index + len(_PAGE_PROPS_MARKER)
    try:
        data, _end = json.JSONDecoder().raw_decode(html[start:])
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def _detail_data(props: dict | None) -> dict:
    if not props:
        return {}
    detail = props.get("docDetailData")
    if not isinstance(detail, dict):
        return {}
    store = detail.get("storeData")
    if not isinstance(store, dict):
        return {}
    data = store.get("data")
    return data if isinstance(data, dict) else {}


def _clean_title(title: str) -> str:
    title = re.sub(r"\s+", " ", title or "").strip()
    for suffix in (" - 阿里云帮助中心", "-阿里云帮助中心", "-阿里云"):
        if title.endswith(suffix):
            title = title[: -len(suffix)].strip()
    return title


def extract_aliyun_document(html: str) -> tuple[str, str, str]:
    """返回 (title, content_html, last_modified_iso)。无法提取时 content 为空串。"""
    props = extract_page_props(html)
    data = _detail_data(props)
    title = _clean_title(str(data.get("docTitle") or data.get("title") or ""))
    content = data.get("content")
    content_html = content if isinstance(content, str) else ""

    last_modified = ""
    raw_time = data.get("lastModifiedTime") or data.get("gmtModified")
    if isinstance(raw_time, (int, float)) and raw_time > 0:
        seconds = float(raw_time) / 1000 if raw_time > 1e11 else float(raw_time)
        last_modified = datetime.fromtimestamp(seconds, tz=UTC).date().isoformat()

    if not content_html.strip():
        soup = BeautifulSoup(html, "lxml")
        node = soup.select_one("div.icms-help-docs-content") or soup.select_one(
            "div.markdown-body"
        )
        if node is not None:
            content_html = str(node)
        if not title:
            heading = soup.find("h1")
            title = _clean_title(heading.get_text(" ", strip=True) if heading else "")
        if not title:
            raw = soup.find("title")
            title = _clean_title(raw.get_text(" ", strip=True) if raw else "")
    return title, content_html, last_modified


def _is_tag(node: object, names: set[str] | tuple[str, ...] | str) -> bool:
    if not isinstance(node, Tag):
        return False
    return node.name == names if isinstance(names, str) else node.name in names


def _render_inline(node: object) -> str:
    if isinstance(node, NavigableString):
        text = str(node)
        text = _SPACES_RE.sub(" ", text)
        text = re.sub(r"\s*\n\s*", " ", text)
        return text
    if not isinstance(node, Tag):
        return ""
    name = node.name
    if name in _SKIP_TAGS:
        return ""
    classes = set(node.get("class") or [])
    if "help-letter-space" in classes:
        return ""
    if name == "br":
        return "\n"
    if name == "img":
        alt = str(node.get("alt") or "").strip()
        src = str(node.get("src") or "").strip()
        if src.startswith(("http://", "https://")) and alt and alt.lower() not in {
            "image",
            "图片",
        }:
            return f"![{alt}]({src})"
        return ""
    inner = "".join(_render_inline(child) for child in node.children)
    if name == "a":
        href = str(node.get("href") or "").strip()
        label = inner.strip()
        if href.startswith(("http://", "https://")):
            return f"[{label or href}]({href})"
        return inner
    if name in {"b", "strong"}:
        stripped = inner.strip()
        return f"**{stripped}**" if stripped else ""
    if name in {"i", "em"}:
        stripped = inner.strip()
        return f"*{stripped}*" if stripped else ""
    if name == "code":
        stripped = inner.strip()
        return f"`{stripped}`" if stripped else ""
    return inner


def _collapse_inline(text: str) -> str:
    lines = [_SPACES_RE.sub(" ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line).strip()


def _list_block(block: str) -> str:
    match = re.match(r"^#{1,6}\s+(.*)$", block)
    if match:
        return f"**{match.group(1)}**"
    return block


def _flush_inline(inline_buf: list[str], blocks: list[str]) -> None:
    text = _collapse_inline("".join(inline_buf)).replace("\n", " ")
    if text:
        blocks.append(text)
    inline_buf.clear()


def _render_list(tag: Tag, depth: int = 0) -> list[str]:
    ordered = tag.name == "ol"
    items = [c for c in tag.children if _is_tag(c, "li")]
    if not items:
        items = tag.find_all("li")
    lines: list[str] = []
    indent = "  " * depth
    for index, item in enumerate(items, 1):
        marker = f"{index}. " if ordered else "- "
        blocks: list[str] = []
        inline_buf: list[str] = []
        for child in item.children:
            if isinstance(child, NavigableString):
                inline_buf.append(_render_inline(child))
                continue
            if not isinstance(child, Tag):
                continue
            if child.name in _BLOCK_TAGS:
                _flush_inline(inline_buf, blocks)
                blocks.extend(_render_block(child))
            else:
                inline_buf.append(_render_inline(child))
        _flush_inline(inline_buf, blocks)
        blocks = [_list_block(block) for block in blocks]
        if not blocks:
            lines.append(f"{indent}{marker}".rstrip())
            continue
        first_lines = blocks[0].splitlines() or [""]
        lines.append(f"{indent}{marker}{first_lines[0]}")
        pad = " " * len(marker)
        for extra in first_lines[1:]:
            lines.append(f"{indent}{pad}{extra}" if extra else "")
        for block in blocks[1:]:
            for line in block.splitlines():
                lines.append(f"{indent}  {line}" if line else "")
    return lines


def _cell_text(cell: Tag) -> str:
    blocks = _render_children_blocks(cell)
    text = " ".join(block.replace("\n", " ") for block in blocks)
    text = _SPACES_RE.sub(" ", text).strip()
    return text.replace("|", "\\|")


def _render_table(tag: Tag) -> list[str]:
    rows: list[list[str]] = []
    for tr in tag.find_all("tr"):
        if tr.find_parent("table") is not tag:
            continue
        cells = [
            _cell_text(cell)
            for cell in tr.children
            if _is_tag(cell, ("td", "th"))
        ]
        if cells and any(cells):
            rows.append(cells)
    if not rows:
        return []
    width = max(len(row) for row in rows)
    padded = [row + [""] * (width - len(row)) for row in rows]
    header = "| " + " | ".join(padded[0]) + " |"
    divider = "| " + " | ".join(["---"] * width) + " |"
    body = ["| " + " | ".join(row) + " |" for row in padded[1:]]
    return ["\n".join([header, divider, *body])]


def _render_blockquote(tag: Tag) -> list[str]:
    inner = "\n\n".join(_render_children_blocks(tag))
    if not inner.strip():
        return []
    lines = [f"> {line}".rstrip() for line in inner.splitlines()]
    return ["\n".join(lines)]


def _render_pre(tag: Tag) -> list[str]:
    text = tag.get_text("\n").strip("\n")
    if not text.strip():
        return []
    lang = ""
    classes = tag.get("class") or []
    for cls in classes:
        if str(cls).startswith("language-"):
            lang = str(cls).removeprefix("language-")
            break
    return [f"```{lang}\n{text}\n```"]


def _render_block(tag: Tag) -> list[str]:
    name = tag.name
    if name in _SKIP_TAGS:
        return []
    if name in _HEADING_TAGS:
        inline_text = "".join(_render_inline(c) for c in tag.children)
        text = _collapse_inline(inline_text).replace("\n", " ")
        text = _BOLD_RE.sub(r"\1", text).strip()
        if not text:
            return []
        return [f"{'#' * _HEADING_TAGS[name]} {text}"]
    if name == "p":
        text = _collapse_inline("".join(_render_inline(c) for c in tag.children))
        return [text] if text else []
    if name in {"ul", "ol"}:
        lines = _render_list(tag)
        return ["\n".join(lines)] if lines else []
    if name == "table":
        return _render_table(tag)
    if name == "blockquote":
        return _render_blockquote(tag)
    if name == "pre":
        return _render_pre(tag)
    if name == "hr":
        return ["---"]
    classes = set(tag.get("class") or [])
    if "note" in classes:
        return _render_blockquote(tag)
    return _render_children_blocks(tag)


def _render_children_blocks(node: Tag) -> list[str]:
    blocks: list[str] = []
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            text = _collapse_inline("".join(buffer))
            if text:
                blocks.append(text)
            buffer.clear()

    for child in node.children:
        if isinstance(child, NavigableString):
            buffer.append(_render_inline(child))
            continue
        if not isinstance(child, Tag):
            continue
        if child.name in _SKIP_TAGS:
            continue
        if child.name in _BLOCK_TAGS:
            flush()
            blocks.extend(_render_block(child))
        else:
            buffer.append(_render_inline(child))
    flush()
    return blocks


def html_to_markdown(html: str) -> str:
    """把阿里云文档正文 HTML 转为干净的 Markdown 文本。"""
    if not (html or "").strip():
        return ""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup.find_all(list(_SKIP_TAGS)):
        tag.decompose()
    root = soup.body or soup
    blocks = _render_children_blocks(root)
    text = "\n\n".join(block for block in blocks if block.strip())
    lines = [line.rstrip() for line in text.splitlines()]
    cleaned = "\n".join(lines)
    cleaned = _MULTI_BLANK_RE.sub("\n\n", cleaned)
    return cleaned.strip()


def slug_for_url(url: str) -> str:
    """由 URL 路径生成文件名 slug（如 ecs-savings-plans）。"""
    path = urlparse(url).path.strip("/")
    for prefix in ("zh/", "en/"):
        if path.startswith(prefix):
            path = path[len(prefix) :]
            break
    slug = re.sub(r"[^a-z0-9]+", "-", path.lower()).strip("-")
    if slug.startswith("document-detail-"):
        slug = slug.removeprefix("document-detail-")
    return (slug or "aliyun-doc")[:120]


def _quote(value: str) -> str:
    return value.replace("\r", " ").replace("\n", " ").replace('"', "'").strip()


def render_markdown(
    *,
    title: str,
    url: str,
    body_markdown: str,
    fetched_at: str | None = None,
    last_modified: str = "",
) -> str:
    """组装带 front matter（title/url/source/fetched_at）的知识库 Markdown 文档。"""
    safe_title = _quote(title or "阿里云帮助中心文档")
    safe_url = _quote(url)
    fetched = fetched_at or datetime.now(tz=UTC).isoformat(timespec="seconds")
    meta = [
        "---",
        f'title: "{safe_title}"',
        f'url: "{safe_url}"',
        'source: "阿里云帮助中心"',
        f'fetched_at: "{fetched}"',
    ]
    if last_modified:
        meta.append(f'last_modified: "{_quote(last_modified)}"')
    meta.append("---")
    body = body_markdown.strip()
    if not body.lstrip().startswith("#"):
        body = f"# {safe_title}\n\n{body}"
    return "\n".join(meta) + "\n\n" + body + "\n"
