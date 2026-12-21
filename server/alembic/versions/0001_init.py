"""建 11 张平台库表。

依据：docs/08-数据库DDL.sql（唯一事实来源），字段名 / 类型 / 索引逐字对应。
故意不建的 v1 遗留表：t_template / t_category / t_favorite / t_generate_log。

Revision ID: 0001_init
Revises:
Create Date: 2026-11-12
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None

# 所有表统一：InnoDB + utf8mb4
TABLE_KW = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}

NOW = sa.text("CURRENT_TIMESTAMP")
NOW_ON_UPDATE = sa.text("CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP")


def upgrade() -> None:
    """按 DDL 顺序建表（表之间没有外键，顺序只为可读）。"""

    # ---------------------------------------------------------
    # 1. 系统配置（键值对模型，便于扩展）
    # ---------------------------------------------------------
    op.create_table(
        "t_app_config",
        sa.Column("config_key", sa.String(64), primary_key=True, nullable=False, comment="配置键"),
        sa.Column("config_value", sa.String(1024), nullable=False, comment="配置值"),
        sa.Column("remark", sa.String(255), nullable=True, comment="说明"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=NOW_ON_UPDATE, comment="更新时间"),
        comment="系统配置",
        **TABLE_KW,
    )

    # ---------------------------------------------------------
    # 2. 业务库数据源（营销系统只读连接）
    # ---------------------------------------------------------
    op.create_table(
        "t_datasource",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("name", sa.String(64), nullable=False, comment="数据源名称，如 本地示例库"),
        sa.Column("db_type", sa.String(16), nullable=False, server_default=sa.text("'mysql'"), comment="数据库类型"),
        sa.Column("jdbc_url", sa.String(512), nullable=False, comment="连接串（密码用 *** 占位）"),
        sa.Column("username", sa.String(64), nullable=False, comment="连接账号"),
        sa.Column("password_enc", sa.String(255), nullable=False, comment="加密后的密码（M3 实现 Fernet 加解密；M1 可明文占位）"),
        sa.Column("db_schema", sa.String(64), nullable=False, comment="业务库名，用于读 information_schema"),
        sa.Column("read_only_checked", mysql.TINYINT(), nullable=False, server_default=sa.text("0"), comment="是否已校验只读权限"),
        sa.Column("is_default", mysql.TINYINT(), nullable=False, server_default=sa.text("0"), comment="是否默认数据源"),
        sa.Column("last_sync_at", sa.DateTime(), nullable=True, comment="上次同步时间"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=NOW, comment="创建时间"),
        comment="业务库数据源",
        **TABLE_KW,
    )

    # ---------------------------------------------------------
    # 3. 表字典
    # ---------------------------------------------------------
    op.create_table(
        "t_table_dict",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("ds_id", sa.BigInteger(), nullable=False, comment="数据源 id"),
        sa.Column("table_name", sa.String(128), nullable=False, comment="库里的表名"),
        sa.Column("table_comment", sa.String(512), nullable=True, comment="库里原始注释（真实库多为空）"),
        sa.Column("business_name", sa.String(255), nullable=True, comment="中文名（AI 建议或人工填）"),
        sa.Column("column_count", sa.Integer(), nullable=True, comment="字段数"),
        sa.Column("is_common", mysql.TINYINT(), nullable=False, server_default=sa.text("0"), comment="常用表，注入 prompt 时优先"),
        sa.Column("sync_at", sa.DateTime(), nullable=False, server_default=NOW, comment="同步时间"),
        sa.UniqueConstraint("ds_id", "table_name", name="uk_ds_tbl"),
        comment="表字典",
        **TABLE_KW,
    )
    op.create_index("idx_tbl_name", "t_table_dict", ["table_name"])

    # ---------------------------------------------------------
    # 4. 字段字典
    # ---------------------------------------------------------
    op.create_table(
        "t_column_dict",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("ds_id", sa.BigInteger(), nullable=False, comment="数据源 id"),
        sa.Column("table_name", sa.String(128), nullable=False, comment="表名"),
        sa.Column("column_name", sa.String(128), nullable=False, comment="字段名"),
        sa.Column("data_type", sa.String(64), nullable=True, comment="如 varchar(32) / decimal(16,2)"),
        sa.Column("column_comment", sa.String(512), nullable=True, comment="库里原始注释"),
        sa.Column("business_name", sa.String(255), nullable=True, comment="中文名（审核通过后生效）"),
        sa.Column("ai_suggest", sa.String(255), nullable=True, comment="AI 生成的中文名草案"),
        sa.Column("review_status", mysql.TINYINT(), nullable=False, server_default=sa.text("0"), comment="0待审 1通过 2拒绝 3人工覆盖"),
        sa.Column("is_enum", mysql.TINYINT(), nullable=False, server_default=sa.text("0"), comment="是否枚举字段（决定是否采样取值）"),
        sa.Column("sync_at", sa.DateTime(), nullable=False, server_default=NOW, comment="同步时间"),
        sa.UniqueConstraint("ds_id", "table_name", "column_name", name="uk_ds_col"),
        comment="字段字典",
        **TABLE_KW,
    )
    op.create_index("idx_col_name", "t_column_dict", ["column_name"])
    op.create_index("idx_review", "t_column_dict", ["review_status"])

    # ---------------------------------------------------------
    # 5. 枚举值字典
    # ---------------------------------------------------------
    op.create_table(
        "t_column_enum",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("ds_id", sa.BigInteger(), nullable=False, comment="数据源 id"),
        sa.Column("table_name", sa.String(128), nullable=False, comment="表名"),
        sa.Column("column_name", sa.String(128), nullable=False, comment="字段名"),
        sa.Column("enum_value", sa.String(128), nullable=False, comment="库里存的值，如 01 / YC"),
        sa.Column("enum_label", sa.String(255), nullable=True, comment="中文含义，如 居民 / 城东"),
        sa.Column("label_source", sa.String(16), nullable=False, server_default=sa.text("'AUTO'"), comment="AUTO采样 / LLM建议 / MANUAL人工"),
        sa.Column("review_status", mysql.TINYINT(), nullable=False, server_default=sa.text("0"), comment="0待审 1通过 2拒绝 3人工覆盖"),
        sa.Column("row_count", sa.BigInteger(), nullable=True, comment="采样时该取值行数"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=NOW, comment="创建时间"),
        sa.UniqueConstraint("ds_id", "table_name", "column_name", "enum_value", name="uk_enum"),
        comment="枚举值字典",
        **TABLE_KW,
    )

    # ---------------------------------------------------------
    # 6. 业务口径字典
    # ---------------------------------------------------------
    op.create_table(
        "t_glossary",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("term", sa.String(64), nullable=False, comment="术语，如 欠费"),
        sa.Column("synonyms", sa.String(255), nullable=True, comment="同义词，逗号分隔：欠缴,欠费金额"),
        sa.Column("definition", sa.String(1024), nullable=False, comment="中文定义"),
        sa.Column("sql_hint", sa.Text(), nullable=True, comment="对应过滤/字段片段，如 c_ysdf.qfje > 0"),
        sa.Column("related_tables", sa.String(255), nullable=True, comment="相关表，逗号分隔"),
        sa.Column("enabled", mysql.TINYINT(), nullable=False, server_default=sa.text("1"), comment="是否启用"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=NOW, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=NOW_ON_UPDATE, comment="更新时间"),
        sa.UniqueConstraint("term", name="uk_term"),
        comment="业务口径字典",
        **TABLE_KW,
    )

    # ---------------------------------------------------------
    # 7. SQL 范例库
    # ---------------------------------------------------------
    op.create_table(
        "t_sql_example",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("question", sa.String(512), nullable=False, comment="这条 SQL 回答什么问题（人工审核过才启用）"),
        sa.Column("sql_text", mysql.MEDIUMTEXT(), nullable=False, comment="SQL 原文"),
        sa.Column("tables_used", sa.String(512), nullable=True, comment="用到的表，逗号分隔"),
        sa.Column("domain", sa.String(64), nullable=True, comment="客户档案/电费/电量/计量/台区/其他"),
        sa.Column("source", sa.String(16), nullable=False, server_default=sa.text("'GENERATED'"), comment="IMPORT导入/GENERATED生成/MANUAL手写"),
        sa.Column("verified", mysql.TINYINT(), nullable=False, server_default=sa.text("0"), comment="是否试跑验证通过"),
        sa.Column("enabled", mysql.TINYINT(), nullable=False, server_default=sa.text("1"), comment="是否启用"),
        sa.Column("usage_count", sa.Integer(), nullable=False, server_default=sa.text("0"), comment="被检索使用次数"),
        sa.Column("created_by", sa.String(64), nullable=True, comment="创建人"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=NOW, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=NOW_ON_UPDATE, comment="更新时间"),
        comment="SQL 范例库",
        **TABLE_KW,
    )
    op.create_index("idx_domain", "t_sql_example", ["domain", "enabled"])
    op.create_index("idx_usage", "t_sql_example", ["usage_count"])

    # ---------------------------------------------------------
    # 8. 会话
    # ---------------------------------------------------------
    op.create_table(
        "t_chat_session",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("title", sa.String(255), nullable=True, comment="首问截断"),
        sa.Column("operator_name", sa.String(64), nullable=False, comment="使用人姓名"),
        sa.Column("message_count", sa.Integer(), nullable=False, server_default=sa.text("0"), comment="消息数"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=NOW, comment="创建时间"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=NOW_ON_UPDATE, comment="更新时间"),
        comment="会话",
        **TABLE_KW,
    )
    op.create_index("idx_op", "t_chat_session", ["operator_name", "created_at"])

    # ---------------------------------------------------------
    # 9. 会话消息
    # ---------------------------------------------------------
    op.create_table(
        "t_chat_message",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("session_id", sa.BigInteger(), nullable=False, comment="会话 id"),
        sa.Column("role", sa.String(16), nullable=False, comment="USER / ASSISTANT"),
        sa.Column("operator_name", sa.String(64), nullable=True, comment="使用人姓名"),
        sa.Column("question", sa.String(2048), nullable=True, comment="USER 消息的问题原文"),
        sa.Column("sql_text", mysql.MEDIUMTEXT(), nullable=True, comment="生成的 SQL 原文"),
        sa.Column("explain", sa.Text(), nullable=True, comment="口径解释"),
        sa.Column("assumptions", sa.JSON(), nullable=True, comment="模型的假设（JSON 数组）"),
        sa.Column("tables_used", sa.JSON(), nullable=True, comment="用到的表（JSON 数组）"),
        sa.Column("confidence", sa.Numeric(3, 2), nullable=True, comment="模型置信度 0~1"),
        sa.Column("exec_status", sa.String(16), nullable=True, comment="OK/ERROR/SKIPPED/UNVERIFIED"),
        sa.Column("exec_error", sa.String(1024), nullable=True, comment="试跑失败原因"),
        sa.Column("row_count", sa.BigInteger(), nullable=True, comment="返回行数（最多 2000）"),
        sa.Column("columns_json", sa.JSON(), nullable=True, comment="结果列名数组"),
        sa.Column("rows_preview", sa.JSON(), nullable=True, comment="前 10 行二维数组"),
        sa.Column("repair_rounds", mysql.TINYINT(), nullable=False, server_default=sa.text("0"), comment="修复轮数"),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True, comment="本次问答输入 tokens"),
        sa.Column("completion_tokens", sa.Integer(), nullable=True, comment="本次问答输出 tokens"),
        sa.Column("elapsed_ms", sa.Integer(), nullable=True, comment="总耗时（毫秒）"),
        sa.Column("cost", sa.Numeric(10, 6), nullable=True, comment="估算费用（元）"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=NOW, comment="创建时间"),
        comment="会话消息",
        **TABLE_KW,
    )
    op.create_index("idx_session", "t_chat_message", ["session_id", "id"])

    # ---------------------------------------------------------
    # 10. LLM 调用日志
    # ---------------------------------------------------------
    op.create_table(
        "t_llm_call_log",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("session_id", sa.BigInteger(), nullable=True, comment="关联会话"),
        sa.Column("message_id", sa.BigInteger(), nullable=True, comment="关联消息"),
        sa.Column("call_type", sa.String(16), nullable=True, comment="GENERATE/REPAIR/NAMING/ENUM_LABELING/EXAMPLE_DESCRIBE"),
        sa.Column("model", sa.String(64), nullable=True, comment="模型名"),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True, comment="输入 tokens"),
        sa.Column("completion_tokens", sa.Integer(), nullable=True, comment="输出 tokens"),
        sa.Column("total_tokens", sa.Integer(), nullable=True, comment="合计 tokens"),
        sa.Column("cost", sa.Numeric(10, 6), nullable=True, comment="估算费用（元）"),
        sa.Column("elapsed_ms", sa.Integer(), nullable=True, comment="耗时（毫秒）"),
        sa.Column("ok", mysql.TINYINT(), nullable=False, server_default=sa.text("1"), comment="是否成功"),
        sa.Column("error_msg", sa.String(512), nullable=True, comment="失败原因"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=NOW, comment="调用时间"),
        comment="LLM 调用日志",
        **TABLE_KW,
    )
    op.create_index("idx_time", "t_llm_call_log", ["created_at"])

    # ---------------------------------------------------------
    # 11. 提示词模板
    # ---------------------------------------------------------
    op.create_table(
        "t_prompt_template",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("code", sa.String(32), nullable=False, comment="GENERATE/REPAIR/COLUMN_NAMING/ENUM_LABELING/EXAMPLE_DESCRIBE"),
        sa.Column("content", mysql.MEDIUMTEXT(), nullable=False, comment="提示词正文"),
        sa.Column("remark", sa.String(255), nullable=True, comment="说明"),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=NOW_ON_UPDATE, comment="更新时间"),
        sa.UniqueConstraint("code", name="uk_code"),
        comment="提示词模板",
        **TABLE_KW,
    )


def downgrade() -> None:
    """按相反顺序删表。"""
    op.drop_table("t_prompt_template")
    op.drop_table("t_llm_call_log")
    op.drop_table("t_chat_message")
    op.drop_table("t_chat_session")
    op.drop_table("t_sql_example")
    op.drop_table("t_glossary")
    op.drop_table("t_column_enum")
    op.drop_table("t_column_dict")
    op.drop_table("t_table_dict")
    op.drop_table("t_datasource")
    op.drop_table("t_app_config")
