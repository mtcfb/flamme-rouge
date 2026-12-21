"""From the event log to stored results.

Every change to a stage's log stores a new version: the calculator's outcome after all of this
stage's events. Earlier stages count only as far as their latest bulletin, so a correction that
is not yet republished never reaches a later stage's standings (spec §7.7).
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.calculator.calculate import calculate
from app.calculator.effective import effective_events
from app.calculator.settings import RuleSettings
from app.calculator.types import CheckpointIn, EntryIn, EventIn, StageIn
from app.db.models import (
    Bulletin,
    Checkpoint,
    Edition,
    Entry,
    RaceEvent,
    Rider,
    Stage,
    StageVersion,
)
from app.services import rules

CLOSED_STATUSES = ("PROVISIONAL", "OFFICIAL", "UNDER_REVIEW")


def stages_of(session: Session, edition_id: int) -> list[Stage]:
    return list(
        session.scalars(select(Stage).where(Stage.edition_id == edition_id).order_by(Stage.number))
    )


def stage_in(session: Session, stage: Stage) -> StageIn:
    checkpoints = session.scalars(select(Checkpoint).where(Checkpoint.stage_id == stage.id))
    return StageIn(
        stage_id=stage.id,
        number=stage.number,
        stage_type=stage.stage_type,  # type: ignore[arg-type]
        distance_km=float(stage.distance_km),
        summit_finish=stage.summit_finish,
        protected_km=float(stage.protected_km),
        checkpoints=tuple(
            CheckpointIn(
                checkpoint_id=c.id,
                kind=c.kind,  # type: ignore[arg-type]
                km=float(c.km),
                category=c.category,  # type: ignore[arg-type]
                bonus=c.bonus,
            )
            for c in checkpoints
        ),
        finish_closed=stage.status in CLOSED_STATUSES,
        cancelled=stage.status == "CANCELLED",
    )


def entries_in(session: Session, edition_id: int) -> list[EntryIn]:
    rows = session.execute(
        select(Entry.id, Entry.bib, Entry.team_id, Rider.birth_date)
        .join(Rider, Rider.id == Entry.rider_id)
        .where(Entry.edition_id == edition_id)
    )
    return [EntryIn(entry_id=i, bib=b, team_id=t, birth_date=d) for i, b, t, d in rows]


def event_rows(session: Session, stage_id: int, up_to_seq: int | None = None) -> list[RaceEvent]:
    query = select(RaceEvent).where(RaceEvent.stage_id == stage_id)
    if up_to_seq is not None:
        query = query.where(RaceEvent.seq <= up_to_seq)
    return list(session.scalars(query.order_by(RaceEvent.seq)))


def to_event(row: RaceEvent) -> EventIn:
    return EventIn(
        seq=row.seq,
        kind=row.kind,  # type: ignore[arg-type]
        entry_ids=tuple(row.entry_ids),
        payload=row.payload,
    )


def effective(rows: Sequence[RaceEvent]) -> list[RaceEvent]:
    """The events that count: not a VOID, and not voided."""
    keep = {e.seq for e in effective_events([to_event(r) for r in rows])}
    return [r for r in rows if r.seq in keep]


def latest_bulletin(session: Session, stage_id: int) -> Bulletin | None:
    return session.scalar(
        select(Bulletin).where(Bulletin.stage_id == stage_id).order_by(Bulletin.number.desc())
    )


def latest_version(session: Session, stage_id: int) -> StageVersion | None:
    return session.scalar(
        select(StageVersion)
        .where(StageVersion.stage_id == stage_id)
        .order_by(StageVersion.version.desc())
    )


def calculator_inputs(
    session: Session, stage: Stage
) -> tuple[RuleSettings, list[EntryIn], list[StageIn], dict[int, list[EventIn]]]:
    edition = session.get_one(Edition, stage.edition_id)
    stages = stages_of(session, edition.id)
    events: dict[int, list[EventIn]] = {}
    for other in stages:
        if other.number > stage.number:
            break
        cut: int | None = None
        if other.id != stage.id:
            bulletin = latest_bulletin(session, other.id)
            cut = bulletin.last_event_seq if bulletin else None
        events[other.id] = [to_event(r) for r in event_rows(session, other.id, cut)]
    return (
        rules.from_json(edition.settings),
        entries_in(session, edition.id),
        [stage_in(session, s) for s in stages],
        events,
    )


def last_seq(session: Session, stage_id: int) -> int:
    return (
        session.scalar(select(func.max(RaceEvent.seq)).where(RaceEvent.stage_id == stage_id)) or 0
    )


def recalculate(session: Session, stage: Stage) -> StageVersion:
    """Run the calculator and store the next version of this stage."""
    settings, entries, stages, events = calculator_inputs(session, stage)
    outcome = calculate(settings, entries, stages, events, through_stage_id=stage.id)
    previous = latest_version(session, stage.id)
    version = StageVersion(
        stage_id=stage.id,
        version=(previous.version if previous else 0) + 1,
        last_event_seq=last_seq(session, stage.id),
        content=outcome.to_json(),
    )
    session.add(version)
    session.flush()
    return version


def open_checks(version: StageVersion | None) -> list[dict[str, Any]]:
    if version is None:
        return []
    return [c for c in version.content["checks"] if c["open"]]


def public_view(session: Session, stage: Stage) -> tuple[str, int | None]:
    """(public status, public version). Until the stage is first official the public sees the
    latest version; after that, the version of the latest bulletin, even while under review."""
    bulletin = latest_bulletin(session, stage.id)
    if bulletin is not None:
        return stage.status, bulletin.stage_version
    if stage.status == "SCHEDULED" or stage.status == "CANCELLED":
        return stage.status, None
    latest = latest_version(session, stage.id)
    return stage.status, latest.version if latest else None


def out_before(session: Session, stage: Stage) -> set[int]:
    """Entries out of the race before this stage starts, from the latest published standings."""
    earlier = [s for s in stages_of(session, stage.edition_id) if s.number < stage.number]
    for previous in reversed(earlier):
        bulletin = latest_bulletin(session, previous.id)
        if bulletin is not None:
            return set(bulletin.content["outcome"].get("out", ()))
    return set()


def starters(session: Session, stage: Stage) -> set[int]:
    entries = session.scalars(select(Entry.id).where(Entry.edition_id == stage.edition_id))
    return set(entries) - out_before(session, stage)
