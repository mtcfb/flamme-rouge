"""The test database.

CI sets ``TEST_DATABASE_URL`` to a PostgreSQL database: the schema is built by the real
migration. Without it, tests run on an in-memory SQLite database built from the models, which is
enough for the services' logic. Every test runs inside a transaction that is rolled back.
"""

import os
from collections.abc import Iterator
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.models import Base

BACKEND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def is_postgres(engine: Engine) -> bool:
    return engine.dialect.name == "postgresql"


def _sqlite() -> Engine:
    engine = create_engine(
        "sqlite+pysqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )

    # Let SQLAlchemy own transactions, so SAVEPOINTs work (SQLAlchemy docs, pysqlite).
    @event.listens_for(engine, "connect")
    def _connect(dbapi_connection: Any, _: Any) -> None:
        dbapi_connection.isolation_level = None

    @event.listens_for(engine, "begin")
    def _begin(connection: Any) -> None:
        connection.exec_driver_sql("BEGIN")

    Base.metadata.create_all(engine)
    return engine


def _postgres(url: str) -> Engine:
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
        config = Config(os.path.join(BACKEND, "alembic.ini"))
        config.set_main_option("script_location", os.path.join(BACKEND, "alembic"))
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    return engine


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    url = os.environ.get("TEST_DATABASE_URL")
    engine = _postgres(url) if url else _sqlite()
    yield engine
    engine.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    connection = engine.connect()
    outer = connection.begin()
    session = Session(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()
