"""SQLite + SQLAlchemy engine and session management."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "riceroute.db"


class Base(DeclarativeBase):
    """SQLAlchemy declarative base class."""


_engine = create_engine(
    f"sqlite:///{DEFAULT_DB_PATH}",
    echo=False,
    future=True,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False, future=True)


def configure_database(db_url: str) -> None:
    """Reconfigure engine and SessionLocal (used primarily by tests)."""
    global _engine
    _engine.dispose()
    _engine = create_engine(
        db_url,
        echo=False,
        future=True,
        connect_args={"check_same_thread": False} if db_url.startswith("sqlite") else {},
    )
    SessionLocal.configure(bind=_engine)


def get_engine():
    """Return active SQLAlchemy engine."""
    return _engine


def init_db() -> None:
    """Create all tables defined on Base metadata."""
    import models.entities  # noqa: F401

    Base.metadata.create_all(bind=_engine)


@contextmanager
def get_session() -> Iterator[Session]:
    """Provide a transactional SQLAlchemy session scope."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
