from app.calculator.checks import apply_decisions, build_rows
from app.calculator.settings import default_settings
from app.calculator.time_limit import limit_ms
from app.calculator.types import StageIn
from tests.calculator.helpers import ev, road_finishes

SETTINGS = default_settings("STAGE_RACE", 2026)
FLAT = StageIn(stage_id=1, number=1, stage_type="FLAT", distance_km=180)
STARTERS = {1, 2, 3, 4}


def _run(events, stage=FLAT, starters=STARTERS):
    rows = build_rows(stage, starters, events)
    return apply_decisions(stage, rows, events, SETTINGS, starters)


def _finishes():
    return road_finishes((1, "4:00:00"), (2, "4:00:00.400"), (3, "4:10:00"), (4, "4:20:00"))


def test_limit_formula_uses_integer_arithmetic() -> None:
    assert limit_ms(14_400_000, 8) == 15_552_000
    assert limit_ms(1, 15) == 1


def test_rider_over_limit_raises_open_check() -> None:
    rows, checks = _run(_finishes())
    [check] = checks
    assert check.key == "TL:1:4" and check.kind == "TIME_LIMIT" and check.open
    assert check.facts == {"time_ms": 15_600_000, "limit_ms": 15_552_000}
    assert next(r for r in rows if r.entry_id == 4).status == "FINISHED"


def test_confirm_removes_rider_reinstate_keeps() -> None:
    facts = {"time_ms": 15_600_000, "limit_ms": 15_552_000}
    confirm = ev("TIME_LIMIT_DECISION", [4], check_key="TL:1:4", answer="CONFIRM", facts=facts)
    rows, checks = _run([*_finishes(), confirm])
    row = next(r for r in rows if r.entry_id == 4)
    assert row.status == "OTL" and row.official_place is None
    assert [c.open for c in checks] == [False]

    keep = ev("TIME_LIMIT_DECISION", [4], check_key="TL:1:4", answer="REINSTATE", facts=facts)
    rows, checks = _run([*_finishes(), keep])
    row = next(r for r in rows if r.entry_id == 4)
    assert row.status == "FINISHED" and row.official_place == 4
    assert [c.open for c in checks] == [False]


def test_limit_uses_best_placed_remaining_rider_when_winner_disqualified() -> None:
    events = road_finishes((1, "3:50:00"), (2, "4:00:00"), (3, "4:20:00"))
    events.append(ev("DISQUALIFICATION", [1]))
    _, checks = _run(events, starters={1, 2, 3})
    assert [c.key for c in checks] == ["TL:1:3"]
    assert checks[0].facts["limit_ms"] == 15_552_000


def test_mountain_stage_uses_fifteen_percent() -> None:
    mountain = StageIn(
        stage_id=6, number=6, stage_type="MOUNTAIN", distance_km=148, summit_finish=True
    )
    events = road_finishes((1, "4:38:12.400"), (2, "5:19:55"), (3, "5:21:30"))
    _, checks = _run(events, stage=mountain, starters={1, 2, 3})
    assert [c.key for c in checks] == ["TL:6:3"]
    assert checks[0].facts["limit_ms"] == 19_195_800


def test_empty_result_raises_no_checks_and_no_error() -> None:
    rows, checks = _run([])
    assert rows == [] and checks == []


def test_changed_facts_raise_stale_check_and_decision_stays() -> None:
    old = {"time_ms": 15_590_000, "limit_ms": 15_552_000}
    confirm = ev("TIME_LIMIT_DECISION", [4], check_key="TL:1:4", answer="CONFIRM", facts=old)
    rows, checks = _run([*_finishes(), confirm])
    assert next(r for r in rows if r.entry_id == 4).status == "OTL"
    stale = [c for c in checks if c.kind == "DECISION_STALE"]
    assert len(stale) == 1 and stale[0].open and stale[0].key == f"ST:{confirm.seq}"
    assert stale[0].facts["now"] == {"time_ms": 15_600_000, "limit_ms": 15_552_000}


def test_recording_the_same_decision_with_current_facts_clears_stale() -> None:
    old = {"time_ms": 15_590_000, "limit_ms": 15_552_000}
    now = {"time_ms": 15_600_000, "limit_ms": 15_552_000}
    first = ev("TIME_LIMIT_DECISION", [4], check_key="TL:1:4", answer="CONFIRM", facts=old)
    again = ev("TIME_LIMIT_DECISION", [4], check_key="TL:1:4", answer="CONFIRM", facts=now)
    _, checks = _run([*_finishes(), first, again])
    assert [c.kind for c in checks] == ["TIME_LIMIT"]
