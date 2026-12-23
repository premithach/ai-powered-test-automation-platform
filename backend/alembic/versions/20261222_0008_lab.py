"""Append-only team review history."""
import sqlalchemy as sa
from alembic import op

revision = "20261222_0008"
down_revision = "20261221_0007"


def upgrade():
    op.create_table("review_events",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("project_id", sa.String(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("payload", sa.Text(), nullable=False))
    op.create_index("ix_review_events_project_id", "review_events", ["project_id"])


def downgrade():
    op.drop_table("review_events")
