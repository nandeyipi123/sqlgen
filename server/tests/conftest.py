"""pytest 公共配置。

测试直接连本机 MySQL：
- 测试开始前自动执行 `alembic upgrade head`，保证 11 张表 + 种子数据存在
- 用 TestClient 调用接口（会触发应用启动流程）
"""

import sys
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parents[1]
# 让 tests/ 也能 import app 包
sys.path.insert(0, str(SERVER_DIR))

from app.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def prepare_database():
    """整个测试会话开始前把数据库迁移到最新（幂等）。"""
    alembic_config = Config(str(SERVER_DIR / "alembic.ini"))
    alembic_config.set_main_option("script_location", str(SERVER_DIR / "alembic"))
    command.upgrade(alembic_config, "head")
    yield


@pytest.fixture()
def client():
    """FastAPI 测试客户端（带启动/停止生命周期）。"""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def knowledge_ready():
    """知识库（表/字段/枚举）已导入时返回 schema 上下文；否则跳过相关测试。"""
    from app.services.schema_context import schema_context

    schema_context.refresh()
    if not schema_context.get_whitelist():
        pytest.skip("知识库未导入（t_table_dict 为空），跳过依赖 schema 的测试")
    return schema_context


@pytest.fixture()
def set_exec_verify_mode():
    """临时修改 t_app_config 里的试跑档位，测试结束后恢复 AUTO。"""
    from app.core.db import PlatformSession
    from app.models import AppConfig

    def _set(mode: str) -> None:
        with PlatformSession() as db:
            row = db.get(AppConfig, "exec_verify_mode")
            assert row is not None, "t_app_config 未初始化，请先执行 alembic upgrade head"
            row.config_value = mode
            db.commit()

    yield _set

    with PlatformSession() as db:
        row = db.get(AppConfig, "exec_verify_mode")
        if row is not None:
            row.config_value = "AUTO"
            db.commit()
