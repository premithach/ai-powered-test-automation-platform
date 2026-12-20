"""Bind local runs to the reviewed script."""
from alembic import op
import sqlalchemy as sa

revision = "20261217_0003"
down_revision = "20261202_0002"


def upgrade():
    op.add_column("executions", sa.Column("code_hash", sa.String(64), nullable=True))


def downgrade():
    with op.batch_alter_table("executions") as batch:
        batch.drop_column("code_hash")
