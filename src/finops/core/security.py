"""API Key 鉴权依赖（X-API-Key 请求头）与凭据掩码工具。"""

from __future__ import annotations

import secrets

from fastapi import Header

from finops.core.config import get_settings
from finops.core.errors import AppError


def mask_secret(value: str | None, prefix: int = 7, suffix: int = 4) -> str:
    """凭据掩码：保留前 prefix 位与后 suffix 位，其余用省略号替代；过短则全掩。"""
    text = (value or "").strip()
    if not text:
        return ""
    if len(text) <= prefix + suffix:
        return "***"
    return f"{text[:prefix]}…{text[-suffix:]}"


async def require_api_key(x_api_key: str = Header(default="")) -> None:
    """校验请求头中的 API Key。

    开发环境（api_key 保持 change-me）放行，便于本地联调；生产必须配置真实 Key。
    """
    expected = get_settings().api_key
    if not expected or expected == "change-me":
        return
    if not secrets.compare_digest(x_api_key, expected):
        raise AppError("UNAUTHORIZED", "API Key 缺失或错误", http_status=401)
