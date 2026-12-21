"""FastAPI 应用入口。"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.responses import Response
from starlette.types import Scope

from finops.api.v1 import api_router
from finops.core.config import PROJECT_ROOT, get_settings
from finops.core.errors import register_exception_handlers
from finops.core.logging import configure_logging


class NoCacheStaticFiles(StaticFiles):
    """静态资源带 Cache-Control: no-cache，浏览器每次向服务端校验 ETag。

    否则发版后浏览器可能沿用旧版前端 JS（旧默认窗口/旧文案），
    与新版后端策略混在一起造成“数据为空”的假象。
    """

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    configure_logging(settings.log_level)
    from finops.composition.container import analysis_run_service
    from finops.db.sqlite.session import init_db

    init_db()
    stale = analysis_run_service().recover_stale_runs()
    if stale:
        import logging

        logging.getLogger(__name__).warning("已将 %d 个中断的分析任务标记为失败", stale)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="FinOps Agent",
        description="阿里云 FinOps 智能成本分析系统：账单 / 资源 / 标签分账 / RAG / Agent 编排",
        version="0.1.3",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    app.include_router(api_router, prefix="/api/v1")

    @app.get("/healthz", tags=["health"])
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    # 静态看板：与 API 同源，免构建、免 Node 运行时；必须最后挂载以免遮蔽路由
    frontend_dir = PROJECT_ROOT / "frontend"
    if frontend_dir.is_dir():
        app.mount("/", NoCacheStaticFiles(directory=frontend_dir, html=True), name="frontend")

    return app


app = create_app()
