"""Race-day endpoints: start, record, correct, close, cancel, publish (spec §8)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from app.auth.access import CurrentUser, organisation_of_stage, require
from app.db.models import Bulletin, Stage, StageVersion
from app.db.session import get_session
from app.errors import Invalid, NotFound
from app.services import publishing, recording, versions
from app.services.recording import NewEvent
from app.simulator import runner

router = APIRouter(prefix="/stages", tags=["race day"])
STAFF = ("ORGANISER", "TIMEKEEPER", "JURY")
DbSession = Annotated[Session, Depends(get_session)]


class EventBody(BaseModel):
    """One event. Riders by bib; times as ``h:mm:ss`` with up to three decimals."""

    model_config = ConfigDict(extra="forbid")

    kind: str
    bibs: list[int] = []
    place: int | None = None
    time: str | None = None
    checkpoint_id: int | None = None
    status: str | None = None
    incident: str | None = None
    km: float | None = None
    check_key: str | None = None
    answer: str | None = None
    facts: dict[str, Any] | None = None
    group_of_bib: int | None = None
    penalty: str | None = None
    amount: int | None = None

    def to_new(self, row: int | None = None) -> NewEvent:
        data = self.model_dump(exclude={"kind", "bibs"}, exclude_none=True)
        return NewEvent(kind=self.kind, bibs=tuple(self.bibs), data=data, row=row)


class PasteBody(BaseModel):
    kind: str = Field(pattern="^(FINISH|PASSAGE)$")
    checkpoint_id: int | None = None
    text: str


class EventsIn(BaseModel):
    events: list[EventBody] = []
    paste: PasteBody | None = None
    reason: str | None = None


class CorrectionIn(BaseModel):
    void_seqs: list[int]
    events: list[EventBody] = []
    reason: str


class ReasonIn(BaseModel):
    reason: str


class ExpectedVersionIn(BaseModel):
    expected_version: int


def _fields(line: str) -> list[str]:
    parts = line.split("\t") if "\t" in line else line.split(",")
    return [p.strip() for p in parts]


def paste_events(stage: Stage, paste: PasteBody) -> tuple[list[NewEvent], list[dict[str, Any]]]:
    """Rows ``place, bib, time`` (``bib, time`` in a time trial); a passage is ``place, bib`` with
    an optional time. All or nothing: every wrong line is reported by its line number."""
    events: list[NewEvent] = []
    problems: list[dict[str, Any]] = []
    itt = paste.kind == "FINISH" and stage.stage_type == "ITT"
    shape = "bib, time" if itt else ("place, bib, time" if paste.kind == "FINISH" else "place, bib")
    for number, line in enumerate(paste.text.splitlines(), start=1):
        if not line.strip():
            continue
        fields = _fields(line)
        if itt:
            fields = ["", *fields]
        if paste.kind == "PASSAGE" and len(fields) == 2:
            fields.append("")
        if len(fields) != 3 or not fields[1].isdigit() or not (itt or fields[0].isdigit()):
            problems.append({"row": number, "message": f"expected {shape}"})
            continue
        data: dict[str, Any] = {"time": fields[2]} if fields[2] else {}
        if not itt:
            data["place"] = int(fields[0])
        if paste.kind == "PASSAGE":
            data["checkpoint_id"] = paste.checkpoint_id
        events.append(NewEvent(paste.kind, (int(fields[1]),), data, row=number))
    if not events and not problems:
        raise Invalid("the pasted list is empty")
    return events, problems


def version_out(session: Session, stage_id: int, version: StageVersion) -> dict[str, Any]:
    stage = session.get_one(Stage, stage_id)
    return {
        "stage_id": stage.id,
        "status": stage.status,
        "version": version.version,
        "last_event_seq": version.last_event_seq,
        "open_checks": versions.open_checks(version),
    }


def bulletin_out(bulletin: Bulletin) -> dict[str, Any]:
    return {
        "stage_id": bulletin.stage_id,
        "number": bulletin.number,
        "version": bulletin.stage_version,
        "published_by": bulletin.author_name,
        "published_at": bulletin.content["published_at"],
        "changes": bulletin.changes,
    }


@router.post("/{stage_id}/start")
def start(stage_id: int, user: CurrentUser, session: DbSession) -> dict[str, Any]:
    version = recording.start(session, stage_id, user)
    return version_out(session, stage_id, version)


@router.post("/{stage_id}/cancel")
def cancel(stage_id: int, body: ReasonIn, user: CurrentUser, session: DbSession) -> dict[str, Any]:
    stage = recording.cancel(session, stage_id, user, body.reason)
    return {"stage_id": stage.id, "status": stage.status, "reason": stage.cancel_reason}


@router.post("/{stage_id}/events")
def record(stage_id: int, body: EventsIn, user: CurrentUser, session: DbSession) -> dict[str, Any]:
    """Record events, typed one by one or pasted as a list. One transaction for the whole batch."""
    if body.paste is not None and body.events:
        raise Invalid("send either events or a pasted list, not both")
    if body.paste is not None:
        stage = session.get(Stage, stage_id)
        if stage is None:
            raise NotFound()
        new, problems = paste_events(stage, body.paste)
    else:
        new, problems = [e.to_new() for e in body.events], []
    version = recording.record(session, stage_id, user, new, body.reason, problems)
    return version_out(session, stage_id, version)


@router.post("/{stage_id}/corrections")
def correct(
    stage_id: int, body: CorrectionIn, user: CurrentUser, session: DbSession
) -> dict[str, Any]:
    """Void wrong events and add the right ones, with a reason, in one step."""
    new = [e.to_new() for e in body.events]
    version = recording.correct(session, stage_id, user, body.void_seqs, new, body.reason)
    return version_out(session, stage_id, version)


@router.post("/{stage_id}/close")
def close(
    stage_id: int, body: ExpectedVersionIn, user: CurrentUser, session: DbSession
) -> dict[str, Any]:
    version = recording.close(session, stage_id, user, body.expected_version)
    return version_out(session, stage_id, version)


class SimulationIn(BaseModel):
    finish_now: bool = False


@router.post("/{stage_id}/simulation")
def simulate(
    stage_id: int, body: SimulationIn, user: CurrentUser, session: DbSession
) -> dict[str, Any]:
    """Starts the stage if needed and records a simulated race: over about three minutes, or
    every starter's outcome at once with ``finish_now``. Never decides and never closes."""
    if body.finish_now:
        version = runner.finish_now(session, stage_id, user)
        return {**version_out(session, stage_id, version), "running": False}
    return runner.start(session, stage_id, user)


@router.get("/{stage_id}/simulation")
def simulation_status(stage_id: int, user: CurrentUser, session: DbSession) -> dict[str, Any]:
    require(session, user.id, organisation_of_stage(session, stage_id), *STAFF)
    return runner.status(stage_id)


@router.delete("/{stage_id}/simulation")
def stop_simulation(stage_id: int, user: CurrentUser, session: DbSession) -> dict[str, Any]:
    require(session, user.id, organisation_of_stage(session, stage_id), "TIMEKEEPER", "JURY")
    return runner.stop(stage_id)


@router.get("/{stage_id}/publish-preview")
def publish_preview(stage_id: int, user: CurrentUser, session: DbSession) -> dict[str, Any]:
    return publishing.preview(session, stage_id, user)


@router.post("/{stage_id}/publish")
def publish(
    stage_id: int, body: ExpectedVersionIn, user: CurrentUser, session: DbSession
) -> dict[str, Any]:
    bulletin = publishing.publish(session, stage_id, user, body.expected_version)
    return {**bulletin_out(bulletin), "status": "OFFICIAL"}
