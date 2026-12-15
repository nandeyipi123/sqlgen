"""Alembic 运行环境：从 app.core.config 读取平台库连接串。

这样 .env 里改一次地址就够了，不用同步改 alembic.ini。
"""

import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# 让 alembic 能 import 到 server/app（把 server/ 加入模块搜索路径）
SERVER_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER_DIR))

from app import models  # noqa: E402,F401  导入即注册全部模型
from app.core.config import settings  # noqa: E402
from app.core.db import Base  # noqa: E402

# Alembic 的 Config 对象，提供对 .ini 文件的访问
config = context.config

# 配置日志（使用 alembic.ini 里的 logging 段）
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 数据库连接串：以 .env 为准
config.set_main_option("sqlalchemy.url", settings.db_platform_url)

# 模型的元数据，供 autogenerate 使用
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """离线模式：只生成 SQL，不连数据库。"""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：连上数据库执行迁移。"""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
