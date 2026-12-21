"""Setting up a race: race, edition, stages, start list, ready and archive (spec §5, flow A).

Set-up can change until the first stage starts; then the edition is ACTIVE and set-up is locked,
because results already depend on it.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.db.models import Checkpoint, Edition, Entry, Race, Rider, Stage, Team
from app.errors import Conflict, Invalid
from app.services import rules, startlist

STAGE_TYPES = ("FLAT", "HILLY", "MOUNTAIN", "ITT")
CATEGORIES = ("HC", "1", "2", "3", "4")
CLOSED = ("OFFICIAL", "CANCELLED")


@dataclass(frozen=True)
class CheckpointSpec:
    kind: str
    name: str
    km: Decimal
    category: str | None = None
    bonus: bool = False


@dataclass(frozen=True)
class StageSpec:
    number: int
    date: date
    start_place: str
    finish_place: str
    stage_type: str
    distance_km: Decimal
    summit_finish: bool = False
    protected_km: Decimal = Decimal(3)
    protected_approval_ref: str | None = None
    checkpoints: tuple[CheckpointSpec, ...] = ()


def slugify(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-") or "race"


def create_race(session: Session, organisation_id: int, name: str, country: str, kind: str) -> Race:
    if kind not in ("STAGE_RACE", "ONE_DAY"):
        raise Invalid("kind must be STAGE_RACE or ONE_DAY")
    if not name.strip():
        raise Invalid("the race needs a name")
    slug = slugify(name)
    taken = session.scalar(
        select(Race.id).where(Race.organisation_id == organisation_id, Race.slug == slug)
    )
    if taken is not None:
        raise Conflict(f"your organisation already has a race called {name.strip()}")
    race = Race(
        organisation_id=organisation_id,
        name=name.strip(),
        slug=slug,
        country=country.strip().upper(),
        kind=kind,
    )
    session.add(race)
    session.flush()
    return race


def create_edition(
    session: Session, race: Race, year: int, settings: dict[str, Any] | None = None
) -> Edition:
    if session.scalar(select(Edition.id).where(Edition.race_id == race.id, Edition.year == year)):
        raise Conflict(f"{race.name} already has an edition in {year}")
    data = rules.defaults_json(race.kind, year)
    if settings:
        data = _merged(data, settings)
    edition = Edition(race_id=race.id, year=year, status="DRAFT", settings=data)
    session.add(edition)
    session.flush()
    return edition


def _merged(current: dict[str, Any], changes: dict[str, Any]) -> dict[str, Any]:
    data = {**current, **{k: v for k, v in changes.items() if v is not None}}
    data["kind"] = current["kind"]  # the kind belongs to the race
    try:
        rules.from_json(data)
    except (KeyError, TypeError, ValueError) as exc:
        raise Invalid(f"settings are not valid: {exc}") from exc
    return data


def _unlocked(edition: Edition) -> None:
    if edition.status in ("ACTIVE", "COMPLETED"):
        raise Conflict("set-up is locked: the race has started")


def _back_to_draft(edition: Edition) -> None:
    if edition.status == "READY":
        edition.status = "DRAFT"


def update_settings(session: Session, edition: Edition, changes: dict[str, Any]) -> Edition:
    _unlocked(edition)
    edition.settings = _merged(edition.settings, changes)
    _back_to_draft(edition)
    session.flush()
    return edition


def _check_stage(spec: StageSpec) -> list[str]:
    problems = []
    where = f"stage {spec.number}"
    if spec.stage_type not in STAGE_TYPES:
        problems.append(f"{where}: type must be one of {', '.join(STAGE_TYPES)}")
    if spec.distance_km <= 0:
        problems.append(f"{where}: distance must be more than 0 km")
    if not Decimal(3) <= spec.protected_km <= Decimal(5):
        problems.append(f"{where}: the protected final zone is 3 to 5 km")
    elif spec.protected_km > 3 and not (spec.protected_approval_ref or "").strip():
        problems.append(f"{where}: a zone above 3 km needs the approval reference")
    for cp in spec.checkpoints:
        if cp.kind not in ("SPRINT", "CLIMB"):
            problems.append(f"{where}: checkpoint kind must be SPRINT or CLIMB")
        elif cp.kind == "CLIMB" and cp.category not in CATEGORIES:
            problems.append(f"{where}: climb {cp.name} needs a category (HC, 1, 2, 3 or 4)")
        elif cp.kind == "SPRINT" and cp.category is not None:
            problems.append(f"{where}: a sprint has no category")
        if not Decimal(0) < cp.km <= spec.distance_km:
            problems.append(f"{where}: checkpoint {cp.name} must lie on the course")
    return problems


def replace_stages(session: Session, edition: Edition, specs: list[StageSpec]) -> list[Stage]:
    _unlocked(edition)
    race = session.get_one(Race, edition.race_id)
    problems = []
    numbers = sorted(s.number for s in specs)
    if race.kind == "ONE_DAY" and len(specs) != 1:
        problems.append("a one-day race has exactly one stage")
    if race.kind == "STAGE_RACE" and len(specs) < 2:
        problems.append("a stage race has at least two stages")
    if numbers != list(range(1, len(specs) + 1)):
        problems.append("stages are numbered 1, 2, 3 … without gaps")
    for spec in specs:
        problems += _check_stage(spec)
    if problems:
        raise Invalid("; ".join(problems))

    old = select(Stage.id).where(Stage.edition_id == edition.id)
    session.execute(delete(Checkpoint).where(Checkpoint.stage_id.in_(old)))
    session.execute(delete(Stage).where(Stage.edition_id == edition.id))
    stages = []
    for spec in sorted(specs, key=lambda s: s.number):
        stage = Stage(
            edition_id=edition.id,
            number=spec.number,
            date=spec.date,
            start_place=spec.start_place.strip(),
            finish_place=spec.finish_place.strip(),
            stage_type=spec.stage_type,
            distance_km=spec.distance_km,
            summit_finish=spec.summit_finish,
            protected_km=spec.protected_km,
            protected_approval_ref=(spec.protected_approval_ref or "").strip() or None,
            status="SCHEDULED",
        )
        session.add(stage)
        session.flush()
        for cp in spec.checkpoints:
            session.add(
                Checkpoint(
                    stage_id=stage.id,
                    kind=cp.kind,
                    name=cp.name.strip(),
                    km=cp.km,
                    category=cp.category,
                    bonus=cp.bonus,
                )
            )
        stages.append(stage)
    _back_to_draft(edition)
    session.flush()
    return stages


def preview_start_list(text: str) -> list[startlist.ParsedRow]:
    return startlist.parse(text)


def row_errors(rows: list[startlist.ParsedRow]) -> list[dict[str, Any]]:
    return [{"row": r.row, "message": r.error} for r in rows if r.error]


def replace_start_list(session: Session, edition: Edition, text: str) -> int:
    """All or nothing: any wrong line → 422 with every wrong line; else the list is replaced."""
    _unlocked(edition)
    rows = startlist.parse(text)
    if not rows:
        raise Invalid("the start list is empty")
    errors = row_errors(rows)
    if errors:
        raise Invalid(f"{len(errors)} line(s) need fixing; nothing was saved", rows=errors)

    organisation_id = session.get_one(Race, edition.race_id).organisation_id
    teams = {
        startlist.key(t.name): t
        for t in session.scalars(select(Team).where(Team.organisation_id == organisation_id))
    }
    riders = {
        (startlist.key(r.name), r.birth_date): r
        for r in session.scalars(select(Rider).where(Rider.organisation_id == organisation_id))
    }
    session.execute(delete(Entry).where(Entry.edition_id == edition.id))
    for row in rows:
        assert row.bib is not None and row.birth_date is not None
        team = teams.get(startlist.key(row.team))
        if team is None:
            team = Team(organisation_id=organisation_id, name=row.team)
            session.add(team)
            session.flush()
            teams[startlist.key(row.team)] = team
        rider = riders.get((startlist.key(row.name), row.birth_date))
        if rider is None:
            rider = Rider(
                organisation_id=organisation_id,
                name=row.name,
                nationality=row.nationality,
                birth_date=row.birth_date,
            )
            session.add(rider)
            session.flush()
            riders[(startlist.key(row.name), row.birth_date)] = rider
        session.add(Entry(edition_id=edition.id, rider_id=rider.id, team_id=team.id, bib=row.bib))
    _back_to_draft(edition)
    session.flush()
    return len(rows)


def missing_for_ready(session: Session, edition: Edition) -> list[str]:
    race = session.get_one(Race, edition.race_id)
    stages = session.scalar(select(func.count()).where(Stage.edition_id == edition.id)) or 0
    entries = session.scalar(select(func.count()).where(Entry.edition_id == edition.id)) or 0
    missing = []
    if race.kind == "ONE_DAY" and stages != 1:
        missing.append("one stage")
    if race.kind == "STAGE_RACE" and stages < 2:
        missing.append("at least two stages")
    if entries == 0:
        missing.append("a start list")
    return missing


def mark_ready(session: Session, edition: Edition) -> Edition:
    if edition.status != "DRAFT":
        raise Conflict(f"the edition is {edition.status}, not DRAFT")
    missing = missing_for_ready(session, edition)
    if missing:
        raise Invalid("not ready yet: needs " + ", ".join(missing))
    edition.status = "READY"
    session.flush()
    return edition


def archive(session: Session, edition: Edition) -> Edition:
    if edition.status != "ACTIVE":
        raise Conflict(f"only a running edition can be archived; this one is {edition.status}")
    open_stages = session.scalars(
        select(Stage.number).where(Stage.edition_id == edition.id, Stage.status.not_in(CLOSED))
    ).all()
    if open_stages:
        listed = ", ".join(str(n) for n in open_stages)
        raise Invalid(f"every stage must be official or cancelled first; still open: {listed}")
    edition.status = "COMPLETED"
    session.flush()
    return edition


def next_step(session: Session, edition: Edition) -> str | None:
    """What the organiser does next, for the 'my races' list."""
    if edition.status == "DRAFT":
        stages = session.scalar(select(func.count()).where(Stage.edition_id == edition.id))
        if not stages:
            return "stages"
        entries = session.scalar(select(func.count()).where(Entry.edition_id == edition.id))
        return "start_list" if not entries else "ready"
    if edition.status == "READY":
        return "run"
    if edition.status == "ACTIVE":
        statuses = session.scalars(select(Stage.status).where(Stage.edition_id == edition.id))
        return "archive" if all(s in CLOSED for s in statuses) else "run"
    return None
