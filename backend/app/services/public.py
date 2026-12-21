"""What the public sees: stored versions and bulletins, with names, never computed on read.

Public pages show the role behind a change, never the person, and a birth year, never a birth
date. Every result payload carries ``stage_id``, ``version``, ``status`` and ``official``.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Checkpoint, Edition, Entry, Race, Rider, Stage, StageVersion, Team
from app.errors import NotFound
from app.services import versions
from app.services.publishing import bulletins_of

CLASSIFICATIONS = ("gc", "points", "mountains", "youth")
TEAM_CLASSIFICATIONS = ("team_day", "team_gc")


def people(session: Session, edition_id: int) -> dict[int, dict[str, Any]]:
    rows = session.execute(
        select(Entry.id, Entry.bib, Rider.name, Rider.nationality, Rider.birth_date, Team.name)
        .join(Rider, Rider.id == Entry.rider_id)
        .join(Team, Team.id == Entry.team_id)
        .where(Entry.edition_id == edition_id)
    )
    return {
        entry_id: {
            "bib": bib,
            "name": name,
            "nationality": nationality,
            "birth_year": born.year,
            "team": team,
        }
        for entry_id, bib, name, nationality, born, team in rows
    }


def team_names(session: Session, edition_id: int) -> dict[int, str]:
    ids = select(Entry.team_id).where(Entry.edition_id == edition_id)
    return dict(session.execute(select(Team.id, Team.name).where(Team.id.in_(ids))).all())


def _who(entry: dict[str, Any] | None) -> dict[str, Any]:
    if entry is None:
        return {"bib": None, "name": None, "team": None}
    return {"bib": entry["bib"], "name": entry["name"], "team": entry["team"]}


def outcome_view(session: Session, edition_id: int, content: dict[str, Any]) -> dict[str, Any]:
    """The calculator's outcome with bibs, names and teams."""
    who = people(session, edition_id)
    teams = team_names(session, edition_id)
    winner_ms = next(
        (r["official_time_ms"] for r in content["rows"] if r["official_place"] == 1), None
    )
    result = []
    for row in content["rows"]:
        time_ms = row["official_time_ms"]
        result.append(
            {
                **_who(who.get(row["entry_id"])),
                "place": row["official_place"],
                "status": row["status"],
                "time_ms": time_ms,
                "gap_ms": time_ms - winner_ms if time_ms is not None and winner_ms else None,
                "bonus_s": row["bonus_s"],
                "points": row["points"],
                "mountain_points": row["mountain_points"],
            }
        )
    view: dict[str, Any] = {"result": result}
    for name in CLASSIFICATIONS:
        view[name] = [
            {
                "rank": s["rank"],
                **_who(who.get(s["subject_id"])),
                "value": s["value"],
                "gap": s["gap"],
            }
            for s in content.get(name, ())
        ]
    for name in TEAM_CLASSIFICATIONS:
        view[name] = [
            {
                "rank": s["rank"],
                "team": teams.get(s["subject_id"]),
                "value": s["value"],
                "gap": s["gap"],
            }
            for s in content.get(name, ())
        ]
    view["jerseys"] = {
        jersey: _who(who.get(entry_id)) for jersey, entry_id in content.get("jerseys", {}).items()
    }
    return view


def public_edition(session: Session, edition_id: int) -> Edition:
    edition = session.get(Edition, edition_id)
    if edition is None or edition.status == "DRAFT":
        raise NotFound()
    return edition


def public_stage(session: Session, stage_id: int) -> tuple[Stage, Edition]:
    stage = session.get(Stage, stage_id)
    if stage is None:
        raise NotFound()
    return stage, public_edition(session, stage.edition_id)


def version_row(session: Session, stage_id: int, version: int) -> StageVersion:
    row = session.scalar(
        select(StageVersion).where(
            StageVersion.stage_id == stage_id, StageVersion.version == version
        )
    )
    if row is None:
        raise NotFound()
    return row


def stage_header(stage: Stage, status: str, version: int | None) -> dict[str, Any]:
    return {
        "stage_id": stage.id,
        "number": stage.number,
        "date": stage.date.isoformat(),
        "start_place": stage.start_place,
        "finish_place": stage.finish_place,
        "stage_type": stage.stage_type,
        "distance_km": float(stage.distance_km),
        "status": status,
        "version": version,
        "official": status == "OFFICIAL",
        "cancel_reason": stage.cancel_reason,
    }


def calendar(session: Session) -> list[dict[str, Any]]:
    editions = session.execute(
        select(Edition, Race)
        .join(Race, Race.id == Edition.race_id)
        .where(Edition.status != "DRAFT")
        .order_by(Edition.year.desc(), Race.name)
    )
    result = []
    for edition, race in editions:
        stages = versions.stages_of(session, edition.id)
        result.append(
            {
                "id": edition.id,
                "year": edition.year,
                "status": edition.status,
                "race": {"name": race.name, "country": race.country, "kind": race.kind},
                "first_date": stages[0].date.isoformat() if stages else None,
                "last_date": stages[-1].date.isoformat() if stages else None,
                "stages": len(stages),
                "live": any(s.status == "LIVE" for s in stages),
            }
        )
    return result


