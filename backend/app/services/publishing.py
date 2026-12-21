"""The jury publishes: a frozen bulletin, the stage becomes official, later stages follow.

A bulletin is never changed. Republishing after a correction writes bulletin n+1, and later
stages that depend on this one are recalculated in order: an official later stage gets a reissued
bulletin with the same reasons, unless the new numbers raise a check, where it goes under review
and the cascade stops for the jury (spec §7.7).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.access import organisation_of_stage, require
from app.db.models import Bulletin, RaceEvent, Stage, StageVersion, User
from app.errors import Conflict, Invalid
from app.services import versions
from app.services.recording import JURY_KINDS, bib_map


def _bib_of(session: Session, stage: Stage) -> dict[int, int]:
    return {entry_id: bib for bib, entry_id in bib_map(session, stage).items()}


def changes_since(session: Session, stage: Stage, after_seq: int) -> list[dict[str, Any]]:
    """Corrections after ``after_seq``: what was voided, what was added, why and by which role."""
    rows = [r for r in versions.event_rows(session, stage.id) if r.seq > after_seq]
    bib_of = _bib_of(session, stage)
    by_correction: dict[str, list[RaceEvent]] = {}
    for row in rows:
        if row.correction_id:
            by_correction.setdefault(row.correction_id, []).append(row)
    changes = []
    for correction_id, events in by_correction.items():
        void = next(e for e in events if e.kind == "VOID")
        changes.append(
            {
                "correction_id": correction_id,
                "stage_number": stage.number,
                "reason": void.reason,
                "role": void.author_role,
                "at": void.created_at.isoformat() if void.created_at else None,
                "voided": void.payload["voids"],
                "added": [
                    {
                        "seq": e.seq,
                        "kind": e.kind,
                        "bibs": [bib_of[i] for i in e.entry_ids],
                        "payload": e.payload,
                    }
                    for e in events
                    if e.kind != "VOID"
                ],
            }
        )
    return changes


def decisions(session: Session, stage: Stage) -> list[dict[str, Any]]:
    """Jury actions that count, with their reasons, for the bulletin."""
    bib_of = _bib_of(session, stage)
    return [
        {
            "seq": e.seq,
            "kind": e.kind,
            "bibs": [bib_of[i] for i in e.entry_ids],
            "payload": e.payload,
            "reason": e.reason,
        }
        for e in versions.effective(versions.event_rows(session, stage.id))
        if e.kind in JURY_KINDS
    ]


def preview(session: Session, stage_id: int, user: User) -> dict[str, Any]:
    require(session, user.id, organisation_of_stage(session, stage_id), "JURY")
    stage = session.get_one(Stage, stage_id)
    latest = versions.latest_version(session, stage.id)
    previous = versions.latest_bulletin(session, stage.id)
    content = latest.content if latest else {"rows": [], "checks": []}
    later = [s for s in versions.stages_of(session, stage.edition_id) if s.number > stage.number]
    effects = {"OFFICIAL": "REISSUE", "UNDER_REVIEW": "RECALCULATE"}
    bib_of = _bib_of(session, stage)
    return {
        "stage_id": stage.id,
        "status": stage.status,
        "version": latest.version if latest else None,
        "open_checks": [
            {**c, "bibs": [bib_of[i] for i in c["entry_ids"]]} for c in versions.open_checks(latest)
        ],
        "decisions": decisions(session, stage),
        "out": [
            {"bib": bib_of[r["entry_id"]], "status": r["status"]}
            for r in content["rows"]
            if r["status"] != "FINISHED"
        ],
        "changes": changes_since(session, stage, previous.last_event_seq if previous else 0),
        "later_stages": [
            {
                "stage_id": s.id,
                "number": s.number,
                "effect": effects.get(s.status, "RECALCULATE"),
            }
            for s in later
            if s.status in ("LIVE", "PROVISIONAL", "OFFICIAL", "UNDER_REVIEW")
        ],
    }


def _write_bulletin(
    session: Session,
    stage: Stage,
    version: StageVersion,
    user: User,
    changes: Sequence[dict[str, Any]],
) -> Bulletin:
    previous = versions.latest_bulletin(session, stage.id)
    now = datetime.now(UTC)
    bulletin = Bulletin(
        stage_id=stage.id,
        number=(previous.number if previous else 0) + 1,
        stage_version=version.version,
        last_event_seq=version.last_event_seq,
        content={
            "stage": {
                "id": stage.id,
                "number": stage.number,
                "date": stage.date.isoformat(),
                "start_place": stage.start_place,
                "finish_place": stage.finish_place,
                "stage_type": stage.stage_type,
                "distance_km": float(stage.distance_km),
            },
            "outcome": version.content,
            "decisions": decisions(session, stage),
            "published_by": user.display_name,
            "published_at": now.isoformat(),
        },
        changes=list(changes),
        author_user_id=user.id,
        author_name=user.display_name,
    )
    session.add(bulletin)
    session.flush()
    return bulletin


def publish(session: Session, stage_id: int, user: User, expected_version: int) -> Bulletin:
    stage = session.get(Stage, stage_id, with_for_update=True)
    require(session, user.id, organisation_of_stage(session, stage_id), "JURY")
    assert stage is not None
    if stage.status not in ("PROVISIONAL", "UNDER_REVIEW"):
        raise Conflict(f"the stage is {stage.status}; only a closed stage can be published")
    latest = versions.latest_version(session, stage.id)
    if latest is None or latest.version != expected_version:
        raise Conflict("the result changed since you looked; reload it")
    stages = versions.stages_of(session, stage.edition_id)
    waiting = [
        s.number
        for s in stages
        if s.number < stage.number and s.status not in ("OFFICIAL", "CANCELLED")
    ]
    if waiting:
        listed = ", ".join(map(str, waiting))
        raise Invalid(f"publish earlier stages first: stage {listed} is not official")
    still_open = versions.open_checks(latest)
    if still_open:
        keys = ", ".join(c["key"] for c in still_open)
        raise Invalid(
            f"answer the open checks first: {keys}",
            rows=[{"row": i + 1, "message": c["key"]} for i, c in enumerate(still_open)],
        )
    previous = versions.latest_bulletin(session, stage.id)
    changes = changes_since(session, stage, previous.last_event_seq if previous else 0)
    bulletin = _write_bulletin(session, stage, latest, user, changes)
    stage.status = "OFFICIAL"
    _cascade(session, stage, stages, user, changes)
    session.commit()
    return bulletin


def _cascade(
    session: Session,
    stage: Stage,
    stages: Sequence[Stage],
    user: User,
    changes: Sequence[dict[str, Any]],
) -> None:
    for later in stages:
        if later.number <= stage.number or later.status in ("SCHEDULED", "CANCELLED"):
            continue
        version = versions.recalculate(session, later)
        if later.status == "OFFICIAL":
            if versions.open_checks(version):
                later.status = "UNDER_REVIEW"
                return
            _write_bulletin(session, later, version, user, changes)
        elif later.status == "UNDER_REVIEW":
            return


def bulletins_of(session: Session, stage_id: int) -> list[Bulletin]:
    return list(
        session.scalars(
            select(Bulletin).where(Bulletin.stage_id == stage_id).order_by(Bulletin.number)
        )
    )
