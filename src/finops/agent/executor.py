"""工具执行器：参数校验、超时控制、单次重试与结果序列化。"""

from __future__ import annotations

import asyncio
import logging
from time import perf_counter
from typing import Any

from pydantic import ValidationError

from finops.agent.schemas import PlanStep, ToolResult
from finops.skills import registry
from finops.skills.base import SkillError

logger = logging.getLogger(__name__)

TIMEOUT_SECONDS = 20.0
MAX_RETRIES = 1


def _elapsed_ms(start: float) -> int:
    return int((perf_counter() - start) * 1000)


def _serialize(output: Any) -> dict[str, Any]:
    if hasattr(output, "model_dump"):
        return output.model_dump(mode="json")
    if isinstance(output, dict):
        return output
    return {"result": output}


async def execute(step: PlanStep) -> ToolResult:
    start = perf_counter()
    try:
        skill = registry.get(step.skill)
    except SkillError as exc:
        return ToolResult(
            skill=step.skill,
            ok=False,
            input=step.input,
            error_code=exc.code,
            error=exc.message,
            elapsed_ms=_elapsed_ms(start),
        )

    try:
        payload = skill.input_model.model_validate(step.input)
    except ValidationError as exc:
        errors = exc.errors()
        if errors:
            first = errors[0]
            location = ".".join(str(part) for part in first["loc"])
            message = first["msg"]
        else:
            location = ""
            message = "参数校验失败"
        return ToolResult(
            skill=step.skill,
            ok=False,
            input=step.input,
            error_code="INVALID_INPUT",
            error=f"{location}: {message}".lstrip(": "),
            elapsed_ms=_elapsed_ms(start),
        )

    failure: ToolResult | None = None
    for attempt in range(MAX_RETRIES + 1):
        try:
            output = await asyncio.wait_for(skill.run(payload), timeout=TIMEOUT_SECONDS)
            return ToolResult(
                skill=step.skill,
                ok=True,
                input=step.input,
                output=_serialize(output),
                elapsed_ms=_elapsed_ms(start),
            )
        except SkillError as exc:
            return ToolResult(
                skill=step.skill,
                ok=False,
                input=step.input,
                error_code=exc.code,
                error=exc.message,
                elapsed_ms=_elapsed_ms(start),
            )
        except TimeoutError:
            failure = ToolResult(
                skill=step.skill,
                ok=False,
                input=step.input,
                error_code="TOOL_TIMEOUT",
                error=f"{step.skill} 执行超时（>{TIMEOUT_SECONDS:.0f}s）",
                elapsed_ms=_elapsed_ms(start),
            )
            logger.warning("skill %s 执行超时（第 %d 次）", step.skill, attempt + 1)
        except Exception as exc:  # noqa: BLE001 - 上游异常需转为结构化结果
            failure = ToolResult(
                skill=step.skill,
                ok=False,
                input=step.input,
                error_code="UPSTREAM_ERROR",
                error=f"{type(exc).__name__}: {exc}",
                elapsed_ms=_elapsed_ms(start),
            )
            logger.exception("skill %s 执行失败（第 %d 次）", step.skill, attempt + 1)

    return failure or ToolResult(skill=step.skill, ok=False, input=step.input)
