from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from app.config import get_settings

_engine: Engine | None = None


def utcnow() -> datetime:
    """Aware UTC (SQLModel's UTCDateTime column type requires tzinfo)."""
    return datetime.now(UTC)


def aware(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def iso(dt: datetime | None) -> str | None:
    if not dt:
        return None
    return aware(dt).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        url = get_settings().db_url
        kwargs: dict = {}
        if url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False, "timeout": 15}
        _engine = create_engine(url, **kwargs)
        if url.startswith("sqlite"):

            @event.listens_for(_engine, "connect")
            def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - trivial
                cur = dbapi_conn.cursor()
                cur.execute("PRAGMA journal_mode=WAL")
                cur.execute("PRAGMA busy_timeout=10000")
                cur.execute("PRAGMA foreign_keys=OFF")
                cur.close()

    return _engine


def reset_engine() -> None:
    global _engine
    if _engine is not None:
        _engine.dispose()
    _engine = None


def schema_drift() -> list[str]:
    """Columns the models have but the existing database doesn't (no migrations in the hackathon build)."""
    from sqlalchemy import inspect

    from app import models  # noqa: F401

    insp = inspect(get_engine())
    existing = set(insp.get_table_names())
    missing = []
    for name, table in SQLModel.metadata.tables.items():
        if name in existing:
            have = {c["name"] for c in insp.get_columns(name)}
            missing += [f"{name}.{c.name}" for c in table.columns if c.name not in have]
    return missing


def init_db() -> bool:
    """Create tables. Returns True if the schema drifted and was rebuilt (demo mode only)."""
    from app import models  # noqa: F401  (register tables)

    drift = schema_drift()
    if drift and get_settings().demo_mode:
        import logging

        logging.getLogger("notesmate").warning("schema changed (%s): rebuilding demo database", ", ".join(drift[:5]))
        SQLModel.metadata.drop_all(get_engine())
        SQLModel.metadata.create_all(get_engine())
        return True
    SQLModel.metadata.create_all(get_engine())
    return False


def drop_all() -> None:
    from app import models  # noqa: F401

    SQLModel.metadata.drop_all(get_engine())


def get_session() -> Iterator[Session]:
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session


def new_session() -> Session:
    return Session(get_engine(), expire_on_commit=False)
