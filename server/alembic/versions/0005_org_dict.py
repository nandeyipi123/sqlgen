"""组织字典（M9）：单位名称 → org_no 映射，供生成 SQL 时做组织过滤。

背景：epmp 真实库 84 张表、组织树 831 个节点，用户说"永安电力/开江"时模型无法映射到
ac_org.id / org_no 前缀，只能瞎写 ac_org.name LIKE '%永安%'。本表把组织树导入平台库，
生成时按问题关键词动态召回并注入 prompt。

Revision ID: 0005_org_dict
Revises: 0004_glossary_scope
Create Date: 2026-11-12
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = "0005_org_dict"
down_revision = "0004_glossary_scope"
branch_labels = None
depends_on = None

TABLE_KW = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4"}
NOW = sa.text("CURRENT_TIMESTAMP")


def upgrade() -> None:
    op.create_table(
        "t_org_dict",
        sa.Column("id", sa.BigInteger(), primary_key=True, autoincrement=True),
        sa.Column("ds_id", sa.BigInteger(), nullable=False, comment="所属知识库"),
        sa.Column("org_no", sa.String(32), nullable=False, comment="组织/单位编码，对应 ac_org.id"),
        sa.Column("org_name", sa.String(255), nullable=False, comment="单位名称"),
        sa.Column("short_name", sa.String(128), nullable=True, comment="简称"),
        sa.Column("level", sa.Integer(), nullable=True, comment="层级：1 最高"),
        sa.Column("parent_no", sa.String(32), nullable=True, comment="上级 org_no（由 id_path 解析）"),
        sa.Column("id_path", sa.String(512), nullable=True, comment="层级路径，如 510/51001/5100150/"),
        sa.Column("name_path", sa.String(1024), nullable=True, comment="名称路径，如 四川/达州/永安"),
        sa.Column(
            "enabled", mysql.TINYINT(), nullable=False, server_default=sa.text("1"), comment="是否启用"
        ),
        sa.Column("sync_at", sa.DateTime(), nullable=False, server_default=NOW, comment="同步时间"),
        sa.UniqueConstraint("ds_id", "org_no", name="uk_ds_org"),
        comment="组织字典（单位名称→org_no 映射）",
        **TABLE_KW,
    )
    op.create_index("idx_org_name", "t_org_dict", ["ds_id", "org_name"])


def downgrade() -> None:
    op.drop_index("idx_org_name", table_name="t_org_dict")
    op.drop_table("t_org_dict")
