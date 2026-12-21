"""系统配置读取：t_app_config 表（键值对）。

读取顺序：数据库优先，.env 兜底。
这样管理员在后台改了配置立即生效，而第一次启动（表还没数据）时也不会崩。
"""

import logging

from sqlalchemy import select

from app.core.config import settings
from app.core.db import PlatformSession
from app.models import AppConfig

logger = logging.getLogger(__name__)

# 表里没有对应键时使用的默认值（来自 .env）
DEFAULT_CONFIG: dict[str, str] = {
    "exec_verify_mode": settings.exec_verify_mode,
    "daily_token_budget": str(settings.daily_token_budget),
    "llm_model": settings.llm_model,
    "llm_base_url": settings.llm_base_url,
    "app_title": "电力营销 SQL 助手",
}


def load_app_config() -> dict[str, str]:
    """读出所有配置项。

    读数据库失败时不抛异常，降级用 .env 默认值（保证服务不因配置表不可用而拒绝服务）。
    """
    merged = dict(DEFAULT_CONFIG)
    try:
        with PlatformSession() as db:
            rows = db.scalars(select(AppConfig)).all()
            for row in rows:
                merged[row.config_key] = row.config_value
    except Exception:  # noqa: BLE001 - 配置读取失败必须降级，不能拖垮接口
        logger.warning("读取 t_app_config 失败，本次使用 .env 默认配置", exc_info=True)
    return merged


def get_config_value(key: str, default: str = "") -> str:
    """读单个配置项。"""
    return load_app_config().get(key, default)


def get_config_int(key: str, default: int = 0) -> int:
    """读单个整数配置项；值不合法时用默认值。"""
    raw = get_config_value(key, "")
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default
