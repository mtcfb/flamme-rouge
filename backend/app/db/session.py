"""Engine and sessions. The engine is created on first use, so importing the app never connects."""

from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import database_url


@lru_cache(maxsize=1)
def engine() -> Engine:
    return create_engine(database_url(), pool_pre_ping=True)


@lru_cache(maxsize=1)
def session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=engine(), expire_on_commit=False)


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request. Services commit their own transactions."""
    session = session_factory()()
    try:
        yield session
    finally:
        session.close()


def database_ok() -> bool:
    """True when the database answers ``SELECT 1``."""
    try:
        with engine().connect() as connection:
            connection.execute(text("SELECT 1"))
    except Exception:
        return False
    return True
