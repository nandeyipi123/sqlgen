"""库级试跑档位：t_datasource.exec_verify_mode（NULL = 继承全局）。

背景：demo_marketing 有数据（AUTO 真跑），epmp_mock 是结构库（应 SCHEMA 只 EXPLAIN）。
全局只能选一个，切库要手改配置；改为库级 > 全局。

Revision ID: 0006_ds_exec_mode
Revises: 0005_org_dict
Create Date: 2026-11-12
"""

from alembic import op
import sqlalchemy as sa

revision = "0006_ds_exec_mode"
down_revision = "0005_org_dict"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "t_datasource",
        sa.Column(
            "exec_verify_mode",
            sa.String(16),
            nullable=True,
            comment="库级试跑档位 AUTO/SCHEMA/MANUAL/OFF；NULL=继承全局",
        ),
    )


def downgrade() -> None:
    op.drop_column("t_datasource", "exec_verify_mode")
