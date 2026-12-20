"""Per-user AI usage totals. No prompt content is stored."""
from alembic import op
import sqlalchemy as sa

revision = "20261219_0006"
down_revision = "20261219_0005"


def upgrade():
    op.create_table("provider_usage",
        sa.Column("user_id",sa.String(),sa.ForeignKey("users.id",ondelete="CASCADE"),primary_key=True),
        sa.Column("provider",sa.String(),primary_key=True),
        sa.Column("calls",sa.BigInteger(),nullable=False),
        sa.Column("reported",sa.BigInteger(),nullable=False),
        sa.Column("tokens",sa.BigInteger(),nullable=False),
        sa.Column("elapsed_ms",sa.BigInteger(),nullable=False))


def downgrade():
    op.drop_table("provider_usage")
