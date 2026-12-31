"""多 Schema 支持：t_table_dict 增加 schema_name、required_filter_cols 与 idx_ds_schema 索引。

Revision ID: 0009_table_schema_name
Revises: 0008_sql_review
Create Date: 2026-12-31
"""

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision = "0009_table_schema_name"
down_revision = "0008_sql_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "t_table_dict",
        sa.Column(
            "schema_name",
            sa.String(64),
            nullable=False,
            server_default=sa.text("''"),
            comment="所属库/Schema名，如 wj_pro_epmp",
        ),
    )
    op.add_column(
        "t_table_dict",
        sa.Column(
            "required_filter_cols",
            sa.String(255),
            nullable=True,
            comment="大表必填过滤字段，逗号分隔，命中任一即可",
        ),
    )
    op.create_index("idx_ds_schema", "t_table_dict", ["ds_id", "schema_name"])


def downgrade() -> None:
    op.drop_index("idx_ds_schema", table_name="t_table_dict")
    op.drop_column("t_table_dict", "required_filter_cols")
    op.drop_column("t_table_dict", "schema_name")
