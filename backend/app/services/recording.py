"""Race day: start, record, correct, close, cancel (spec §7, flow B).

Every write is one transaction: lock the stage row, validate the whole batch, append to the log
with the next ``seq``, recalculate, store the version. Two timekeepers recording at once queue
on the lock and get distinct, gapless ``seq`` values.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.access import organisation_of_stage, require
from app.calculator.timefmt import parse_time
from app.db.models import Checkpoint, Edition, Entry, RaceEvent, Stage, StageVersion, User
from app.errors import Conflict, Invalid, NotFound
from app.services import versions

JURY_KINDS = frozenset(
    {
        "TIME_LIMIT_DECISION",
        "FINAL_KM_DECISION",
        "PENALTY",
        "RELEGATION",
        "FINE",
        "DISQUALIFICATION",
    }
)
RECORD_KINDS = frozenset({"PASSAGE", "FINISH", "ABANDON", "INCIDENT"}) | JURY_KINDS
AFTER_CLOSE = ("PROVISIONAL", "OFFICIAL", "UNDER_REVIEW")


@dataclass(frozen=True)
class NewEvent:
    """An event as the API receives it: riders by bib, times as text."""

    kind: str
    bibs: tuple[int, ...] = ()
    data: dict[str, Any] = field(default_factory=dict)
    row: int | None = None  # line number when the event came from a pasted list


@dataclass
class _Prepared:
    kind: str
    entry_ids: list[int]
    payload: dict[str, Any]


class _Batch:
    """Collects one message per wrong event, so a pasted list reports every wrong line."""

    def __init__(self) -> None:
        self.rows: list[dict[str, Any]] = []

    def fail(self, index: int, event: NewEvent, message: str) -> None:
        self.rows.append({"row": event.row or index + 1, "message": message})


def _lock(session: Session, stage_id: int) -> Stage:
    stage = session.get(Stage, stage_id, with_for_update=True)
    if stage is None:
        raise NotFound()
    return stage


def _role(session: Session, user: User, stage: Stage, jury_needed: bool) -> str:
    organisation_id = organisation_of_stage(session, stage.id)
    if jury_needed or stage.status in AFTER_CLOSE:
        return require(session, user.id, organisation_id, "JURY")
    return require(session, user.id, organisation_id, "TIMEKEEPER", "JURY")


def bib_map(session: Session, stage: Stage) -> dict[int, int]:
    """bib → entry id for the stage's edition."""
    rows = session.execute(select(Entry.bib, Entry.id).where(Entry.edition_id == stage.edition_id))
    return {bib: entry_id for bib, entry_id in rows}


def _int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


