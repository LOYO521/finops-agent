"""知识文档解析：Markdown / TXT / PDF / Word(.docx) → 统一 Markdown 文本与元数据。

- Markdown/TXT 支持 YAML 风格 front matter（title / url 等），用于引用出处；
- PDF 使用 PyMuPDF 提取文本（扫描件无文本时明确报错，提示先 OCR）；
- Word 使用 python-docx 读取段落与表格，标题样式转为 Markdown 标题。
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

SUPPORTED_EXTENSIONS = (".md", ".markdown", ".txt", ".pdf", ".docx")

_FRONT_MATTER_RE = re.compile(r"\A---\s*\r?\n(.*?)\r?\n---\s*(?:\r?\n|\Z)", re.S)
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_FILENAME_INVALID_RE = re.compile(r"[^\w.\-\u4e00-\u9fff]+", re.UNICODE)
_MULTI_BLANK_RE = re.compile(r"\n{3,}")
_HEADING_STYLE_RE = re.compile(r"^(?:heading|标题)\s*(\d+)$")
_TAG_SPLIT_RE = re.compile(r"[,，\s]+")

_PRODUCT_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("rds", ("rds", "数据库", "mysql", "postgresql", "redis", "mongodb")),
    ("oss", ("oss", "对象存储", "存储容量", "存储")),
    ("slb", ("slb", "负载均衡", "alb", "nlb")),
    ("eip", ("eip", "弹性公网", "公网ip", "带宽")),
    ("ecs", ("ecs", "云服务器", "降配", "规格", "抢占式", "预留实例", "节省计划")),
    ("billing", ("账单", "计费", "billing", "费用", "成本", "预算", "成本异常", "cost")),
    ("finops", ("finops", "分账", "标签", "成本中心", "成本分摊", "治理", "成本优化")),
)
_PHASE_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "optimize",
        ("优化", "降本", "降配", "节省", "闲置", "释放", "预留", "节省计划", "抢占", "折扣"),
    ),
    (
        "operate",
        ("运维", "监控", "治理", "告警", "审计", "分账", "标签", "预算", "成本中心", "分摊"),
    ),
    ("inform", ("什么是", "介绍", "概述", "计费", "账单", "概念", "入门", "基础", "说明")),
)


class DocumentParseError(ValueError):
    """文档无法解析（类型不支持、编码错误、加密、扫描件或内容为空）。"""


@dataclass(frozen=True)
class ParsedDocument:
    """解析结果：正文（Markdown）+ 展示标题 + 可选来源 URL + front matter。"""

    text: str
    title: str
    url: str = ""
    front_matter: dict[str, str] = field(default_factory=dict)


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _clean_text(text: str) -> str:
    lines = [line.rstrip() for line in _normalize_newlines(text).splitlines()]
    cleaned = "\n".join(lines).strip()
    return _MULTI_BLANK_RE.sub("\n\n", cleaned)


def _read_text_file(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise DocumentParseError(f"无法识别文件编码: {path.name}")


def _clean_scalar(value: str) -> str:
    cleaned = value.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {'"', "'"}:
        return cleaned[1:-1]
    return cleaned


def _split_front_matter(text: str) -> tuple[dict[str, str], str]:
    """解析文件头部的 `---` 元数据块，支持 tags 行内数组与多行列表。"""
    match = _FRONT_MATTER_RE.match(text)
    if not match:
        return {}, text
    meta: dict[str, str] = {}
    list_key: str | None = None
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if list_key and stripped.startswith("-"):
            item = _clean_scalar(stripped[1:].strip())
            if item:
                existing = meta.get(list_key, "")
                meta[list_key] = f"{existing},{item}" if existing else item
            continue
        list_key = None
        if ":" not in stripped:
            continue
        key, value = stripped.split(":", 1)
        cleaned_key = key.strip().lower()
        cleaned = _clean_scalar(value)
        meta[cleaned_key] = cleaned
        if cleaned_key == "tags" and not cleaned:
            list_key = cleaned_key
    return meta, text[match.end() :]


def parse_tags(value: Any) -> tuple[str, ...]:
    """把 tags 值（字符串/列表）解析为去重元组。"""
    if value is None:
        return ()
    if isinstance(value, (list, tuple, set)):
        raw_items = [str(item) for item in value]
    else:
        text = str(value).strip()
        if text.startswith("[") and text.endswith("]"):
            text = text[1:-1]
        raw_items = _TAG_SPLIT_RE.split(text)
    result: list[str] = []
    seen: set[str] = set()
    for item in raw_items:
        cleaned = _clean_scalar(item.strip().strip(","))
        if not cleaned:
            continue
        lowered = cleaned.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        result.append(cleaned)
    return tuple(result)


def doc_id_for(source: str) -> str:
    """根据相对知识目录的 source 计算稳定文档 ID。"""
    return hashlib.sha1(source.encode("utf-8")).hexdigest()[:16]


def _first_heading(text: str) -> str:
    for line in text.splitlines():
        match = _HEADING_RE.match(line.strip())
        if match:
            return match.group(2).strip()
    return ""


def _parse_markdown_text(path: Path, *, plain_text: bool = False) -> ParsedDocument:
    text = _clean_text(_read_text_file(path))
    meta, body = _split_front_matter(text)
    body = body.strip()
    if not body:
        raise DocumentParseError(f"文档内容为空: {path.name}")
    title = meta.get("title") or _first_heading(body) or path.stem
    url = meta.get("url", "")
    if not plain_text and not _first_heading(body):
        body = f"# {title}\n\n{body}"
    return ParsedDocument(text=body, title=title, url=url, front_matter=meta)


def _parse_pdf(path: Path) -> ParsedDocument:
    try:
        import pymupdf
    except ImportError as exc:  # pragma: no cover - 依赖缺失场景
        raise DocumentParseError("未安装 PyMuPDF，无法解析 PDF") from exc

    try:
        data = path.read_bytes()
    except OSError as exc:
        raise DocumentParseError(f"无法读取 PDF 文件: {path.name}") from exc

    try:
        # 从内存流解析，避免 Windows 上解析失败时仍占用文件句柄导致无法回滚删除
        with pymupdf.open(stream=data, filetype="pdf") as document:
            if document.needs_pass:
                raise DocumentParseError(f"PDF 已加密，无法解析: {path.name}")
            metadata = document.metadata or {}
            pages = [
                _clean_text(page.get_text("text") or "")
                for page in document
            ]
    except DocumentParseError:
        raise
    except Exception as exc:  # noqa: BLE001 - 第三方库异常统一转解析错误
        raise DocumentParseError(f"PDF 解析失败: {exc}") from exc

    body = "\n\n".join(page for page in pages if page)
    if not body:
        raise DocumentParseError(
            f"PDF 未提取到文本（可能是扫描件，请先 OCR 后再上传）: {path.name}"
        )
    meta_title = str(metadata.get("title") or "").strip()
    title = meta_title or path.stem
    return ParsedDocument(text=f"# {title}\n\n{body}", title=title, url="")


def _heading_level(style_name: str) -> int:
    lowered = style_name.strip().lower()
    if lowered in {"title", "标题"}:
        return 1
    match = _HEADING_STYLE_RE.match(lowered)
    if match:
        return max(1, min(6, int(match.group(1))))
    return 0


def _table_to_markdown(table: object) -> str:
    rows: list[list[str]] = []
    for row in getattr(table, "rows", []):
        cells = []
        for cell in getattr(row, "cells", []):
            text = re.sub(r"\s+", " ", str(getattr(cell, "text", ""))).strip()
            cells.append(text.replace("|", "\\|"))
        if any(cells):
            rows.append(cells)
    if not rows:
        return ""
    width = max(len(row) for row in rows)
    padded = [row + [""] * (width - len(row)) for row in rows]
    lines = ["| " + " | ".join(padded[0]) + " |", "| " + " | ".join(["---"] * width) + " |"]
    lines.extend("| " + " | ".join(row) + " |" for row in padded[1:])
    return "\n".join(lines)


def _parse_docx(path: Path) -> ParsedDocument:
    try:
        from docx import Document
        from docx.oxml.ns import qn
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError as exc:  # pragma: no cover - 依赖缺失场景
        raise DocumentParseError("未安装 python-docx，无法解析 Word 文档") from exc

    try:
        data = path.read_bytes()
    except OSError as exc:
        raise DocumentParseError(f"无法读取 Word 文档: {path.name}") from exc
    try:
        document = Document(BytesIO(data))
    except Exception as exc:  # noqa: BLE001 - 第三方库异常统一转解析错误
        raise DocumentParseError(f"Word 文档解析失败: {exc}") from exc

    lines: list[str] = []
    title = ""
    for child in document.element.body.iterchildren():
        if child.tag == qn("w:p"):
            paragraph = Paragraph(child, document)
            text = _clean_text(paragraph.text)
            if not text:
                lines.append("")
                continue
            style_name = paragraph.style.name if paragraph.style is not None else ""
            level = _heading_level(style_name or "")
            if level:
                text = text.replace("\n", " ")
                lines.append(f"{'#' * level} {text}")
                if not title and level <= 2:
                    title = text
            else:
                lines.append(text)
        elif child.tag == qn("w:tbl"):
            table_md = _table_to_markdown(Table(child, document))
            if table_md:
                lines.extend(["", table_md, ""])

    body = _clean_text("\n".join(lines))
    if not body:
        raise DocumentParseError(f"Word 文档未提取到文本: {path.name}")
    core_title = str(getattr(document.core_properties, "title", "") or "").strip()
    title = title or core_title or path.stem
    if not body.lstrip().startswith("#"):
        body = f"# {title}\n\n{body}"
    return ParsedDocument(text=body, title=title, url="")


def parse_document(path: Path) -> ParsedDocument:
    """解析单个文档；不支持的类型或解析失败抛 DocumentParseError。"""
    suffix = path.suffix.lower()
    if suffix in {".md", ".markdown"}:
        return _parse_markdown_text(path)
    if suffix == ".txt":
        return _parse_markdown_text(path, plain_text=True)
    if suffix == ".pdf":
        return _parse_pdf(path)
    if suffix == ".docx":
        return _parse_docx(path)
    raise DocumentParseError(
        f"不支持的文档类型：{suffix or '无扩展名'}（仅支持 Markdown / TXT / PDF / Word .docx）"
    )


def document_meta(path: Path) -> tuple[str, str]:
    """轻量读取文档展示标题与来源 URL（列表页不解析 PDF/Word 正文）。"""
    suffix = path.suffix.lower()
    if suffix in {".md", ".markdown", ".txt"}:
        try:
            text = _clean_text(_read_text_file(path))
            meta, body = _split_front_matter(text)
            title = meta.get("title") or _first_heading(body) or path.stem
            return title, meta.get("url", "")
        except (OSError, DocumentParseError):
            return path.stem, ""
    return path.stem, ""


def _kind_for_path(path: Path) -> str:
    suffix = path.suffix.lower().lstrip(".")
    return "md" if suffix in {"md", "markdown"} else suffix


def _infer_keyword(text: str, table: tuple[tuple[str, tuple[str, ...]], ...], default: str) -> str:
    lowered = text.lower()
    for value, keywords in table:
        if any(keyword in lowered for keyword in keywords):
            return value
    return default


def _infer_category(source: str, meta: Mapping[str, str]) -> str:
    explicit = str(meta.get("category") or "").strip()
    if explicit:
        return explicit
    normalized = source.replace("\\", "/").lstrip("/")
    first = normalized.split("/", 1)[0].lower() if "/" in normalized else ""
    if first == "aliyun":
        return "aliyun"
    if first == "uploads":
        return "upload"
    return "general"


def _file_updated_at(path: Path, meta: Mapping[str, str]) -> str:
    explicit = (
        meta.get("updated_at")
        or meta.get("updated")
        or meta.get("last_modified")
        or ""
    ).strip()
    if explicit:
        return explicit
    try:
        timestamp = path.stat().st_mtime
    except OSError:
        timestamp = datetime.now(UTC).timestamp()
    return datetime.fromtimestamp(timestamp, tz=UTC).isoformat()


def document_metadata(
    path: Path,
    source: str | None = None,
    parsed: ParsedDocument | None = None,
    overrides: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """汇总文档完整元数据（front matter / 推断 / 上传覆盖 / 文件信息）。

    供入库切片写入 Milvus 标量字段、文档目录落库与列表展示复用。
    """
    rel_source = (source or path.name).replace("\\", "/")
    meta: dict[str, str] = {}
    title = ""
    url = ""
    sample_text = ""
    if parsed is not None:
        meta = dict(parsed.front_matter)
        title = parsed.title
        url = parsed.url
        sample_text = parsed.text
    elif path.suffix.lower() in {".md", ".markdown", ".txt"}:
        try:
            text = _clean_text(_read_text_file(path))
            front, body = _split_front_matter(text)
            meta = front
            title = meta.get("title") or _first_heading(body) or path.stem
            url = meta.get("url", "")
            sample_text = body
        except (OSError, DocumentParseError):
            title = path.stem
    title = title or path.stem
    overrides = overrides or {}
    hint_text = f"{path.name} {title} {sample_text[:2000]}"

    category = str(overrides.get("category") or meta.get("category") or "").strip()
    if not category:
        category = _infer_category(rel_source, meta)
    product = str(overrides.get("product") or meta.get("product") or "").strip()
    if not product:
        product = _infer_keyword(hint_text, _PRODUCT_KEYWORDS, "general")
    phase = str(overrides.get("phase") or meta.get("phase") or "").strip()
    if not phase:
        phase = _infer_keyword(hint_text, _PHASE_KEYWORDS, "general")
    override_tags = overrides.get("tags")
    if override_tags:
        tags = parse_tags(override_tags)
    else:
        tags = parse_tags(meta.get("tags", ""))
    try:
        size_bytes = path.stat().st_size
    except OSError:
        size_bytes = 0

    return {
        "doc_id": doc_id_for(rel_source),
        "source": rel_source,
        "name": path.name,
        "title": title,
        "doc_title": title,
        "url": url,
        "kind": _kind_for_path(path),
        "size_bytes": size_bytes,
        "category": category,
        "product": product,
        "phase": phase,
        "tags": list(tags),
        "updated_at": _file_updated_at(path, meta),
    }


def safe_upload_name(filename: str) -> str:
    """清洗上传文件名并校验扩展名，防止路径穿越与非法字符。"""
    raw = (filename or "").replace("\\", "/").rsplit("/", 1)[-1].strip()
    raw = re.sub(r"[\x00-\x1f\x7f]+", "", raw)
    original_suffix = Path(raw).suffix
    suffix = original_suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise DocumentParseError(
            f"不支持的文件类型：{suffix or '无扩展名'}（仅支持 Markdown / TXT / PDF / Word .docx）"
        )
    stem = raw[: -len(original_suffix)] if original_suffix else raw
    stem = _FILENAME_INVALID_RE.sub("_", stem).strip("._ ")
    stem = re.sub(r"_+", "_", stem)[:80].strip("._ ") or "document"
    return f"{stem}{suffix}"
