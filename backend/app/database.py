"""SQLAlchemy engine, session factory, and schema initialization.

Supports both PostgreSQL (managed Infriqa/cloud) and SQLite (local/single-container).
"""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


def _build_engine():
    settings = get_settings()
    url = settings.normalized_database_url

    if url.startswith("sqlite:///"):
        db_file = url[len("sqlite:///") :]
        if db_file and db_file != ":memory:":
            Path(db_file).parent.mkdir(parents=True, exist_ok=True)
        return create_engine(
            url,
            connect_args={"check_same_thread": False},
            pool_pre_ping=True,
        )

    return create_engine(
        url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        pool_recycle=1800,
    )


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables and verify database connectivity."""
    from . import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def db_dialect_name() -> str:
    return engine.dialect.name


def check_db_health() -> tuple[bool, float, str | None]:
    """Ping database and return (ok, latency_ms, error_message)."""
    import time

    t0 = time.perf_counter()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True, round((time.perf_counter() - t0) * 1000.0, 2), None
    except Exception as exc:
        return False, round((time.perf_counter() - t0) * 1000.0, 2), str(exc)