class _Validator:
    def __init__(self, session: Session, stage: Stage, existing: Sequence[RaceEvent]) -> None:
        self.stage = stage
        self.bibs = bib_map(session, stage)
        self.starters = versions.starters(session, stage)
        self.checkpoints = set(
            session.scalars(select(Checkpoint.id).where(Checkpoint.stage_id == stage.id))
        )
        version = versions.latest_version(session, stage.id)
        self.checks = {c["key"]: c for c in (version.content["checks"] if version else [])}
        self.accounted: dict[int, str] = {}
        self.passed: set[tuple[int, int]] = set()
        for event in versions.effective(existing):
            self._remember(event.kind, list(event.entry_ids), event.payload)

    def _remember(self, kind: str, entry_ids: list[int], payload: dict[str, Any]) -> None:
        if kind in ("FINISH", "ABANDON"):
            self.accounted[entry_ids[0]] = kind
        if kind == "PASSAGE":
            self.passed.add((payload["checkpoint_id"], entry_ids[0]))

    def entries(self, event: NewEvent, exactly: int | None = None) -> list[int]:
        if exactly is not None and len(event.bibs) != exactly:
            raise ValueError(f"{event.kind} needs exactly {exactly} bib(s)")
        if not event.bibs:
            raise ValueError(f"{event.kind} needs at least one bib")
        ids = []
        for bib in event.bibs:
            entry_id = self.bibs.get(bib)
            if entry_id is None:
                raise ValueError(f"bib {bib} is not on the start list")
            if entry_id not in self.starters:
                raise ValueError(f"bib {bib} is out of the race")
            ids.append(entry_id)
        return ids

    def _decision(self, event: NewEvent, prefix: str, answers: tuple[str, ...]) -> _Prepared:
        key = str(event.data.get("check_key") or "")
        answer = event.data.get("answer")
        if not key.startswith(f"{prefix}:{self.stage.id}:"):
            raise ValueError(f"check_key must be a {prefix} check of this stage")
        if answer not in answers:
            raise ValueError(f"answer must be {' or '.join(answers)}")
        check = self.checks.get(key)
        stale = any(
            c["kind"] == "DECISION_STALE" and c["open"] and c["facts"].get("check_key") == key
            for c in self.checks.values()
        )
        if check is None or not (check["open"] or stale):
            raise Conflict(f"the check {key} is not open; reload the stage")
        sent = event.data.get("facts")
        if sent is not None and sent != check["facts"]:
            raise Conflict(f"the facts of {key} changed since you looked; reload the stage")
        payload: dict[str, Any] = {"check_key": key, "answer": answer, "facts": check["facts"]}
        if prefix == "FK" and answer == "GROUP_TIME":
            leader = self.bibs.get(_int(event.data.get("group_of_bib")) or -1)
            if leader is None:
                raise ValueError(
                    "GROUP_TIME needs group_of_bib: the rider whose group time applies"
                )
            payload["group_of"] = leader
        return _Prepared(event.kind, list(check["entry_ids"]), payload)

    def prepare(self, event: NewEvent) -> _Prepared:
        data, kind = event.data, event.kind
        if kind == "FINISH":
            [entry_id] = self.entries(event, exactly=1)
            if entry_id in self.accounted:
                raise ValueError(f"bib {event.bibs[0]} already has a {self.accounted[entry_id]}")
            place = _int(data.get("place"))
            if self.stage.stage_type == "ITT":
                place = None
            elif place is None or place < 1:
                raise ValueError("a road finish needs a place of 1 or more")
            time_ms = parse_time(str(data.get("time") or ""))
            return _Prepared(kind, [entry_id], {"place": place, "time_ms": time_ms})
        if kind == "PASSAGE":
            [entry_id] = self.entries(event, exactly=1)
            checkpoint_id = _int(data.get("checkpoint_id"))
            if checkpoint_id not in self.checkpoints:
                raise ValueError("checkpoint_id must be a sprint or climb of this stage")
            assert checkpoint_id is not None
            if (checkpoint_id, entry_id) in self.passed:
                raise ValueError(f"bib {event.bibs[0]} already has a passage there")
            place = _int(data.get("place"))
            if place is None or place < 1:
                raise ValueError("a passage needs a place of 1 or more")
            passed_ms = parse_time(str(data["time"])) if data.get("time") else None
            return _Prepared(
                kind,
                [entry_id],
                {"checkpoint_id": checkpoint_id, "place": place, "time_ms": passed_ms},
            )
        if kind == "ABANDON":
            [entry_id] = self.entries(event, exactly=1)
            if entry_id in self.accounted:
                raise ValueError(f"bib {event.bibs[0]} already has a {self.accounted[entry_id]}")
            status = data.get("status")
            if status not in ("DNS", "DNF"):
                raise ValueError("status must be DNS or DNF")
            return _Prepared(kind, [entry_id], {"status": status})
        if kind == "INCIDENT":
            ids = self.entries(event)
            km = data.get("km")
            if not isinstance(km, int | float) or isinstance(km, bool) or km < 0:
                raise ValueError("km must be a number")
            return _Prepared(
                kind, ids, {"incident": str(data.get("incident") or "CRASH"), "km": km}
            )
        if kind == "TIME_LIMIT_DECISION":
            return self._decision(event, "TL", ("CONFIRM", "REINSTATE"))
        if kind == "FINAL_KM_DECISION":
            return self._decision(event, "FK", ("GROUP_TIME", "DISMISS"))
        if kind == "PENALTY":
            [entry_id] = self.entries(event, exactly=1)
            penalty, amount = data.get("penalty"), _int(data.get("amount"))
            if penalty not in ("TIME", "POINTS", "MOUNTAINS"):
                raise ValueError("penalty must be TIME, POINTS or MOUNTAINS")
            if amount is None or amount < 1:
                raise ValueError("amount must be a whole number of 1 or more")
            return _Prepared(kind, [entry_id], {"penalty": penalty, "amount": amount})
        if kind in ("RELEGATION", "DISQUALIFICATION"):
            return _Prepared(kind, self.entries(event), {})
        if kind == "FINE":
            [entry_id] = self.entries(event, exactly=1)
            amount = _int(data.get("amount"))
            if amount is None or amount < 1:
                raise ValueError("amount must be a whole number of 1 or more")
            return _Prepared(kind, [entry_id], {"amount": amount})
        raise ValueError(f"unknown event kind {kind}")

    def batch(
        self, events: Sequence[NewEvent], known: Sequence[dict[str, Any]] = ()
    ) -> list[_Prepared]:
        problems = _Batch()
        problems.rows.extend(known)
        prepared = []
        for index, event in enumerate(events):
            try:
                item = self.prepare(event)
            except ValueError as exc:
                problems.fail(index, event, str(exc))
                continue
            self._remember(item.kind, item.entry_ids, item.payload)
            prepared.append(item)
        if problems.rows:
            problems.rows.sort(key=lambda p: int(p["row"]))
            raise Invalid(
                f"{len(problems.rows)} event(s) need fixing; nothing was recorded",
                rows=problems.rows,
            )
        return prepared


