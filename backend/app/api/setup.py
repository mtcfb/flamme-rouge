"""Set-up endpoints for organisers (spec §8). Reads are open to any staff role of the
organisation; changes need ORGANISER."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.access import CurrentUser, organisation_of_edition, organisation_of_race, require
from app.db.models import (
    Checkpoint,
    Edition,
    Entry,
    Membership,
    Organisation,
    Race,
    Rider,
    Stage,
    Team,
)
from app.db.session import get_session
from app.services import setup
from app.services.startlist import ParsedRow

router = APIRouter(tags=["set-up"])
DbSession = Annotated[Session, Depends(get_session)]
STAFF = ("ORGANISER", "TIMEKEEPER", "JURY")


class RaceIn(BaseModel):
    organisation_id: int
    name: str = Field(min_length=1, max_length=200)
    country: str = Field(min_length=2, max_length=3)
    kind: str = Field(pattern="^(STAGE_RACE|ONE_DAY)$")


class EditionIn(BaseModel):
    year: int = Field(ge=1900, le=2100)
    settings: dict[str, Any] | None = None


class SettingsIn(BaseModel):
    settings: dict[str, Any]


class CheckpointIn(BaseModel):
    kind: str
    name: str = Field(min_length=1)
    km: Decimal
    category: str | None = None
    bonus: bool = False


class StageIn(BaseModel):
    number: int = Field(ge=1)
    date: date
    start_place: str = Field(min_length=1)
    finish_place: str = Field(min_length=1)
    stage_type: str
    distance_km: Decimal
    summit_finish: bool = False
    protected_km: Decimal = Decimal(3)
    protected_approval_ref: str | None = None
    checkpoints: list[CheckpointIn] = []


class StartListIn(BaseModel):
    text: str


def _edition(session: Session, user_id: int, edition_id: int, *roles: str) -> Edition:
    require(session, user_id, organisation_of_edition(session, edition_id), *roles)
    return session.get_one(Edition, edition_id)


def edition_summary(session: Session, edition: Edition) -> dict[str, Any]:
    stages = session.scalars(
        select(Stage).where(Stage.edition_id == edition.id).order_by(Stage.number)
    )
    return {
        "id": edition.id,
        "year": edition.year,
        "status": edition.status,
        "next_step": setup.next_step(session, edition),
        "stages": [
            {"id": s.id, "number": s.number, "date": s.date.isoformat(), "status": s.status}
            for s in stages
        ],
    }


def stage_out(session: Session, stage: Stage) -> dict[str, Any]:
    checkpoints = session.scalars(
        select(Checkpoint).where(Checkpoint.stage_id == stage.id).order_by(Checkpoint.km)
    )
    return {
        "id": stage.id,
        "number": stage.number,
        "date": stage.date.isoformat(),
        "start_place": stage.start_place,
        "finish_place": stage.finish_place,
        "stage_type": stage.stage_type,
        "distance_km": float(stage.distance_km),
        "summit_finish": stage.summit_finish,
        "protected_km": float(stage.protected_km),
        "protected_approval_ref": stage.protected_approval_ref,
        "status": stage.status,
        "cancel_reason": stage.cancel_reason,
        "checkpoints": [
            {
                "id": c.id,
                "kind": c.kind,
                "name": c.name,
                "km": float(c.km),
                "category": c.category,
                "bonus": c.bonus,
            }
            for c in checkpoints
        ],
    }


def _parsed(row: ParsedRow) -> dict[str, Any]:
    return {
        "row": row.row,
        "bib": row.bib,
        "name": row.name,
        "nationality": row.nationality,
        "birth_date": row.birth_date.isoformat() if row.birth_date else None,
        "team": row.team,
        "error": row.error,
    }


@router.get("/races")
def my_races(user: CurrentUser, session: DbSession) -> list[dict[str, Any]]:
    """Races of every organisation where I have a role, newest edition first."""
    org_ids = select(Membership.organisation_id).where(Membership.user_id == user.id)
    races = session.execute(
        select(Race, Organisation.name)
        .join(Organisation, Organisation.id == Race.organisation_id)
        .where(Race.organisation_id.in_(org_ids))
        .order_by(Race.name)
    )
    result = []
    for race, organisation_name in races:
        editions = session.scalars(
            select(Edition).where(Edition.race_id == race.id).order_by(Edition.year.desc())
        )
        result.append(
            {
                "id": race.id,
                "organisation_id": race.organisation_id,
                "organisation_name": organisation_name,
                "name": race.name,
                "country": race.country,
                "kind": race.kind,
                "editions": [edition_summary(session, e) for e in editions],
            }
        )
    return result


@router.post("/races", status_code=201)
def create_race(body: RaceIn, user: CurrentUser, session: DbSession) -> dict[str, Any]:
    require(session, user.id, body.organisation_id, "ORGANISER")
    race = setup.create_race(session, body.organisation_id, body.name, body.country, body.kind)
    session.commit()
    return {"id": race.id, "name": race.name, "slug": race.slug, "kind": race.kind}


@router.post("/races/{race_id}/editions", status_code=201)
def create_edition(
    race_id: int, body: EditionIn, user: CurrentUser, session: DbSession
) -> dict[str, Any]:
    require(session, user.id, organisation_of_race(session, race_id), "ORGANISER")
    race = session.get_one(Race, race_id)
    edition = setup.create_edition(session, race, body.year, body.settings)
    session.commit()
    return edition_summary(session, edition)


@router.get("/editions/{edition_id}/setup")
def get_setup(edition_id: int, user: CurrentUser, session: DbSession) -> dict[str, Any]:
    """Everything the set-up and race desk screens show for one edition."""
    edition = _edition(session, user.id, edition_id, *STAFF)
    race = session.get_one(Race, edition.race_id)
    stages = session.scalars(
        select(Stage).where(Stage.edition_id == edition.id).order_by(Stage.number)
    )
    entries = session.execute(
        select(Entry.id, Entry.bib, Rider.name, Rider.nationality, Rider.birth_date, Team.name)
        .join(Rider, Rider.id == Entry.rider_id)
        .join(Team, Team.id == Entry.team_id)
        .where(Entry.edition_id == edition.id)
        .order_by(Entry.bib)
    )
    return {
        **edition_summary(session, edition),
        "race": {"id": race.id, "name": race.name, "country": race.country, "kind": race.kind},
        "settings": edition.settings,
        "missing_for_ready": setup.missing_for_ready(session, edition),
        "stages": [stage_out(session, s) for s in stages],
        "entries": [
            {
                "entry_id": entry_id,
                "bib": bib,
                "name": name,
                "nationality": nationality,
                "birth_date": birth.isoformat(),
                "team": team,
            }
            for entry_id, bib, name, nationality, birth, team in entries
        ],
    }


@router.patch("/editions/{edition_id}")
def update_settings(
    edition_id: int, body: SettingsIn, user: CurrentUser, session: DbSession
) -> dict[str, Any]:
    edition = _edition(session, user.id, edition_id, "ORGANISER")
    setup.update_settings(session, edition, body.settings)
    session.commit()
    return {**edition_summary(session, edition), "settings": edition.settings}


@router.put("/editions/{edition_id}/stages")
def replace_stages(
    edition_id: int, body: list[StageIn], user: CurrentUser, session: DbSession
) -> list[dict[str, Any]]:
    edition = _edition(session, user.id, edition_id, "ORGANISER")
    specs = [
        setup.StageSpec(
            number=s.number,
            date=s.date,
            start_place=s.start_place,
            finish_place=s.finish_place,
            stage_type=s.stage_type,
            distance_km=s.distance_km,
            summit_finish=s.summit_finish,
            protected_km=s.protected_km,
            protected_approval_ref=s.protected_approval_ref,
            checkpoints=tuple(
                setup.CheckpointSpec(c.kind, c.name, c.km, c.category, c.bonus)
                for c in s.checkpoints
            ),
        )
        for s in body
    ]
    stages = setup.replace_stages(session, edition, specs)
    session.commit()
    return [stage_out(session, s) for s in stages]


@router.post("/editions/{edition_id}/start-list/preview")
def preview_start_list(
    edition_id: int, body: StartListIn, user: CurrentUser, session: DbSession
) -> dict[str, Any]:
    """Checks a pasted list line by line and saves nothing."""
    _edition(session, user.id, edition_id, "ORGANISER")
    rows = setup.preview_start_list(body.text)
    return {
        "rows": [_parsed(r) for r in rows],
        "valid": bool(rows) and not any(r.error for r in rows),
    }


@router.put("/editions/{edition_id}/start-list")
def replace_start_list(
    edition_id: int, body: StartListIn, user: CurrentUser, session: DbSession
) -> dict[str, Any]:
    edition = _edition(session, user.id, edition_id, "ORGANISER")
    count = setup.replace_start_list(session, edition, body.text)
    session.commit()
    return {"entries": count, "status": edition.status}


@router.post("/editions/{edition_id}/ready")
def mark_ready(edition_id: int, user: CurrentUser, session: DbSession) -> dict[str, Any]:
    edition = _edition(session, user.id, edition_id, "ORGANISER")
    setup.mark_ready(session, edition)
    session.commit()
    return edition_summary(session, edition)


@router.post("/editions/{edition_id}/archive")
def archive(edition_id: int, user: CurrentUser, session: DbSession) -> dict[str, Any]:
    edition = _edition(session, user.id, edition_id, "ORGANISER")
    setup.archive(session, edition)
    session.commit()
    return edition_summary(session, edition)
