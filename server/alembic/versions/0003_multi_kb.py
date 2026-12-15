"""多知识库支持（M7-1）：新增代码字典 + 各表 ds_id / 表池状态 / 来源标记。

依据：docs/17-多知识库设计.md §3.2（ADR-004）。
注意：
- 现有 demo 数据 ds_id=1 不能被破坏；迁移里把已有表回填 pool_status=1（否则 demo 突然查不到表）
- 不改 docs/08；DDL diff 另见 server/docs/M7-DDL变更.md

Revision ID: 0003_multi_kb
Revises: 0002_seed
Create Date: 2026-11-12
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = "0003_multi_kb"
down_revision = "0002_seed"
branch_labels = None
depends_on = None

TABLE_KW = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}
NOW = sa.text("CURRENT_TIMESTAMP")


def upgrade() -> None:
    # ① 代码字典（权威枚举）：有中央代码表的库直接同步，替代/补充 t_column_enum
    op.create_table(
        "t_code_dict",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("ds_id", sa.BigInteger(), nullable=False, comment="数据源/知识库 id"),
        sa.Column("code_type", sa.String(64), nullable=False, comment="代码分类，如 elecTypeCode"),
        sa.Column("code_value", sa.String(64), nullable=False, comment="代码值，如 905"),
        sa.Column("code_name", sa.String(255), nullable=False, comment="代码名称，如 政策性交叉补贴"),
        sa.Column("parent_value", sa.String(64), nullable=True, comment="上级代码（多级代码）"),
        sa.Column("source", sa.String(16), nullable=False, server_default=sa.text("'SYNC'"), comment="SYNC/DDL/MANUAL"),
        sa.Column("review_status", mysql.TINYINT(), nullable=False, server_default=sa.text("1"), comment="1通过 0待审"),
        sa.Column("sync_at", sa.DateTime(), nullable=False, server_default=NOW, comment="同步时间"),
        sa.UniqueConstraint("ds_id", "code_type", "code_value", name="uk_ds_type_value"),
        comment="代码字典（权威枚举）",
        **TABLE_KW,
    )
    op.create_index("idx_type", "t_code_dict", ["ds_id", "code_type"])

    # ② 表字典：表池状态 + 来源
    op.add_column(
        "t_table_dict",
        sa.Column("pool_status", mysql.TINYINT(), nullable=False, server_default=sa.text("0"), comment="0未纳入 1核心表(注入prompt) 2关注(可见不注入)"),
    )
    op.add_column(
        "t_table_dict",
        sa.Column("source", sa.String(16), nullable=False, server_default=sa.text("'SYNC'"), comment="SYNC连库/DDL导入/SQL反推"),
    )

    # ③ 字段字典：来源 + 生成列/废弃列标记
    op.add_column(
        "t_column_dict",
        sa.Column("source", sa.String(16), nullable=False, server_default=sa.text("'SYNC'"), comment="SYNC连库/DDL导入/SQL反推"),
    )
    op.add_column(
        "t_column_dict",
        sa.Column("is_generated", mysql.TINYINT(), nullable=False, server_default=sa.text("0"), comment="生成列，不可用于 WHERE/INSERT"),
    )
    op.add_column(
        "t_column_dict",
        sa.Column("is_deprecated", mysql.TINYINT(), nullable=False, server_default=sa.text("0"), comment="注释标注已废弃"),
    )

    # ④ 口径字典：ds_id 可空（NULL = 全局口径，跨库通用）
    op.add_column(
        "t_glossary",
        sa.Column("ds_id", sa.BigInteger(), nullable=True, comment="NULL=全局口径（跨库通用）"),
    )

    # ⑤ 范例库 / 会话绑定知识库
    op.add_column(
        "t_sql_example",
        sa.Column("ds_id", sa.BigInteger(), nullable=False, server_default=sa.text("1"), comment="所属知识库"),
    )
    op.add_column(
        "t_chat_session",
        sa.Column("ds_id", sa.BigInteger(), nullable=False, server_default=sa.text("1"), comment="会话绑定的知识库"),
    )

    # ⑥ 数据源：展示名 / 排序 / 启用
    op.add_column("t_datasource", sa.Column("display_name", sa.String(64), nullable=True, comment="界面显示名，如 营销库"))
    op.add_column(
        "t_datasource",
        sa.Column("sort_no", sa.Integer(), nullable=False, server_default=sa.text("0"), comment="排序号"),
    )
    op.add_column(
        "t_datasource",
        sa.Column("enabled", mysql.TINYINT(), nullable=False, server_default=sa.text("1"), comment="是否启用"),
    )
    op.create_index("idx_enabled_sort", "t_datasource", ["enabled", "sort_no"])

    # 回填：demo 库已有 9 张表默认纳入核心池（关键！否则 demo 突然查不到表）
    op.execute("UPDATE t_table_dict SET pool_status = 1 WHERE pool_status = 0")
    # 数据源显示名先沿用 name
    op.execute("UPDATE t_datasource SET display_name = name WHERE display_name IS NULL")


def downgrade() -> None:
    op.drop_index("idx_enabled_sort", table_name="t_datasource")
    op.drop_column("t_datasource", "enabled")
    op.drop_column("t_datasource", "sort_no")
    op.drop_column("t_datasource", "display_name")

    op.drop_column("t_chat_session", "ds_id")
    op.drop_column("t_sql_example", "ds_id")
    op.drop_column("t_glossary", "ds_id")

    op.drop_column("t_column_dict", "is_deprecated")
    op.drop_column("t_column_dict", "is_generated")
    op.drop_column("t_column_dict", "source")

    op.drop_column("t_table_dict", "source")
    op.drop_column("t_table_dict", "pool_status")

    op.drop_index("idx_type", table_name="t_code_dict")
    op.drop_table("t_code_dict")