def _append(
    session: Session,
    stage: Stage,
    prepared: Sequence[_Prepared],
    user: User,
    role: str,
    reason: str | None,
    correction_id: str | None = None,
) -> None:
    seq = versions.last_seq(session, stage.id)
    for item in prepared:
        seq += 1
        session.add(
            RaceEvent(
                stage_id=stage.id,
                seq=seq,
                kind=item.kind,
                entry_ids=item.entry_ids,
                payload=item.payload,
                reason=reason,
                correction_id=correction_id,
                author_user_id=user.id,
                author_role=role,
            )
        )
    session.flush()


def _clean_reason(reason: str | None) -> str | None:
    return reason.strip() if reason and reason.strip() else None


def record(
    session: Session,
    stage_id: int,
    user: User,
    events: Sequence[NewEvent],
    reason: str | None,
    line_problems: Sequence[dict[str, Any]] = (),
) -> StageVersion:
    """``line_problems``: lines of a pasted list that could not be read; they are reported
    together with the lines that fail validation, so one answer lists every wrong line."""
    stage = _lock(session, stage_id)
    if not events and not line_problems:
        raise Invalid("nothing to record")
    unknown = [e.kind for e in events if e.kind not in RECORD_KINDS]
    if unknown:
        raise Invalid(f"these kinds cannot be recorded here: {', '.join(sorted(set(unknown)))}")
    jury_needed = any(e.kind in JURY_KINDS for e in events)
    role = _role(session, user, stage, jury_needed)
    if stage.status not in ("LIVE", *AFTER_CLOSE):
        raise Conflict(f"the stage is {stage.status}; nothing can be recorded")
    reason = _clean_reason(reason)
    if jury_needed and reason is None:
        raise Invalid("a jury decision needs a reason")
    existing = versions.event_rows(session, stage.id)
    prepared = _Validator(session, stage, existing).batch(events, line_problems)
    _append(session, stage, prepared, user, role, reason)
    if stage.status == "OFFICIAL":
        stage.status = "UNDER_REVIEW"
    version = versions.recalculate(session, stage)
    session.commit()
    return version


def correct(
    session: Session,
    stage_id: int,
    user: User,
    void_seqs: Sequence[int],
    events: Sequence[NewEvent],
    reason: str | None,
) -> StageVersion:
    """One VOID of the wrong events plus the right ones, sharing a correction id."""
    stage = _lock(session, stage_id)
    jury_needed = any(e.kind in JURY_KINDS for e in events)
    role = _role(session, user, stage, jury_needed)
    if stage.status not in ("LIVE", *AFTER_CLOSE):
        raise Conflict(f"the stage is {stage.status}; nothing can be corrected")
    reason = _clean_reason(reason)
    if reason is None:
        raise Invalid("a correction needs a reason")
    if not void_seqs:
        raise Invalid("say which events are wrong (void_seqs)")
    rows = versions.event_rows(session, stage.id)
    by_seq = {r.seq: r for r in rows}
    alive = {r.seq for r in versions.effective(rows)}
    voided = []
    for seq in dict.fromkeys(void_seqs):
        target = by_seq.get(seq)
        if target is None:
            raise Invalid(f"event {seq} does not exist on this stage")
        if target.kind == "VOID":
            raise Conflict(f"event {seq} is itself a correction and cannot be voided")
        if seq not in alive:
            raise Conflict(f"event {seq} was already corrected; reload the stage")
        voided.append(target)
    remaining = [r for r in rows if r.seq not in {v.seq for v in voided}]
    prepared = _Validator(session, stage, remaining).batch(events)
    void = _Prepared(
        "VOID",
        sorted({i for v in voided for i in v.entry_ids}),
        {"voids": [v.seq for v in voided]},
    )
    _append(session, stage, [void, *prepared], user, role, reason, str(uuid.uuid4()))
    if stage.status == "OFFICIAL":
        stage.status = "UNDER_REVIEW"
    version = versions.recalculate(session, stage)
    session.commit()
    return version


