"""One-time migration within Render's private network."""
import os
from sqlalchemy import MetaData, create_engine, select, text
from app.database import normalize_database_url, get_engine


def copy_rows(src, dst):
    schema = MetaData()
    schema.reflect(bind=src)
    other = MetaData()
    other.reflect(bind=dst)
    if schema.tables.keys() != other.tables.keys():
        raise RuntimeError("Database tables differ")
    count = 0
    for table in schema.sorted_tables:
        if table.name == 'alembic_version':
            continue
        if not table.primary_key.columns or set(table.c.keys()) != set(other.tables[table.name].c.keys()):
            raise RuntimeError("Schema mismatch")
        query = select(table).order_by(*table.primary_key.columns)
        if dst.execute(query.limit(1)).first():
            raise RuntimeError("Destination must be empty")
        for batch in src.execute(query).mappings().partitions(10):
            dst.execute(table.insert(), [dict(row) for row in batch])
            count += len(batch)
        left, right = src.execute(query), dst.execute(query)
        while True:
            rows = left.fetchmany(10)
            if rows != right.fetchmany(10):
                raise RuntimeError("Data verification failed")
            if not rows:
                break
    return count


def migrate():
    if os.getenv("TESTFLOW_COPY") != "render-to-neon":
        return
    target = get_engine()
    if not (target.url.host or "").endswith(".neon.tech"):
        raise RuntimeError("Expected Neon destination")
    with target.connect() as dst:
        if dst.scalar(text("SELECT to_regclass('public.copy_verified')")):
            return
    source = create_engine(normalize_database_url(os.environ["DATABASE_URL"]), hide_parameters=True)
    with source.begin() as src:
        src.execute(text("SET LOCAL lock_timeout='20s'"))
        src.execute(text("SELECT pg_advisory_xact_lock(723091)"))
        if src.scalar(text("SELECT count(*) FROM executions WHERE status IN ('queued','running','cancelling')")):
            raise RuntimeError("Wait for runs to finish")
        with target.begin() as dst:
            version = text("SELECT version_num FROM alembic_version")
            if src.scalar(version) != dst.scalar(version):
                raise RuntimeError("Migration versions differ")
            count = copy_rows(src, dst)
            dst.execute(text("CREATE TABLE copy_verified AS SELECT CAST(:n AS bigint) AS verified_rows"), {"n": count})
            src.execute(text("CREATE TABLE migrated_readonly AS SELECT now() AS locked_at"))
    source.dispose()
    print(f"Verified {count} rows on Neon", flush=True)
