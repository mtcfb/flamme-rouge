"""Runs a simulated stage through the race desk's own service, as a timekeeper would.

``finish_now`` records the whole stage in one transaction. Otherwise a thread in the API process
replays the plan over about three minutes, one transaction per step, so the public page and the
live stream move as on a race day. One run per stage; stopping leaves what was recorded.
"""

from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from app.auth.access import organisation_of_stage, require
from app.db.models import Edition, Stage, StageVersion, User
from app.db.session import session_factory
from app.errors import ApiError, Conflict, Invalid
from app.services import recording, rules, versions
from app.simulator.generator import Done, SimStep, plan_stage

log = logging.getLogger(__name__)


@dataclass
class _Run:
    thread: threading.Thread
    stop: threading.Event
    steps: int
    done_steps: int = 0


_runs: dict[int, _Run] = {}
_lock = threading.Lock()


def _done(session: Session, stage: Stage) -> Done:
    bib_of = {entry_id: bib for bib, entry_id in recording.bib_map(session, stage).items()}
    rows = versions.effective(versions.event_rows(session, stage.id))
    return Done(
        accounted=frozenset(
            bib_of[r.entry_ids[0]] for r in rows if r.kind in ("FINISH", "ABANDON")
        ),
        passed=frozenset(
            (r.payload["checkpoint_id"], bib_of[r.entry_ids[0]])
            for r in rows
            if r.kind == "PASSAGE"
        ),
        incident=any(r.kind == "INCIDENT" for r in rows),
    )


def plan(session: Session, stage: Stage, duration_s: float = 180.0) -> list[SimStep]:
    edition = session.get_one(Edition, stage.edition_id)
    bib_of = {entry_id: bib for bib, entry_id in recording.bib_map(session, stage).items()}
    starters = [bib_of[i] for i in versions.starters(session, stage)]
    return plan_stage(
        seed=stage.id,
        settings=rules.from_json(edition.settings),
        stage=versions.stage_in(session, stage),
        starters=starters,
        done=_done(session, stage),
        duration_s=duration_s,
    )


def _prepare(session: Session, stage_id: int, user: User) -> Stage:
    """Checks the role, starts a scheduled stage, and refuses one that is already closed."""
    require(session, user.id, organisation_of_stage(session, stage_id), "TIMEKEEPER", "JURY")
    stage = session.get_one(Stage, stage_id)
    if stage.status == "SCHEDULED":
        recording.start(session, stage_id, user)
        session.refresh(stage)
    if stage.status != "LIVE":
        raise Conflict(f"the stage is {stage.status}; only a live stage can be simulated")
    return stage


def finish_now(session: Session, stage_id: int, user: User) -> StageVersion:
    """Every starter's outcome in one go. The stage stays LIVE: closing is the desk's job."""
    if running(stage_id):
        raise Conflict("a simulation is running on this stage; stop it first")
    stage = _prepare(session, stage_id, user)
    events = [e for step in plan(session, stage) for e in step.events]
    if not events:
        latest = versions.latest_version(session, stage.id)
        assert latest is not None
        return latest
    return recording.record(session, stage_id, user, events, reason=None)


def start(session: Session, stage_id: int, user: User, duration_s: float = 180.0) -> dict[str, Any]:
    stage = _prepare(session, stage_id, user)
    steps = plan(session, stage, duration_s)
    with _lock:
        if running(stage_id):
            raise Conflict("a simulation is already running on this stage")
        stop = threading.Event()
        thread = threading.Thread(
            target=_replay,
            args=(stage_id, user.id, steps, stop),
            daemon=True,
            name=f"sim-{stage_id}",
        )
        _runs[stage_id] = _Run(thread, stop, len(steps))
        thread.start()
    return status(stage_id)


def _record_step(stage_id: int, user_id: int, step: SimStep) -> bool:
    """Records one step; False when the stage is no longer live."""
    with session_factory()() as session:
        user = session.get_one(User, user_id)
        try:
            recording.record(session, stage_id, user, list(step.events), reason=None)
            return True
        except Invalid:
            session.rollback()
        except ApiError:
            session.rollback()
            return False
        # Someone recorded part of this step by hand: record the rest one by one.
        for event in step.events:
            try:
                recording.record(session, stage_id, user, [event], reason=None)
            except Invalid:
                session.rollback()
            except ApiError:
                session.rollback()
                return False
    return True


def _replay(stage_id: int, user_id: int, steps: list[SimStep], stop: threading.Event) -> None:
    elapsed = 0.0
    try:
        for step in steps:
            if stop.wait(max(0.0, step.at_s - elapsed)):
                return
            elapsed = step.at_s
            if not _record_step(stage_id, user_id, step):
                return
            _runs[stage_id].done_steps += 1
    except Exception:  # a crashed simulation must not take the API down
        log.exception("simulation of stage %s failed", stage_id)
    finally:
        with _lock:
            _runs.pop(stage_id, None)


def stop(stage_id: int) -> dict[str, Any]:
    run = _runs.get(stage_id)
    if run is not None:
        run.stop.set()
        run.thread.join(timeout=5)
    return status(stage_id)


def running(stage_id: int) -> bool:
    run = _runs.get(stage_id)
    return run is not None and run.thread.is_alive()


def status(stage_id: int) -> dict[str, Any]:
    run = _runs.get(stage_id)
    if run is None or not run.thread.is_alive():
        return {"stage_id": stage_id, "running": False}
    return {"stage_id": stage_id, "running": True, "steps": run.steps, "done": run.done_steps}
