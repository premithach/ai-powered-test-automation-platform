"""Persist isolated Playwright execution details.

Revision ID: 20261202_0002
Revises: 20261202_0001
"""
from alembic import op
import sqlalchemy as sa

revision = "20261202_0002"
down_revision = "20261202_0001"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("executions") as batch:
        batch.add_column(sa.Column("script_id", sa.String(), sa.ForeignKey("scripts.id", name="fk_executions_script_id_scripts", ondelete="SET NULL"), nullable=True))
        batch.add_column(sa.Column("logs", sa.Text(), nullable=False, server_default=""))
        batch.add_column(sa.Column("error", sa.Text(), nullable=False, server_default=""))
        batch.add_column(sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("screenshot", sa.LargeBinary(), nullable=True))
        batch.create_index("ix_executions_script_id", ["script_id"])


def downgrade():
    with op.batch_alter_table("executions") as batch:
        batch.drop_index("ix_executions_script_id")
        batch.drop_column("screenshot")
        batch.drop_column("duration_ms")
        batch.drop_column("error")
        batch.drop_column("logs")
        batch.drop_column("script_id")
