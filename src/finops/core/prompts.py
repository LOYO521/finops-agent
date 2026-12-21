"""提示词加载器：prompts/ 下的 Markdown 以点路径引用，如 "tasks/plan"。"""

from __future__ import annotations

from functools import lru_cache

from finops.core.config import PROJECT_ROOT
from finops.core.errors import AppError

PROMPTS_DIR = PROJECT_ROOT / "prompts"


@lru_cache(maxsize=64)
def load_prompt(name: str) -> str:
    """读取 prompts/<name>.md，禁止路径穿越。"""
    path = (PROMPTS_DIR / f"{name}.md").resolve()
    if PROMPTS_DIR.resolve() not in path.parents:
        raise AppError("INVALID_PROMPT", f"非法提示词路径: {name}", http_status=500)
    if not path.is_file():
        raise AppError("PROMPT_NOT_FOUND", f"提示词不存在: {name}", http_status=500)
    return path.read_text(encoding="utf-8")


def render_prompt(name: str, **variables: str) -> str:
    """读取提示词并替换 {{variable}} 占位符。"""
    text = load_prompt(name)
    for key, value in variables.items():
        text = text.replace("{{" + key + "}}", value)
    return text