def edition_page(session: Session, edition_id: int) -> dict[str, Any]:
    edition = public_edition(session, edition_id)
    race = session.get_one(Race, edition.race_id)
    who = people(session, edition.id)
    stages = []
    jerseys: dict[str, Any] = {}
    for stage in versions.stages_of(session, edition.id):
        status, version = versions.public_view(session, stage)
        winner = None
        if version is not None and status != "LIVE":
            content = version_row(session, stage.id, version).content
            first = next((r for r in content["rows"] if r["official_place"] == 1), None)
            winner = _who(who.get(first["entry_id"])) if first else None
            if versions.latest_bulletin(session, stage.id) is not None:
                jerseys = {j: _who(who.get(e)) for j, e in content.get("jerseys", {}).items()}
        stages.append({**stage_header(stage, status, version), "winner": winner})
    return {
        "id": edition.id,
        "year": edition.year,
        "status": edition.status,
        "race": {"name": race.name, "country": race.country, "kind": race.kind},
        "stages": stages,
        "jerseys": jerseys,
        "start_list": sorted(who.values(), key=lambda e: e["bib"]),
    }


def under_review_before(session: Session, stage: Stage) -> list[int]:
    return [
        s.number
        for s in versions.stages_of(session, stage.edition_id)
        if s.number <= stage.number and s.status == "UNDER_REVIEW"
    ]


def stage_page(session: Session, stage_id: int) -> dict[str, Any]:
    stage, edition = public_stage(session, stage_id)
    status, version = versions.public_view(session, stage)
    race = session.get_one(Race, edition.race_id)
    checkpoints = session.scalars(
        select(Checkpoint).where(Checkpoint.stage_id == stage.id).order_by(Checkpoint.km)
    )
    page = {
        **stage_header(stage, status, version),
        "edition_id": edition.id,
        "race": {"name": race.name, "kind": race.kind, "year": edition.year},
        "edition_stages": [
            {"stage_id": s.id, "number": s.number, "status": versions.public_view(session, s)[0]}
            for s in versions.stages_of(session, edition.id)
        ],
        "checkpoints": [
            {"id": c.id, "kind": c.kind, "name": c.name, "km": float(c.km), "category": c.category}
            for c in checkpoints
        ],
        "notice": {"under_review_stage_numbers": under_review_before(session, stage)},
        "bulletins": [b.number for b in bulletins_of(session, stage.id)],
    }
    if status == "LIVE" and version is not None:
        content = version_row(session, stage.id, version).content
        who = people(session, edition.id)
        page["live"] = {
            "finishers": [
                {
                    **_who(who.get(r["entry_id"])),
                    "raw_place": r["raw_place"],
                    "time_ms": r["raw_time_ms"],
                }
                for r in content["rows"]
                if r["raw_place"] is not None or r["raw_time_ms"] is not None
            ],
            "out": [
                {**_who(who.get(r["entry_id"])), "status": r["status"]}
                for r in content["rows"]
                if r["status"] in ("DNS", "DNF")
            ],
            "passages": {
                checkpoint: [_who(who.get(e)) for e in order]
                for checkpoint, order in content["passages"].items()
            },
        }
    return page


def standings(session: Session, stage_id: int, version: int | None) -> dict[str, Any]:
    """Stage result and classifications of a public version. No standings while live."""
    stage, edition = public_stage(session, stage_id)
    status, public_version = versions.public_view(session, stage)
    if public_version is None or status == "LIVE":
        raise NotFound("no standings yet")
    wanted = public_version if version is None else version
    if wanted > public_version or wanted < 1:
        raise NotFound("this version is not published")
    content = version_row(session, stage.id, wanted).content
    return {
        **stage_header(stage, status, wanted),
        "latest_public_version": public_version,
        **outcome_view(session, edition.id, content),
    }


def changes(session: Session, stage_id: int) -> dict[str, Any]:
    stage, _ = public_stage(session, stage_id)
    status, version = versions.public_view(session, stage)
    return {
        **stage_header(stage, status, version),
        "bulletins": [
            {
                "number": b.number,
                "version": b.stage_version,
                "published_at": b.content["published_at"],
                "changes": b.changes,
            }
            for b in bulletins_of(session, stage.id)
        ],
    }


def bulletin(session: Session, stage_id: int, number: int) -> dict[str, Any]:
    stage, edition = public_stage(session, stage_id)
    found = next((b for b in bulletins_of(session, stage.id) if b.number == number), None)
    if found is None:
        raise NotFound()
    return {
        **stage_header(stage, "OFFICIAL", found.stage_version),
        "number": found.number,  # the bulletin's; the stage's is stage_number
        "stage_number": stage.number,
        "published_by": found.author_name,
        "published_at": found.content["published_at"],
        "decisions": found.content["decisions"],
        "changes": found.changes,
        **outcome_view(session, edition.id, found.content["outcome"]),
    }
