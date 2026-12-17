"""FastAPI 应用入口。

职责：CORS、统一异常处理、请求日志、路由注册。
启动命令（在 server/ 目录）：uv run uvicorn app.main:app --reload --port 8080
"""

import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import (
    admin_datasource,
    admin_example,
    admin_knowledge,
    admin_org,
    admin_review,
    admin_system,
    auth,
    chat,
    health,
    kb,
)
from app.api import dict as dict_router
from app.core.config import settings
from app.core.db import PlatformSession, ro_engine
from app.core.errors import BizError
from app.core.response import api_response
from app.services import datasource_service, schema_context
from app.services.exec_verifier import check_read_only

# 日志格式：时间 级别 [模块] 内容（中文日志方便甲方排查）
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """启动/停止时的动作。连不上数据库只记警告，不让服务起不来。"""
    logger.info("%s v%s 启动", settings.app_name, settings.app_version)
    if settings.llm_configured:
        logger.info("大模型：已配置 API Key（model=%s）", settings.llm_model)
    else:
        logger.warning("大模型：未配置 DEEPSEEK_API_KEY，生成功能不可用（其它接口正常）")
    _check_platform_db()
    _check_readonly_db()
    _load_schema_context()
    yield
    datasource_service.dispose_all_business_engines()
    logger.info("服务已停止")


def _load_schema_context() -> None:
    """启动时把 schema 字典加载进内存（失败只告警，不让服务起不来）。"""
    try:
        schema_context.schema_context.refresh()
    except Exception as exc:  # noqa: BLE001
        logger.warning("加载 schema 知识库失败：%s（生成质量会下降，请检查 t_table_dict 等表）", exc)


def _check_platform_db() -> None:
    """检查平台库（sqlgen）是否可连。"""
    try:
        with PlatformSession() as db:
            db.execute(text("SELECT 1"))
        logger.info("平台库连接正常")
    except Exception as exc:  # noqa: BLE001 - 启动检查只提示，不阻断
        logger.warning("平台库连接失败：%s（请确认 MySQL 已启动）", exc)


def _check_readonly_db() -> None:
    """检查业务只读库（demo_marketing）是否可连，并做只读权限自检。"""
    try:
        with ro_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("业务只读库连接正常")
    except Exception as exc:  # noqa: BLE001
        logger.warning("业务只读库连接失败：%s（试跑验证将不可用）", exc)
        return
    check_read_only()


def create_app() -> FastAPI:
    """创建 FastAPI 实例并装配中间件、异常处理、路由。"""
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description="运维人员用一句中文描述要什么数据，系统生成 SQL、只读试跑验证并返回结果。",
        lifespan=lifespan,
    )

    # 跨域：允许前端开发服务器访问（地址在 .env 的 CORS_ORIGINS）
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 请求日志：每个请求一行，便于排查"为什么慢/为什么 500"
    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - started) * 1000
        logger.info(
            "%s %s -> %s（%.1f ms）",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response

    _register_exception_handlers(app)

    # 所有接口统一 /api 前缀
    app.include_router(health.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(chat.router, prefix="/api")
    app.include_router(kb.router, prefix="/api")
    # 管理端（需要 adminToken）
    app.include_router(admin_datasource.router, prefix="/api")
    app.include_router(admin_knowledge.router, prefix="/api")
    app.include_router(admin_org.router, prefix="/api")
    app.include_router(admin_example.router, prefix="/api")
    app.include_router(admin_review.router, prefix="/api")
    app.include_router(admin_system.router, prefix="/api")
    # 前台只读字典（需要 userToken）
    app.include_router(dict_router.router, prefix="/api")
    return app


def _register_exception_handlers(app: FastAPI) -> None:
    """把各种异常统一转成 {code,msg,data} 响应体。"""

    @app.exception_handler(BizError)
    async def handle_biz_error(request: Request, exc: BizError):
        """业务异常：按契约返回对应 code。"""
        return api_response(code=exc.code, msg=exc.msg, http_status=exc.http_status)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        """参数校验失败：返回 code=400 和中文提示。"""
        errors = exc.errors()
        if not errors:
            return api_response(code=400, msg="参数校验失败，请检查请求参数")
        first = errors[0]
        # 请求体不是合法 JSON（loc 里是字符位置，不适合展示给用户）
        if first.get("type") in ("json_invalid", "body"):
            return api_response(code=400, msg="请求体不是合法的 JSON，请检查参数格式")
        # loc 形如 ("body", "operatorName")，去掉 body 后拼给用户看
        location = [part for part in first.get("loc", []) if part != "body"]
        if location and not isinstance(location[0], int):
            return api_response(code=400, msg="参数校验失败：" + ".".join(str(p) for p in location))
        return api_response(code=400, msg="参数校验失败，请检查请求参数")

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        """HTTP 异常：401/403 保持原状态码，其它按契约返回。"""
        if exc.status_code == 401:
            return api_response(code=401, msg="未登录或登录已过期，请重新登录", http_status=401)
        if exc.status_code == 403:
            return api_response(code=403, msg="无权限访问该接口", http_status=403)
        if exc.status_code == 404:
            return api_response(code=400, msg=f"接口不存在：{request.url.path}", http_status=404)
        if exc.status_code == 405:
            return api_response(code=400, msg=f"请求方法不被允许：{request.method}", http_status=405)
        return api_response(code=400, msg=str(exc.detail), http_status=exc.status_code)

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        """兜底：未预料的异常统一返回 code=500，并打印堆栈方便排查。"""
        logger.exception("未处理异常：%s %s", request.method, request.url.path)
        return api_response(code=500, msg="服务端异常，请稍后重试")


app = create_app()
