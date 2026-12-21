from app.calculator.checks import apply_decisions, build_rows
from app.calculator.final_km import SOLO_CRASH_SUGGESTION, eligible
from app.calculator.settings import default_settings
from app.calculator.types import StageIn
from tests.calculator.helpers import ev, road_finishes

SETTINGS = default_settings("STAGE_RACE", 2026)
FLAT = StageIn(stage_id=2, number=2, stage_type="FLAT", distance_km=150)
STARTERS = {1, 2, 3, 4}


def _run(events, stage=FLAT):
    rows = build_rows(stage, STARTERS, events)
    return apply_decisions(stage, rows, events, SETTINGS, STARTERS)


def _crash(km: float, *riders: int):
    return ev("INCIDENT", riders, incident="CRASH", km=km)


def _finishes():
    # 1 and 2 together; 3 and 4 held up by a crash, 40 s down
    return road_finishes((1, "3:30:00"), (2, "3:30:00.300"), (3, "3:30:40"), (4, "3:30:41.500"))


def test_crash_inside_zone_raises_final_km_check() -> None:
    crash = _crash(148, 3, 4)
    _, checks = _run([*_finishes(), crash])
    [check] = checks
    assert check.key == f"FK:2:{crash.seq}" and check.open and check.suggestion is None
    assert check.facts == {"incident_seq": crash.seq, "entry_ids": [3, 4], "km": 148}


def test_crash_outside_zone_raises_nothing() -> None:
    _, checks = _run([*_finishes(), _crash(140, 3, 4)])
    assert checks == []


def test_no_final_km_check_on_itt_or_summit_finish() -> None:
    itt = StageIn(stage_id=3, number=3, stage_type="ITT", distance_km=20)
    summit = StageIn(
        stage_id=4, number=4, stage_type="MOUNTAIN", distance_km=150, summit_finish=True
    )
    assert not eligible(itt, _crash(19, 1))
    assert not eligible(summit, _crash(149, 1))


def test_extended_zone_five_km() -> None:
    extended = StageIn(stage_id=2, number=2, stage_type="FLAT", distance_km=150, protected_km=5)
    assert eligible(extended, _crash(145.5, 1))
    assert not eligible(FLAT, _crash(145.5, 1))


def test_solo_crash_raises_check_with_dismiss_suggestion() -> None:
    _, checks = _run([*_finishes(), _crash(149, 4)])
    assert checks[0].suggestion == SOLO_CRASH_SUGGESTION and checks[0].open


def test_group_time_decision_gives_named_riders_group_time_and_keeps_place() -> None:
    crash = _crash(148, 3, 4)
    facts = {"incident_seq": crash.seq, "entry_ids": [3, 4], "km": 148}
    decision = ev(
        "FINAL_KM_DECISION",
        [3, 4],
        check_key=f"FK:2:{crash.seq}",
        answer="GROUP_TIME",
        group_of=1,
        facts=facts,
    )
    rows, checks = _run([*_finishes(), crash, decision])
    by_id = {r.entry_id: r for r in rows}
    assert by_id[3].official_time_ms == by_id[4].official_time_ms == by_id[1].official_time_ms
    assert [by_id[e].official_place for e in (1, 2, 3, 4)] == [1, 2, 3, 4]
    assert [c.open for c in checks] == [False]


def test_dismiss_keeps_times() -> None:
    crash = _crash(148, 3, 4)
    facts = {"incident_seq": crash.seq, "entry_ids": [3, 4], "km": 148}
    decision = ev(
        "FINAL_KM_DECISION",
        [3, 4],
        check_key=f"FK:2:{crash.seq}",
        answer="DISMISS",
        group_of=None,
        facts=facts,
    )
    rows, checks = _run([*_finishes(), crash, decision])
    assert next(r for r in rows if r.entry_id == 3).official_time_ms == 12_640_000
    assert [c.open for c in checks] == [False]


def test_new_time_for_named_group_does_not_reopen_final_km() -> None:
    crash = _crash(148, 3, 4)
    facts = {"incident_seq": crash.seq, "entry_ids": [3, 4], "km": 148}
    decision = ev(
        "FINAL_KM_DECISION",
        [3, 4],
        check_key=f"FK:2:{crash.seq}",
        answer="GROUP_TIME",
        group_of=1,
        facts=facts,
    )
    finishes = _finishes()
    void = ev("VOID", voids=[finishes[0].seq])
    corrected = ev("FINISH", [1], place=1, time_ms=12_599_000)
    rows, checks = _run([*finishes, crash, decision, void, corrected])
    assert [c.kind for c in checks] == ["FINAL_KM"] and not checks[0].open
    assert next(r for r in rows if r.entry_id == 3).official_time_ms == 12_599_000


def test_group_time_decision_lifts_rider_back_under_the_time_limit() -> None:
    events = road_finishes((1, "3:30:00"), (2, "3:30:00.300"), (3, "3:30:40"), (4, "3:50:00"))
    crash = _crash(149, 4)
    facts = {"incident_seq": crash.seq, "entry_ids": [4], "km": 149}
    decision = ev(
        "FINAL_KM_DECISION",
        [4],
        check_key=f"FK:2:{crash.seq}",
        answer="GROUP_TIME",
        group_of=1,
        facts=facts,
    )
    _, checks = _run([*events, crash])
    assert {c.kind for c in checks} == {"FINAL_KM", "TIME_LIMIT"}
    _, checks = _run([*events, crash, decision])
    assert [c.kind for c in checks] == ["FINAL_KM"]
