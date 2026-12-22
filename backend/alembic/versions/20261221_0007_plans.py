"""Project run plans, artifact storage and shared report roles."""
from alembic import op
import sqlalchemy as sa

revision = "20261221_0007"
down_revision = "20261219_0006"

columns = [
    ("projects", "plan", sa.Text(), "{}"),
    ("project_viewers", "role", sa.Text(), "Viewer"),
    ("executions", "options", sa.Text(), "{}"),
    ("executions", "delivery", sa.Text(), ""),
    ("executions", "flaky", sa.Integer(), "0"),
    ("executions", "video", sa.LargeBinary(), None),
    ("executions", "trace", sa.LargeBinary(), None),
]


def upgrade():
    for table, name, kind, default in columns:
        op.add_column(table, sa.Column(name, kind, server_default=default, nullable=default is None))


def downgrade():
    for table, name, _, _ in reversed(columns):
        op.drop_column(table, name)
