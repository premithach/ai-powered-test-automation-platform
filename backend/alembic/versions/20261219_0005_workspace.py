"""Workspace reviews, history, sharing and local browser selection."""
from alembic import op
import sqlalchemy as sa

revision = "20261219_0005"
down_revision = "20261218_0004"

columns = [
    ('users', 'recovery_hash', sa.Text(), ''),
    ('projects', 'archived_at', sa.Text(), ''),
    ('requirements', 'business_rules', sa.Text(), ''),
    ('requirements', 'preconditions', sa.Text(), ''),
    ('requirements', 'expected_outcomes', sa.Text(), ''),
    ('requirements', 'revisions', sa.Text(), '[]'),
    ('requirements', 'attachment', sa.LargeBinary(), None),
    ('test_cases', 'severity', sa.Text(), 'Medium'),
    ('test_cases', 'test_data', sa.Text(), ''),
    ('executions', 'browser', sa.Text(), 'chromium'),
    ('executions', 'investigation', sa.Text(), ''),
    ('executions', 'script_snapshot', sa.Text(), ''),
    ('repository_files', 'embedding', sa.Text(), ''),
]


def upgrade():
    for table, name, kind, default in columns:
        op.add_column(table, sa.Column(name, kind, nullable=default is None, server_default=default))
    op.create_table("project_viewers",
        sa.Column("project_id", sa.String(), sa.ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True))


def downgrade():
    op.drop_table("project_viewers")
    for table, name, _, _ in reversed(columns):
        op.drop_column(table, name)
