"""Tables. Every organisation's data hangs off ``organisation`` (tenancy from day one, ADR-003).

``race_event`` is the append-only log: rows are never updated or deleted; a correction adds a
``VOID`` and new events. ``stage_version`` stores every calculated result; ``bulletin`` freezes
the version the jury published.
"""

from __future__ import annotations

import datetime as dt
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

JsonValue = JSON().with_variant(JSONB(), "postgresql")
Timestamp = DateTime(timezone=True)

NAMING = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

ROLES = ("ORGANISER", "TIMEKEEPER", "JURY")
EDITION_STATUSES = ("DRAFT", "READY", "ACTIVE", "COMPLETED")
STAGE_STATUSES = ("SCHEDULED", "LIVE", "PROVISIONAL", "OFFICIAL", "UNDER_REVIEW", "CANCELLED")


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING)


class Organisation(Base):
    __tablename__ = "organisation"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(100), unique=True)


class User(Base):
    __tablename__ = "app_user"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    display_name: Mapped[str] = mapped_column(String(200))


class Membership(Base):
    """A user's role in one organisation. ORGANISER and JURY never go to the same user."""

    __tablename__ = "membership"
    __table_args__ = (UniqueConstraint("user_id", "organisation_id", "role"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id", ondelete="CASCADE"))
    organisation_id: Mapped[int] = mapped_column(ForeignKey("organisation.id"))
    role: Mapped[str] = mapped_column(String(20))


class Race(Base):
    __tablename__ = "race"
    __table_args__ = (UniqueConstraint("organisation_id", "slug"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    organisation_id: Mapped[int] = mapped_column(ForeignKey("organisation.id"))
    name: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(100))
    country: Mapped[str] = mapped_column(String(3))
    kind: Mapped[str] = mapped_column(String(20))


class Edition(Base):
    __tablename__ = "edition"
    __table_args__ = (UniqueConstraint("race_id", "year"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    race_id: Mapped[int] = mapped_column(ForeignKey("race.id"))
    year: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="DRAFT")
    settings: Mapped[dict[str, Any]] = mapped_column(JsonValue)


class Stage(Base):
    __tablename__ = "stage"
    __table_args__ = (UniqueConstraint("edition_id", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("edition.id"))
    number: Mapped[int] = mapped_column(Integer)
    date: Mapped[dt.date] = mapped_column(Date)
    start_place: Mapped[str] = mapped_column(String(200))
    finish_place: Mapped[str] = mapped_column(String(200))
    stage_type: Mapped[str] = mapped_column(String(20))
    distance_km: Mapped[Decimal] = mapped_column(Numeric(6, 1))
    summit_finish: Mapped[bool] = mapped_column(Boolean, default=False)
    protected_km: Mapped[Decimal] = mapped_column(Numeric(3, 1), default=Decimal(3))
    protected_approval_ref: Mapped[str | None] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default="SCHEDULED")
    cancel_reason: Mapped[str | None] = mapped_column(Text)


class Checkpoint(Base):
    __tablename__ = "checkpoint"

    id: Mapped[int] = mapped_column(primary_key=True)
    stage_id: Mapped[int] = mapped_column(ForeignKey("stage.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(String(10))
    name: Mapped[str] = mapped_column(String(200))
    km: Mapped[Decimal] = mapped_column(Numeric(6, 1))
    category: Mapped[str | None] = mapped_column(String(2))
    bonus: Mapped[bool] = mapped_column(Boolean, default=False)


class Team(Base):
    __tablename__ = "team"
    __table_args__ = (UniqueConstraint("organisation_id", "name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    organisation_id: Mapped[int] = mapped_column(ForeignKey("organisation.id"))
    name: Mapped[str] = mapped_column(String(200))


class Rider(Base):
    __tablename__ = "rider"

    id: Mapped[int] = mapped_column(primary_key=True)
    organisation_id: Mapped[int] = mapped_column(ForeignKey("organisation.id"))
    name: Mapped[str] = mapped_column(String(200))
    nationality: Mapped[str] = mapped_column(String(3))
    birth_date: Mapped[dt.date] = mapped_column(Date)


class Entry(Base):
    """A rider in one edition, with a bib and a team."""

    __tablename__ = "entry"
    __table_args__ = (
        UniqueConstraint("edition_id", "bib"),
        UniqueConstraint("edition_id", "rider_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    edition_id: Mapped[int] = mapped_column(ForeignKey("edition.id"))
    rider_id: Mapped[int] = mapped_column(ForeignKey("rider.id"))
    team_id: Mapped[int] = mapped_column(ForeignKey("team.id"))
    bib: Mapped[int] = mapped_column(Integer)


class RaceEvent(Base):
    """The append-only event log of a stage. Never updated, never deleted."""

    __tablename__ = "race_event"
    __table_args__ = (UniqueConstraint("stage_id", "seq"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    stage_id: Mapped[int] = mapped_column(ForeignKey("stage.id"))
    seq: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(30))
    entry_ids: Mapped[list[int]] = mapped_column(JsonValue)
    payload: Mapped[dict[str, Any]] = mapped_column(JsonValue)
    reason: Mapped[str | None] = mapped_column(Text)
    correction_id: Mapped[str | None] = mapped_column(String(36))
    author_user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    author_role: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[dt.datetime] = mapped_column(Timestamp, server_default=func.now())


class StageVersion(Base):
    """One calculated result of a stage: the calculator's outcome after events up to a seq."""

    __tablename__ = "stage_version"
    __table_args__ = (UniqueConstraint("stage_id", "version"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    stage_id: Mapped[int] = mapped_column(ForeignKey("stage.id"))
    version: Mapped[int] = mapped_column(Integer)
    last_event_seq: Mapped[int] = mapped_column(Integer)
    content: Mapped[dict[str, Any]] = mapped_column(JsonValue)
    created_at: Mapped[dt.datetime] = mapped_column(Timestamp, server_default=func.now())


class Bulletin(Base):
    """A published, frozen result. Its content never changes after it is written."""

    __tablename__ = "bulletin"
    __table_args__ = (UniqueConstraint("stage_id", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    stage_id: Mapped[int] = mapped_column(ForeignKey("stage.id"))
    number: Mapped[int] = mapped_column(Integer)
    stage_version: Mapped[int] = mapped_column(Integer)
    last_event_seq: Mapped[int] = mapped_column(Integer)
    content: Mapped[dict[str, Any]] = mapped_column(JsonValue)
    changes: Mapped[list[dict[str, Any]]] = mapped_column(JsonValue)
    author_user_id: Mapped[int] = mapped_column(ForeignKey("app_user.id"))
    author_name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[dt.datetime] = mapped_column(Timestamp, server_default=func.now())