def start(session: Session, stage_id: int, user: User) -> StageVersion:
    stage = _lock(session, stage_id)
    require(session, user.id, organisation_of_stage(session, stage.id), "TIMEKEEPER", "JURY")
    edition = session.get_one(Edition, stage.edition_id)
    if edition.status not in ("READY", "ACTIVE"):
        raise Conflict(f"the edition is {edition.status}; mark it ready first")
    if stage.status != "SCHEDULED":
        raise Conflict(f"the stage is {stage.status}, not SCHEDULED")
    for earlier in versions.stages_of(session, stage.edition_id):
        if earlier.number >= stage.number:
            break
        if earlier.status != "CANCELLED" and versions.latest_bulletin(session, earlier.id) is None:
            raise Conflict(f"stage {earlier.number} has no published result yet")
    stage.status = "LIVE"
    edition.status = "ACTIVE"  # the first start locks set-up
    version = versions.recalculate(session, stage)
    session.commit()
    return version


def cancel(session: Session, stage_id: int, user: User, reason: str | None) -> Stage:
    stage = _lock(session, stage_id)
    require(session, user.id, organisation_of_stage(session, stage.id), "ORGANISER")
    if stage.status not in ("SCHEDULED", "LIVE"):
        raise Conflict(f"a {stage.status} stage cannot be cancelled")
    reason = _clean_reason(reason)
    if reason is None:
        raise Invalid("cancelling a stage needs a reason")
    stage.status = "CANCELLED"
    stage.cancel_reason = reason
    session.commit()
    return stage


def close(session: Session, stage_id: int, user: User, expected_version: int) -> StageVersion:
    """LIVE → PROVISIONAL, once every starter is accounted for and the finish order holds."""
    stage = _lock(session, stage_id)
    require(session, user.id, organisation_of_stage(session, stage.id), "TIMEKEEPER", "JURY")
    if stage.status != "LIVE":
        raise Conflict(f"the stage is {stage.status}, not LIVE")
    latest = versions.latest_version(session, stage.id)
    if latest is None or latest.version != expected_version:
        raise Conflict("the stage changed since you looked; reload it")
    effective = versions.effective(versions.event_rows(session, stage.id))
    accounted = {e.entry_ids[0] for e in effective if e.kind in ("FINISH", "ABANDON")} | {
        i for e in effective if e.kind == "DISQUALIFICATION" for i in e.entry_ids
    }
    missing = versions.starters(session, stage) - accounted
    problems = []
    if missing:
        bib_of = {v: k for k, v in bib_map(session, stage).items()}
        bibs = ", ".join(str(bib_of[i]) for i in sorted(missing, key=lambda i: bib_of[i]))
        problems.append(f"no finish or abandon yet for bibs {bibs}")
    if stage.stage_type != "ITT":
        problems += _finish_order(effective)
    if problems:
        raise Invalid("cannot close: " + "; ".join(problems))
    stage.status = "PROVISIONAL"
    version = versions.recalculate(session, stage)
    session.commit()
    return version


def _finish_order(effective: Sequence[RaceEvent]) -> list[str]:
    finishes = sorted(
        (e.payload["place"], e.payload["time_ms"]) for e in effective if e.kind == "FINISH"
    )
    places = [p for p, _ in finishes]
    problems = []
    if len(set(places)) != len(places):
        doubles = sorted({p for p in places if places.count(p) > 1})
        problems.append("place(s) used twice: " + ", ".join(map(str, doubles)))
    expected = list(range(1, len(set(places)) + 1))
    if sorted(set(places)) != expected:
        gaps = sorted(set(expected) - set(places))
        if gaps:
            problems.append("place(s) missing: " + ", ".join(map(str, gaps)))
    for (place_a, time_a), (place_b, time_b) in zip(finishes, finishes[1:], strict=False):
        if place_b > place_a and time_b < time_a:
            problems.append(f"place {place_b} has an earlier time than place {place_a}")
            break
    return problems
