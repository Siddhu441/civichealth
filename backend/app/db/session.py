"""Engine and session factory."""
from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings


def build_engine(url: str | None = None, echo: bool | None = None) -> Engine:
    settings = get_settings()
    url = url or settings.sqlalchemy_url
    kwargs: dict = {"echo": settings.db_echo if echo is None else echo, "future": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        # READ COMMITTED: sync jobs commit in their own sessions; readers should see the latest committed data
        # rather than a REPEATABLE READ snapshot taken earlier in a longer-lived session.
        kwargs.update(pool_pre_ping=True, pool_recycle=1800, pool_size=10, max_overflow=20,
                      isolation_level="READ COMMITTED")
    return create_engine(url, **kwargs)


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_session_factory() -> sessionmaker:
    """Dependency for code that manages its own transactions (sync jobs). Overridable in tests."""
    return SessionLocal


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Transactional scope for background jobs and scripts."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
