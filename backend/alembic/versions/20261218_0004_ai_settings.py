"""Per-account provider selection and encrypted credentials."""
from alembic import op
import sqlalchemy as sa

revision = "20261218_0004"
down_revision = "20261217_0003"


def upgrade():
    op.create_table(
        "ai_settings",
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("provider", sa.String(), nullable=False),
        sa.Column("profiles", sa.Text(), nullable=False),
    )


def downgrade():
    op.drop_table("ai_settings")
