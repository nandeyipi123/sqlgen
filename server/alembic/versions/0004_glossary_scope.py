"""口径表作用域修复（M8）：ds_id 非空（0=全局），唯一键改 (term, ds_id)。

背景：M7 的 t_glossary.ds_id 可空 + UNIQUE(term)，导致 epmp 知识库无法定义与 demo 同名的
5 个术语（欠费/应收电费/实收电费/违约金/账期），导入会直接撞唯一键。
本迁移：
1) ds_id 改 NOT NULL DEFAULT 0（0=全局通用；避免 MySQL 唯一键里 NULL 不受约束）
2) 现有 17 条口径全部归到 ds_id=1（它们引用 c_ysdf 等 demo 表，设成全局会污染 epmp）
3) 唯一键 uk_term(term) → uk_term_ds(term, ds_id)

Revision ID: 0004_glossary_scope
Revises: 0003_multi_kb
Create Date: 2026-11-12
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision = "0004_glossary_scope"
down_revision = "0003_multi_kb"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ① 先把现有口径全部归到 demo 库（ds_id=1）——必须在改 NOT NULL 之前，
    #    否则 MySQL 会报 1138 Invalid use of NULL value
    op.execute("UPDATE t_glossary SET ds_id = 1 WHERE ds_id IS NULL OR ds_id = 0")

    # ② ds_id 非空，0 = 全局通用口径
    op.alter_column(
        "t_glossary",
        "ds_id",
        existing_type=sa.BigInteger(),
        nullable=False,
        server_default=sa.text("0"),
        existing_comment="NULL=全局口径（跨库通用）",
        comment="0=全局通用 其他=库专属",
        existing_nullable=True,
    )

    # ③ 唯一键改为 (term, ds_id)，允许不同库定义同名术语
    op.drop_index("uk_term", table_name="t_glossary")
    op.create_index("uk_term_ds", "t_glossary", ["term", "ds_id"], unique=True)


def downgrade() -> None:
    op.drop_index("uk_term_ds", table_name="t_glossary")
    op.create_index("uk_term", "t_glossary", ["term"], unique=True)
    op.alter_column(
        "t_glossary",
        "ds_id",
        existing_type=sa.BigInteger(),
        nullable=True,
        server_default=None,
        existing_comment="0=全局通用 其他=库专属",
        comment="NULL=全局口径（跨库通用）",
    )
    op.execute("UPDATE t_glossary SET ds_id = NULL WHERE ds_id = 0")
