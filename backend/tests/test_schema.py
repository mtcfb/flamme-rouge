"""The migration builds exactly the schema the models describe."""

import os

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import Engine, create_engine, inspect
from sqlalchemy.orm import Session

from app.db.models import Base
from tests.conftest import BACKEND, is_postgres


def _config() -> Config:
    config = Config(os.path.join(BACKEND, "alembic.ini"))
    config.set_main_option("script_location", os.path.join(BACKEND, "alembic"))
    return config


def _migrated_sqlite() -> Engine:
    engine = create_engine("sqlite+pysqlite://")
    with engine.begin() as connection:
        config = _config()
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
    return engine


def test_migration_matches_models(engine: Engine) -> None:
    target = engine if is_postgres(engine) else _migrated_sqlite()
    with target.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        assert compare_metadata(context, Base.metadata) == []


def test_every_table_is_built(engine: Engine) -> None:
    target = engine if is_postgres(engine) else _migrated_sqlite()
    tables = set(inspect(target).get_table_names()) - {"alembic_version"}
    assert tables == set(Base.metadata.tables)


def test_event_log_seq_is_unique_per_stage(db: Session) -> None:
    constraints = inspect(db.get_bind()).get_unique_constraints("race_event")
    assert any(set(c["column_names"]) == {"stage_id", "seq"} for c in constraints)
