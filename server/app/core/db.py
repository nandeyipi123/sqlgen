"""数据库连接：两个引擎、一个 ORM 基类。

- 平台库（sqlgen，读写）：系统自己的配置、字典、会话、LLM 日志
- 业务库（demo_marketing，只读）：被查询的营销库，只允许 SELECT
"""

from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    """所有 ORM 模型的基类。"""


# ---------- 平台库：读写，连接池小一点就够（十几人规模） ----------
platform_engine = create_engine(
    settings.db_platform_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=5,
)

# 每个请求用一个独立 Session，用完即关
PlatformSession = sessionmaker(bind=platform_engine, autoflush=False, expire_on_commit=False)


# ---------- 业务库：只读，连接池固定 2 个，读超时 10 秒 ----------
ro_engine = create_engine(
    settings.db_ro_url,
    pool_pre_ping=True,
    pool_size=2,
    max_overflow=0,
    connect_args={"read_timeout": settings.db_ro_read_timeout},
)


def get_db() -> Iterator[Session]:
    """FastAPI 依赖：为每个请求提供平台库会话，请求结束自动关闭。"""
    db = PlatformSession()
    try:
        yield db
    finally:
        db.close()
