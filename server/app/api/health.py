"""健康检查接口（docs/04 §2）。

前端启动时调用，判断后端是否就绪、大模型是否已配置。
"""

from fastapi import APIRouter

from app.core.app_config import load_app_config
from app.core.config import settings
from app.core.response import api_success
from app.core.schemas import CamelModel

router = APIRouter(tags=["健康检查"])


class HealthData(CamelModel):
    """健康检查返回。"""

    status: str
    version: str
    llm_configured: bool
    exec_verify_mode: str


@router.get("/health", summary="健康检查")
def health():
    """返回服务状态、版本、是否配置大模型、当前试跑档位。"""
    config = load_app_config()
    return api_success(
        HealthData(
            status="UP",
            version=settings.app_version,
            llm_configured=settings.llm_configured,
            exec_verify_mode=config.get("exec_verify_mode", settings.exec_verify_mode),
        )
    )
