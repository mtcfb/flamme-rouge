"""The staff console of a stage: everything the race desk shows, for staff of the organisation."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.setup import stage_out
from app.auth.access import CurrentUser, organisation_of_stage, require, roles_in
from app.db.models import Stage, User
from app.db.session import get_session
from app.services import public, versions
from app.services.recording import AFTER_CLOSE, bib_map
from app.simulator import runner

router = APIRouter(prefix="/stages", tags=["race day"])
DbSession = Annotated[Session, Depends(get_session)]


def allowed(status: str, roles: set[str]) -> dict[str, bool]:
    """What the caller's roles allow on this stage now, so screens show only usable buttons."""
    desk = bool(roles & {"TIMEKEEPER", "JURY"})
    jury = "JURY" in roles
    live = status == "LIVE"
    after = status in AFTER_CLOSE
    return {
        "start": desk and status == "SCHEDULED",
        "record": (live and desk) or (after and jury),
        "correct": (live and desk) or (after and jury),
        "decide": jury and (live or after),
        "close": desk and live,
        "publish": jury and status in ("PROVISIONAL", "UNDER_REVIEW"),
        "cancel": "ORGANISER" in roles and status in ("SCHEDULED", "LIVE"),
    }


@router.get("/{stage_id}/console")
def console(stage_id: int, user: CurrentUser, session: DbSession) -> dict[str, Any]:
    organisation_id = organisation_of_stage(session, stage_id)
    require(session, user.id, organisation_id, "ORGANISER", "TIMEKEEPER", "JURY")
    stage = session.get_one(Stage, stage_id)
    latest = versions.latest_version(session, stage.id)
    rows = versions.event_rows(session, stage.id)
    alive = {r.seq for r in versions.effective(rows)}
    bib_of = {entry_id: bib for bib, entry_id in bib_map(session, stage).items()}
    authors = dict(session.execute(select(User.id, User.display_name)).all())
    public_status, public_version = versions.public_view(session, stage)
    content = latest.content if latest else None
    return {
        "stage": stage_out(session, stage),
        "edition_id": stage.edition_id,
        "status": stage.status,
        "version": latest.version if latest else None,
        "last_event_seq": latest.last_event_seq if latest else 0,
        "public_version": public_version,
        "public_status": public_status,
        "events": [
            {
                "seq": r.seq,
                "kind": r.kind,
                "bibs": [bib_of[i] for i in r.entry_ids],
                "payload": r.payload,
                "reason": r.reason,
                "correction_id": r.correction_id,
                "author_name": authors.get(r.author_user_id),
                "author_role": r.author_role,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "voided": r.kind != "VOID" and r.seq not in alive,
            }
            for r in rows
        ],
        "checks": [
            {**c, "bibs": [bib_of[i] for i in c["entry_ids"]]}
            for c in (content["checks"] if content else [])
        ],
        "starters": sorted(bib_of[i] for i in versions.starters(session, stage)),
        "outcome": public.outcome_view(session, stage.edition_id, content) if content else None,
        "allowed": allowed(stage.status, roles_in(session, user.id, organisation_id)),
        "simulation": runner.status(stage.id),
    }
