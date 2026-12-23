import os
import subprocess
import sys

from sqlalchemy import create_engine, inspect


def test_initial_migration_up_and_down_uses_only_temporary_sqlite(tmp_path):
    database = tmp_path / "migration-test.sqlite3"
    env = os.environ.copy()
    env.pop("TESTFLOW_PRIMARY_URL", None)
    env["DATABASE_URL"] = f"sqlite:///{database.as_posix()}"
    alembic = [sys.executable, "-m", "alembic", "-c", "alembic.ini"]

    subprocess.run([*alembic, "upgrade", "head"], check=True, env=env, capture_output=True, text=True)
    engine = create_engine(env["DATABASE_URL"])
    assert set(inspect(engine).get_table_names()) == {
        "alembic_version", "users", "projects", "sessions", "requirements", "test_cases",
        "scripts", "executions", "repositories", "repository_files", "ai_settings", "project_viewers", "provider_usage", "review_events",
    }
    assert {column["name"] for column in inspect(engine).get_columns("executions")} >= {
        "script_id", "logs", "error", "duration_ms", "screenshot",
    }
    engine.dispose()

    subprocess.run([*alembic, "downgrade", "base"], check=True, env=env, capture_output=True, text=True)
    engine = create_engine(env["DATABASE_URL"])
    assert set(inspect(engine).get_table_names()) == {"alembic_version"}
    engine.dispose()
