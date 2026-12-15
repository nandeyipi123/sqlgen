"""SQL 问题审查闭环：用户标记错误/不满意回答，管理员处理并沉淀范例。

Revision ID: 0008_sql_review
Revises: 0007_column_code_type
Create Date: 2026-11-14
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = "0008_sql_review"
down_revision = "0007_column_code_type"
branch_labels = None
depends_on = None

TABLE_KW = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}
NOW = sa.text("CURRENT_TIMESTAMP")
NOW_ON_UPDATE = sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")


def upgrade() -> None:
    op.create_table(
        "t_sql_review",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("ds_id", sa.BigInteger(), nullable=False, comment="归属知识库 id"),
        sa.Column("session_id", sa.BigInteger(), nullable=True, comment="会话 id"),
        sa.Column("message_id", sa.BigInteger(), nullable=False, comment="助手消息 id（唯一）"),
        sa.Column("question", sa.String(2048), nullable=False, comment="用户原问题快照"),
        sa.Column("generated_sql", mysql.MEDIUMTEXT(), nullable=True, comment="当时生成的 SQL 快照"),
        sa.Column("tables_used", sa.JSON(), nullable=True, comment="当时用到的表快照"),
        sa.Column("exec_status", sa.String(16), nullable=True, comment="当时试跑状态快照"),
        sa.Column("exec_error", sa.String(1024), nullable=True, comment="当时试跑报错快照"),
        sa.Column("issue_types", sa.JSON(), nullable=True, comment="问题类型标签数组"),
        sa.Column("user_note", sa.Text(), nullable=False, comment="必填：具体错在哪里/期望结果"),
        sa.Column("reporter_name", sa.String(64), nullable=False, comment="提交人"),
        sa.Column(
            "status",
            sa.String(16),
            nullable=False,
            server_default=sa.text("'PENDING'"),
            comment="PENDING/RESOLVED/IGNORED",
        ),
        sa.Column("resolution_types", sa.JSON(), nullable=True, comment="处理方式标签数组"),
        sa.Column("resolution_note", sa.Text(), nullable=True, comment="管理员处理备注"),
        sa.Column("corrected_sql", mysql.MEDIUMTEXT(), nullable=True, comment="管理员修正后的正确 SQL"),
        sa.Column("example_id", sa.BigInteger(), nullable=True, comment="已沉淀到范例库的 id"),
        sa.Column("resolved_by", sa.String(64), nullable=True, comment="处理人"),
        sa.Column("resolved_at", sa.DateTime(), nullable=True, comment="处理时间"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=NOW, comment="创建时间"),
        sa.Column(
            "updated_at",
            sa.DateTime(),
            nullable=False,
            server_default=NOW_ON_UPDATE,
            comment="更新时间",
        ),
        sa.UniqueConstraint("message_id", name="uk_sql_review_message_id"),
        comment="SQL 问题审查",
        **TABLE_KW,
    )
    op.create_index(
        "idx_sql_review_ds_status_created",
        "t_sql_review",
        ["ds_id", "status", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("idx_sql_review_ds_status_created", table_name="t_sql_review")
    op.drop_table("t_sql_review")
