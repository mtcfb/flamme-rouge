from dataclasses import replace

from app.calculator.checks import apply_decisions, build_rows
from app.calculator.settings import default_settings
from app.calculator.types import StageIn
from tests.calculator.helpers import ev, fin, road_finishes

SETTINGS = default_settings("STAGE_RACE", 2026)
STAGE = StageIn(stage_id=5, number=5, stage_type="HILLY", distance_km=170)
STARTERS = {1, 2, 3, 4}


def test_abandon_gives_status_and_no_place() -> None:
    events = [
        *road_finishes((1, "4:00:00"), (2, "4:00:05")),
        ev("ABANDON", [3], status="DNF"),
        ev("ABANDON", [4], status="DNS"),
    ]
    rows = build_rows(STAGE, STARTERS, events)
    assert [(r.entry_id, r.status, r.official_place) for r in rows] == [
        (1, "FINISHED", 1),
        (2, "FINISHED", 2),
        (3, "DNF", None),
        (4, "DNS", None),
    ]


def test_abandon_wins_over_a_recorded_finish() -> None:
    events = [*road_finishes((1, "4:00:00"), (2, "4:00:05")), ev("ABANDON", [2], status="DNF")]
    rows = build_rows(STAGE, STARTERS, events)
    assert [(r.entry_id, r.status) for r in rows] == [(1, "FINISHED"), (2, "DNF")]


def test_disqualified_rider_keeps_row_without_place() -> None:
    events = [*road_finishes((1, "4:00:00"), (2, "4:00:05")), ev("DISQUALIFICATION", [1])]
    rows = build_rows(STAGE, STARTERS, events)
    assert [(r.entry_id, r.status, r.official_place) for r in rows] == [
        (1, "DSQ", None),
        (2, "FINISHED", 1),
    ]


def test_events_for_riders_not_starting_are_ignored() -> None:
    rows = build_rows(STAGE, {1}, [fin(1, "4:00:00", 1), fin(9, "4:00:01", 2)])
    assert [r.entry_id for r in rows] == [1]


def test_no_unaccounted_check_while_finish_is_open() -> None:
    events = road_finishes((1, "4:00:00"))
    rows = build_rows(STAGE, STARTERS, events)
    _, checks = apply_decisions(STAGE, rows, events, SETTINGS, STARTERS)
    assert checks == []


def test_reinstated_rider_without_finish_raises_unaccounted_after_close() -> None:
    closed = replace(STAGE, finish_closed=True)
    abandon = ev("ABANDON", [4], status="DNF")
    events = [*road_finishes((1, "4:00:00"), (2, "4:00:01"), (3, "4:00:02")), abandon]
    rows = build_rows(closed, STARTERS, events)
    _, checks = apply_decisions(closed, rows, events, SETTINGS, STARTERS)
    assert checks == []

    events.append(ev("VOID", voids=[abandon.seq]))  # the abandon was a mistake
    rows = build_rows(closed, STARTERS, events)
    _, checks = apply_decisions(closed, rows, events, SETTINGS, STARTERS)
    assert [(c.key, c.kind, c.open) for c in checks] == [("UA:5:4", "UNACCOUNTED", True)]
