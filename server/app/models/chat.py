"""对话类表：会话、会话消息。

字段与 docs/08-数据库DDL.sql 逐字对应。
一次问答 = 1 条 USER 消息 + 1 条 ASSISTANT 消息。
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.mysql import MEDIUMTEXT, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class ChatSession(Base):
    """会话：一次连续对话。"""

    __tablename__ = "t_chat_session"
    __table_args__ = (
        Index("idx_op", "operator_name", "created_at"),
        {"comment": "会话"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ds_id: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default=text("1"), comment="会话绑定的知识库"
    )
    title: Mapped[str | None] = mapped_column(String(255), default=None, comment="首问截断")
    operator_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="使用人姓名")
    message_count: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("0"), comment="消息数"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("CURRENT_TIMESTAMP"), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
        comment="更新时间",
    )


class ChatMessage(Base):
    """会话消息：USER 存问题原文，ASSISTANT 存生成的 SQL + 试跑结果。"""

    __tablename__ = "t_chat_message"
    __table_args__ = (
        Index("idx_session", "session_id", "id"),
        {"comment": "会话消息"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="会话 id")
    role: Mapped[str] = mapped_column(String(16), nullable=False, comment="USER / ASSISTANT")
    operator_name: Mapped[str | None] = mapped_column(String(64), default=None, comment="使用人姓名")
    question: Mapped[str | None] = mapped_column(
        String(2048), default=None, comment="USER 消息的问题原文"
    )
    sql_text: Mapped[str | None] = mapped_column(MEDIUMTEXT, default=None, comment="生成的 SQL 原文")
    explain: Mapped[str | None] = mapped_column(Text, default=None, comment="口径解释")
    assumptions: Mapped[list | None] = mapped_column(
        JSON, default=None, comment="模型的假设（JSON 数组）"
    )
    tables_used: Mapped[list | None] = mapped_column(
        JSON, default=None, comment="用到的表（JSON 数组）"
    )
    confidence: Mapped[Decimal | None] = mapped_column(
        Numeric(3, 2), default=None, comment="模型置信度 0~1"
    )
    exec_status: Mapped[str | None] = mapped_column(
        String(16), default=None, comment="OK/ERROR/SKIPPED/UNVERIFIED"
    )
    exec_error: Mapped[str | None] = mapped_column(String(1024), default=None, comment="试跑失败原因")
    row_count: Mapped[int | None] = mapped_column(BigInteger, default=None, comment="返回行数（最多 2000）")
    columns_json: Mapped[list | None] = mapped_column(
        JSON, default=None, comment="结果列名数组"
    )
    rows_preview: Mapped[list | None] = mapped_column(
        JSON, default=None, comment="前 10 行二维数组"
    )
    repair_rounds: Mapped[int] = mapped_column(
        TINYINT, nullable=False, server_default=text("0"), comment="修复轮数"
    )
    prompt_tokens: Mapped[int | None] = mapped_column(Integer, default=None, comment="本次问答输入 tokens")
    completion_tokens: Mapped[int | None] = mapped_column(Integer, default=None, comment="本次问答输出 tokens")
    elapsed_ms: Mapped[int | None] = mapped_column(Integer, default=None, comment="总耗时（毫秒）")
    cost: Mapped[Decimal | None] = mapped_column(
        Numeric(10, 6), default=None, comment="估算费用（元）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=text("CURRENT_TIMESTAMP"), comment="创建时间"
    )


class SqlReview(Base):
    """SQL 问题审查：用户标记错误/不满意回答，管理员处理并沉淀范例。"""

    __tablename__ = "t_sql_review"
    __table_args__ = (
        UniqueConstraint("message_id", name="uk_sql_review_message_id"),
        Index("idx_sql_review_ds_status_created", "ds_id", "status", "created_at"),
        {"comment": "SQL 问题审查"},
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    ds_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="归属知识库 id")
    session_id: Mapped[int | None] = mapped_column(BigInteger, default=None, comment="会话 id")
    message_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment="助手消息 id（唯一）")
    question: Mapped[str] = mapped_column(
        String(2048), nullable=False, comment="用户原问题快照"
    )
    generated_sql: Mapped[str | None] = mapped_column(
        MEDIUMTEXT, default=None, comment="当时生成的 SQL 快照"
    )
    tables_used: Mapped[list | None] = mapped_column(
        JSON, default=None, comment="当时用到的表快照"
    )
    exec_status: Mapped[str | None] = mapped_column(
        String(16), default=None, comment="当时试跑状态快照"
    )
    exec_error: Mapped[str | None] = mapped_column(
        String(1024), default=None, comment="当时试跑报错快照"
    )
    issue_types: Mapped[list | None] = mapped_column(
        JSON, default=None, comment="问题类型标签数组"
    )
    user_note: Mapped[str] = mapped_column(
        Text, nullable=False, comment="必填：具体错在哪里/期望结果"
    )
    reporter_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="提交人")
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        server_default=text("'PENDING'"),
        comment="PENDING/RESOLVED/IGNORED",
    )
    resolution_types: Mapped[list | None] = mapped_column(
        JSON, default=None, comment="处理方式标签数组"
    )
    resolution_note: Mapped[str | None] = mapped_column(
        Text, default=None, comment="管理员处理备注"
    )
    corrected_sql: Mapped[str | None] = mapped_column(
        MEDIUMTEXT, default=None, comment="管理员修正后的正确 SQL"
    )
    example_id: Mapped[int | None] = mapped_column(
        BigInteger, default=None, comment="已沉淀到范例库的 id"
    )
    resolved_by: Mapped[str | None] = mapped_column(
        String(64), default=None, comment="处理人"
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime, default=None, comment="处理时间"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=text("CURRENT_TIMESTAMP"), comment="创建时间"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP"),
        comment="更新时间",
    )
