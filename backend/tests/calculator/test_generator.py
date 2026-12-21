"""The simulator's plan: deterministic, believable, and always leaving the jury work."""

from datetime import date

from app.calculator.calculate import calculate
from app.calculator.settings import default_settings
from app.calculator.timefmt import parse_time
from app.calculator.types import CheckpointIn, EntryIn, EventIn, StageIn
from app.simulator.generator import Done, plan_stage

SETTINGS = default_settings("STAGE_RACE", 2026)
BIBS = list(range(1, 49))
FLAT = StageIn(
    stage_id=7,
    number=1,
    stage_type="FLAT",
    distance_km=180,
    checkpoints=(
        CheckpointIn(101, "SPRINT", 90, None, True),
        CheckpointIn(102, "CLIMB", 120, "3"),
    ),
)


def _events(stage: StageIn, done: Done | None = None) -> list[EventIn]:
    steps = plan_stage(stage.stage_id, SETTINGS, stage, BIBS, done or Done())
    entry = {bib: bib for bib in BIBS}  # entry id = bib in these tests
    events = []
    for seq, e in enumerate((e for s in steps for e in s.events), start=1):
        payload = dict(e.data)
        if "time" in payload:
            payload["time_ms"] = parse_time(str(payload.pop("time")))
        payload.setdefault("place", None)
        events.append(EventIn(seq, e.kind, tuple(entry[b] for b in e.bibs), payload))  # type: ignore[arg-type]
    return events


def _outcome(stage: StageIn):  # type: ignore[no-untyped-def]
    entries = [EntryIn(b, b, (b - 1) // 6 + 1, date(1995, 1, 1)) for b in BIBS]
    closed = StageIn(**{**stage.__dict__, "finish_closed": True})
    return calculate(SETTINGS, entries, [closed], {stage.stage_id: _events(stage)}, stage.stage_id)


def test_same_seed_same_plan() -> None:
    first = plan_stage(7, SETTINGS, FLAT, BIBS)
    assert plan_stage(7, SETTINGS, FLAT, BIBS) == first
    assert plan_stage(8, SETTINGS, FLAT, BIBS) != first


def test_road_plan_accounts_for_every_starter_once() -> None:
    finishes_and_abandons = [e for e in _events(FLAT) if e.kind in ("FINISH", "ABANDON")]
    assert sorted(e.entry_ids[0] for e in finishes_and_abandons) == BIBS
    places = sorted(e.payload["place"] for e in finishes_and_abandons if e.kind == "FINISH")
    assert places == list(range(1, 48))


def test_road_plan_gives_jury_work() -> None:
    outcome = _outcome(FLAT)
    kinds = [c.kind for c in outcome.checks if c.open]
    assert kinds.count("TIME_LIMIT") == 1
    assert kinds.count("FINAL_KM") == 1
    assert "UNACCOUNTED" not in kinds
    assert [r.status for r in outcome.rows].count("DNF") == 1
    assert len({r.group for r in outcome.rows if r.group}) >= 4


def test_summit_finish_has_no_final_km_incident() -> None:
    summit = StageIn(**{**FLAT.__dict__, "stage_type": "MOUNTAIN", "summit_finish": True})
    assert not [e for e in _events(summit) if e.kind == "INCIDENT"]
    assert [c.kind for c in _outcome(summit).checks if c.open] == ["TIME_LIMIT"]


def test_time_trial_has_only_times() -> None:
    itt = StageIn(stage_id=9, number=4, stage_type="ITT", distance_km=32)
    events = _events(itt)
    assert {e.kind for e in events} == {"FINISH"}
    assert len(events) == 48
    assert all(e.payload["place"] is None for e in events)


def test_resume_skips_what_is_recorded() -> None:
    done = Done(
        accounted=frozenset(range(1, 11)),
        passed=frozenset({(101, b) for b in BIBS}),
        incident=True,
    )
    events = _events(FLAT, done)
    assert not {e.entry_ids[0] for e in events if e.kind in ("FINISH", "ABANDON")} & set(
        range(1, 11)
    )
    assert not [e for e in events if e.kind == "INCIDENT"]
    assert not [e for e in events if e.kind == "PASSAGE" and e.payload["checkpoint_id"] == 101]


def test_steps_fit_the_duration() -> None:
    steps = plan_stage(7, SETTINGS, FLAT, BIBS, duration_s=60)
    assert steps == sorted(steps, key=lambda s: s.at_s)
    assert steps[0].at_s > 0 and steps[-1].at_s <= 60
