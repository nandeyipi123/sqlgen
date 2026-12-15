"""系统类表：系统配置、业务库数据源、LLM 调用日志、提示词模板。

字段与 docs/08-数据库DDL.sql 逐字对应。
"""

from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Integer, Numeric, String, text
from sqlalchemy.dialects.mysql import MEDIUMTEXT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class AppConfig(Base):
    """系统配置：键值对模型，加配置项不用改表结构。"""

    __tablename__ = "t_app_config"
    __table_args__ = {"comment": "系统配置"}

    config_key: Mapped[str] = mapped_column(String(64), primary_key=True, comment="配置键")
    config_value: Mapped[str] = mapped_column(String(1024), nullable=False, comment="配置值")
    remark: Mapped[str | None] = mapped_column(String(255), default=None, comment="说明")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
        comment="更新时间",
    )


class Datasource(Base):
    """业务库数据源（营销系统只读连接）。"""

    __tablename__ = "t_datasource"
    __table_args__ = {"comment": "业务库数据源"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64), nullable=False, comment="数据源名称，如 本地示例库")
    db_type: Mapped[str] = mapped_column(
        String(16), nullable=False, server_default="mysql", comment="数据库类型"
    )
    jdbc_url: Mapped[str] = mapped_column(String(512), nullable=False, comment="连接串（密码用 *** 占位）")
    username: Mapped[str] = mapped_column(String(64), nullable=False, comment="连接账号")
    password_enc: Mapped[str] = mapped_column(
        String(255), nullable=False, comment="加密后的密码（M3 实现 Fernet 加解密；M1 可明文占位）"
    )
    db_schema: Mapped[str] = mapped_column(
        String(64), nullable=False, comment="业务库名，用于读 information_schema"
    )
    read_only_checked: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("0"), comment="是否已校验只读权限"
    )
    is_default: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("0"), comment="是否默认数据源"
    )
    display_name: Mapped[str | None] = mapped_column(
        String(64), default=None, comment="界面显示名，如 营销库"
    )
    sort_no: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0"), comment="排序号"
    )
    enabled: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("1"), comment="是否启用"
    )
    exec_verify_mode: Mapped[str | None] = mapped_column(
        String(16),
        default=None,
        comment="库级试跑档位 AUTO/SCHEMA/MANUAL/OFF；NULL=继承全局",
    )
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime, default=None, comment="上次同步时间")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("CURRENT_TIMESTAMP"), comment="创建时间"
    )


class LlmCallLog(Base):
    """LLM 调用日志：成本核算 + 降级依据。每次调用必写一条。"""

    __tablename__ = "t_llm_call_log"
    __table_args__ = {"comment": "LLM 调用日志"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int | None] = mapped_column(BigInteger, default=None, comment="关联会话")
    message_id: Mapped[int | None] = mapped_column(BigInteger, default=None, comment="关联消息")
    call_type: Mapped[str | None] = mapped_column(
        String(16), default=None, comment="GENERATE/REPAIR/NAMING/ENUM_LABELING/EXAMPLE_DESCRIBE"
    )
    model: Mapped[str | None] = mapped_column(String(64), default=None, comment="模型名")
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, default=None, comment="输入 tokens")
    completion_tokens: Mapped[int | None] = mapped_column(Integer, default=None, comment="输出 tokens")
    total_tokens: Mapped[int | None] = mapped_column(Integer, default=None, comment="合计 tokens")
    cost: Mapped[float | None] = mapped_column(Numeric(10, 6), default=None, comment="估算费用（元）")
    elapsed_ms: Mapped[int | None] = mapped_column(Integer, default=None, comment="耗时（毫秒）")
    ok: Mapped[int] = mapped_column(TINYINT, nullable=False, server_default=text("1"), comment="是否成功")
    error_msg: Mapped[str | None] = mapped_column(String(512), default=None, comment="失败原因")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("CURRENT_TIMESTAMP"), comment="调用时间"
    )


class PromptTemplate(Base):
    """提示词模板：改提示词不用改代码、不用重启。"""

    __tablename__ = "t_prompt_template"
    __table_args__ = {"comment": "提示词模板"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(
        String(32), nullable=False, unique=True, comment="GENERATE/REPAIR/COLUMN_NAMING/ENUM_LABELING/EXAMPLE_DESCRIBE"
    )
    content: Mapped[str] = mapped_column(MEDIUMTEXT, nullable=False, comment="提示词正文")
    remark: Mapped[str | None] = mapped_column(String(255), default=None, comment="说明")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
        comment="更新时间",
    )
