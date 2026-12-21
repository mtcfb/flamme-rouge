from datetime import date

from app.calculator.effective import effective_events
from app.calculator.settings import default_settings
from app.calculator.types import (
    Check,
    EventIn,
    StageOutcome,
    StageRow,
    Standing,
)


def test_default_stage_race_settings_match_spec() -> None:
    s = default_settings("STAGE_RACE", 2026)
    assert s.finish_bonuses_s == (10, 6, 4)
    assert s.sprint_bonuses_s == (3, 2, 1)
    assert s.finish_points["FLAT"][:3] == (50, 30, 20)
    assert s.finish_points["HILLY"][:3] == (30, 25, 22)
    assert s.finish_points["ITT"][0] == 20
    assert s.climb_points["HC"] == (20, 15, 12, 10, 8, 6, 4, 2)
    assert s.climb_points["4"] == (1,)
    assert s.time_limit_pct == {"FLAT": 8, "HILLY": 12, "MOUNTAIN": 15, "ITT": 30}
    assert s.youth_born_on_or_after == date(2001, 1, 1)


def test_effective_events_drops_voided_and_voids() -> None:
    events = [
        EventIn(1, "FINISH", (5,), {"place": 1, "time_ms": 1}),
        EventIn(2, "VOID", (), {"voids": [1]}),
        EventIn(3, "FINISH", (5,), {"place": 2, "time_ms": 1}),
    ]
    assert [e.seq for e in effective_events(events)] == [3]


def test_one_void_can_replace_several_entries() -> None:
    events = [
        EventIn(1, "FINISH", (5,), {"place": 2, "time_ms": 1}),
        EventIn(2, "FINISH", (6,), {"place": 3, "time_ms": 2}),
        EventIn(3, "VOID", (), {"voids": [1, 2]}),
        EventIn(4, "FINISH", (6,), {"place": 2, "time_ms": 1}),
        EventIn(5, "FINISH", (5,), {"place": 3, "time_ms": 2}),
    ]
    assert [e.seq for e in effective_events(events)] == [4, 5]


def test_effective_events_sorted_by_seq() -> None:
    events = [EventIn(3, "FINISH", (1,), {}), EventIn(1, "FINISH", (2,), {})]
    assert [e.seq for e in effective_events(events)] == [1, 3]


def test_outcome_json_round_trip() -> None:
    outcome = StageOutcome(
        stage_id=7,
        rows=(StageRow(11, "FINISHED", 1, 15_127_310, 1, 15_127_000, 1, 10, 50, 0),),
        passages={3: (11, 24)},
        checks=(Check("TL:7:24", "TIME_LIMIT", (24,), {"time_ms": 1, "limit_ms": 0}, True),),
        gc=(Standing(1, 11, 15_117, 0),),
        jerseys={"GC": 11},
        out=(31,),
    )
    assert StageOutcome.from_json(outcome.to_json()) == outcome
