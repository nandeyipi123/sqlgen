"""字段 → 代码类型映射落库（M14）。

t_column_dict 新增 code_type / code_type_source，供 SQL 反推、SYNC、AI、人工维护；
field-codes 与 schema_context 统一优先读它（不再只靠列名驼峰猜）。

Revision ID: 0007_column_code_type
Revises: 0006_ds_exec_mode
Create Date: 2026-11-13
"""

from alembic import op
import sqlalchemy as sa

revision = "0007_column_code_type"
down_revision = "0006_ds_exec_mode"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "t_column_dict",
        sa.Column(
            "code_type",
            sa.String(64),
            nullable=True,
            comment="该字段对应的代码类型（如 psVoltCode）；NULL=非枚举或未映射",
        ),
    )
    op.add_column(
        "t_column_dict",
        sa.Column(
            "code_type_source",
            sa.String(16),
            nullable=True,
            comment="映射来源：SQL反推/SYNC/AI/人工",
        ),
    )
    op.create_index("idx_code_type", "t_column_dict", ["code_type"])


def downgrade() -> None:
    op.drop_index("idx_code_type", table_name="t_column_dict")
    op.drop_column("t_column_dict", "code_type_source")
    op.drop_column("t_column_dict", "code_type")
