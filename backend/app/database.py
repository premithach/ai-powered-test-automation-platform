"""Environment-configured SQLAlchemy database access."""
from __future__ import annotations

import os
import re
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

_engine: Engine | None = None
_url: str | None = None
_session_factory: sessionmaker[Session] | None = None


def database_url() -> str:
    value = os.getenv("TESTFLOW_PRIMARY_URL") or os.getenv("DATABASE_URL")
    if value:
        return value
    path = Path(os.getenv("DATABASE_PATH", Path(__file__).resolve().parents[1] / "data" / "workspace.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{path.as_posix()}"


def normalize_database_url(value: str) -> str:
    if value.startswith("postgres://"):
        return "postgresql+psycopg://" + value.removeprefix("postgres://")
    if value.startswith("postgresql://"):
        return "postgresql+psycopg://" + value.removeprefix("postgresql://")
    return value


def configure_database(url: str | Path | None = None) -> Engine:
    """Configure the application engine; accepting paths preserves SQLite test ergonomics."""
    global _engine, _url, _session_factory
    target = str(url) if url is not None else database_url()
    target = normalize_database_url(target)
    if "://" not in target:
        path = Path(target)
        path.parent.mkdir(parents=True, exist_ok=True)
        target = f"sqlite:///{path.as_posix()}"
    if _engine is not None:
        _engine.dispose()
    kwargs: dict[str, Any] = {"pool_pre_ping": True}
    if target.startswith("sqlite:"):
        kwargs["connect_args"] = {"check_same_thread": False}
        if target.endswith(":memory:"):
            kwargs["poolclass"] = StaticPool
    _url = target
    _engine = create_engine(target, hide_parameters=True, **kwargs)
    _session_factory = sessionmaker(bind=_engine, expire_on_commit=False)
    return _engine


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        configure_database()
    assert _engine is not None
    return _engine


def current_database_url() -> str:
    return _url or database_url()


class Connection:
    """Small compatibility adapter for the existing parameterized SQL API."""
    def __init__(self, connection):
        self.connection = connection

    @staticmethod
    def _statement(query: str, args: tuple[Any, ...] | list[Any]):
        # Existing queries use qmark placeholders; translate them to SQLAlchemy binds.
        index = 0
        def replace(_: re.Match[str]) -> str:
            nonlocal index
            name = f"p{index}"
            index += 1
            return f":{name}"
        statement = re.sub(r"\?", replace, query)
        return text(statement), {f"p{i}": value for i, value in enumerate(args)}

    def execute(self, query: str, args=()):
        statement, params = self._statement(query, args)
        return self.connection.execute(statement, params)


@contextmanager
def db():
    global _session_factory
    if _session_factory is None:
        configure_database()
    assert _session_factory is not None
    session = _session_factory()
    try:
        if os.getenv("RENDER_SERVICE_ID") and not os.getenv("TESTFLOW_PRIMARY_URL") and session.get_bind().dialect.name == "postgresql":
            session.execute(text("SELECT pg_advisory_xact_lock_shared(723091)"))
            if session.scalar(text("SELECT to_regclass('public.migrated_readonly')")):
                from fastapi import HTTPException
                raise HTTPException(503, "Storage migration in progress. Retry shortly.")
        yield Connection(session)
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
