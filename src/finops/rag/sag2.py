"""SAG2 检索引擎适配：调用 `@zleap-ai/sag` CLI（BM25 + JEV 多跳检索）。

- fast 模式：本地 FTS5 检索，无需 Jev 凭据，可单独工作（不依赖 Milvus/Embedding）；
- deep 模式：调用 JEV 决策模型做多轮证据筛选与关键词扩展，需先 `sag config` 配置；
- CLI 不可用 / 超时 / 输出非法时统一抛 `Sag2Unavailable`，由上层按引擎决定降级或报错。
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from finops.core.config import get_settings

logger = logging.getLogger(__name__)

_READY_ROOTS: set[str] = set()
_LOCKS: dict[tuple[int, str], asyncio.Lock] = {}


class Sag2Unavailable(RuntimeError):
    """SAG2 CLI 不可用（未安装、未授权、超时、JEV 未配置或输出异常）。"""


def reset_state() -> None:
    """清理进程内就绪缓存（测试或切换知识库目录时调用）。"""
    _READY_ROOTS.clear()
    _LOCKS.clear()


def engine_info() -> dict[str, Any]:
    """返回当前 SAG2 配置摘要（不含任何凭据）。"""
    settings = get_settings()
    return {
        "engine": settings.rag_engine,
        "mode": settings.sag2_mode,
        "command": settings.sag2_command,
        "timeout": settings.sag2_timeout,
    }


def _command_argv(command: str) -> list[str]:
    """解析 CLI 命令；Windows 下 `.cmd`/`.bat` 需经 cmd.exe 启动。"""
    resolved = shutil.which(command) or command
    if os.name == "nt" and resolved.lower().endswith((".cmd", ".bat")):
        comspec = os.environ.get("COMSPEC") or "cmd.exe"
        return [comspec, "/d", "/c", resolved]
    return [resolved]


async def _run_cli(args: Sequence[str], *, timeout: float | None = None) -> str:
    settings = get_settings()
    command = settings.sag2_command.strip() or "sag"
    effective_timeout = float(timeout if timeout is not None else settings.sag2_timeout)
    env = os.environ.copy()
    env.setdefault("NO_COLOR", "1")
    data_dir = settings.sag2_data_dir.strip()
    if data_dir:
        env["SAG_DATA_DIR"] = data_dir
    argv = _command_argv(command)
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
        )
    except FileNotFoundError as exc:
        raise Sag2Unavailable(
            f"未找到 SAG2 CLI（{command}），请先安装："
            "npm install -g --registry=https://registry.npmjs.org @zleap-ai/sag@1.0.3"
        ) from exc
    except OSError as exc:
        raise Sag2Unavailable(f"无法启动 SAG2 CLI（{command}）：{exc}") from exc
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=effective_timeout)
    except TimeoutError:
        proc.kill()
        await proc.wait()
        raise Sag2Unavailable(f"SAG2 CLI 执行超时（>{effective_timeout:.0f}s）") from None
    out = stdout.decode("utf-8", errors="replace").strip()
    err = stderr.decode("utf-8", errors="replace").strip()
    if proc.returncode != 0:
        detail = err or out or f"exit code {proc.returncode}"
        raise Sag2Unavailable(f"SAG2 执行失败：{detail}")
    return out


def _parse_json_output(text: str) -> dict[str, Any]:
    candidate = text.strip()
    if not candidate:
        raise Sag2Unavailable("SAG2 CLI 未返回任何内容")
    parsed: Any = None
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError:
        for line in reversed(candidate.splitlines()):
            stripped = line.strip()
            if not stripped.startswith("{"):
                continue
            try:
                parsed = json.loads(stripped)
                break
            except json.JSONDecodeError:
                continue
    if not isinstance(parsed, dict):
        raise Sag2Unavailable(f"SAG2 CLI 输出不是合法 JSON：{candidate[:200]}")
    return parsed


async def _run_json(args: Sequence[str], *, timeout: float | None = None) -> dict[str, Any]:
    return _parse_json_output(await _run_cli(args, timeout=timeout))


def _is_ready(payload: Mapping[str, Any] | None) -> bool:
    if not payload:
        return False
    status = str(payload.get("index_status") or payload.get("status") or "").strip().lower()
    if status:
        return status in {"ready", "ok", "indexed", "success"}
    return bool(
        payload.get("cli_authorized")
        or payload.get("ready")
        or payload.get("indexed")
    )


def _lock_for(root: Path) -> asyncio.Lock:
    key = (id(asyncio.get_running_loop()), str(root))
    lock = _LOCKS.get(key)
    if lock is None:
        lock = asyncio.Lock()
        _LOCKS[key] = lock
    return lock


async def _enable_cli(timeout: float) -> None:
    await _run_cli(["config", "--enable"], timeout=timeout)


async def ensure_ready(knowledge_root: Path | None = None) -> Path:
    """确保知识目录已被 SAG2 索引且 CLI 接入已开启（进程内按目录缓存）。"""
    settings = get_settings()
    root = (knowledge_root or settings.knowledge_dir).resolve()
    if not root.is_dir():
        raise Sag2Unavailable(f"SAG2 知识目录不存在：{root}")
    cache_key = str(root)
    if cache_key in _READY_ROOTS:
        return root
    timeout = max(5.0, float(settings.sag2_timeout))
    async with _lock_for(root):
        if cache_key in _READY_ROOTS:
            return root
        checked: dict[str, Any] | None = None
        try:
            checked = await _run_json(["check", str(root)], timeout=timeout)
        except Sag2Unavailable as exc:
            logger.debug("SAG2 check 未就绪（将执行 add）: %s", exc)
        if not _is_ready(checked):
            try:
                payload = await _run_json(
                    ["add", str(root), "--types", "md,txt,pdf,docx"],
                    timeout=timeout,
                )
            except Sag2Unavailable as exc:
                message = str(exc)
                if "cli" in message.lower() or "接入" in message or "authorized" in message.lower():
                    await _enable_cli(timeout)
                    payload = await _run_json(
                        ["add", str(root), "--types", "md,txt,pdf,docx"],
                        timeout=timeout,
                    )
                else:
                    raise
            if payload.get("cli_authorized") is False:
                await _enable_cli(timeout)
                payload = await _run_json(
                    ["add", str(root), "--types", "md,txt,pdf,docx"],
                    timeout=timeout,
                )
            if not _is_ready(payload):
                raise Sag2Unavailable(f"SAG2 索引未就绪：{payload}")
        _READY_ROOTS.add(cache_key)
    return root


async def search(
    query: str,
    top_k: int = 20,
    *,
    knowledge_root: Path | None = None,
) -> list[dict[str, Any]]:
    """调用 SAG2 CLI 检索知识目录，返回按名次排序的证据条目。"""
    settings = get_settings()
    root = await ensure_ready(knowledge_root)
    timeout = max(5.0, float(settings.sag2_timeout))
    args = [
        query,
        str(root),
        "--mode",
        settings.sag2_mode,
        "-m",
        str(max(1, int(top_k))),
        "--timeout",
        str(int(timeout)),
        "--json",
    ]
    payload = await _run_json(args, timeout=timeout + 10.0)
    raw_results = payload.get("results")
    if not isinstance(raw_results, list):
        raw_results = []
    hits: list[dict[str, Any]] = []
    for rank, item in enumerate(raw_results, start=1):
        if not isinstance(item, Mapping):
            continue
        hits.append(
            {
                "rank": rank,
                "path": str(item.get("path") or ""),
                "absolute_path": str(item.get("absolute_path") or ""),
                "start_line": item.get("start_line"),
                "end_line": item.get("end_line"),
                "heading": str(item.get("heading") or ""),
                "content": str(item.get("content") or ""),
                "truncated": bool(item.get("truncated", False)),
            }
        )
    return hits[: max(1, int(top_k))]


__all__ = ["Sag2Unavailable", "engine_info", "ensure_ready", "reset_state", "search"]
