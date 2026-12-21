from dataclasses import replace

from app.calculator.calculate import calculate
from app.calculator.settings import default_settings
from app.calculator.types import StageIn
from tests.calculator.helpers import entries, ev, fin, road_finishes

SETTINGS = default_settings("STAGE_RACE", 2026)
S1 = StageIn(stage_id=1, number=1, stage_type="FLAT", distance_km=180)
S2 = StageIn(stage_id=2, number=2, stage_type="ITT", distance_km=20)
S3 = StageIn(stage_id=3, number=3, stage_type="MOUNTAIN", distance_km=150, summit_finish=True)


def _gc(stages, events, through, n=4):
    outcome = calculate(SETTINGS, entries(n), stages, events, through)
    return [(s.subject_id, s.value, s.gap) for s in outcome.gc]


def test_gc_bonus_and_time_penalty() -> None:
    events = {1: road_finishes((1, "4:00:00"), (2, "4:00:00.500"), (3, "4:00:05"), (4, "4:01:00"))}
    events[1].append(ev("PENALTY", [2], penalty="TIME", amount=20))
    # 1: 14400 - 10; 2: 14400 - 6 + 20; 3: 14405 - 4; 4: 14460
    assert _gc([S1], events, 1) == [
        (1, 14_390, 0),
        (3, 14_401, 11),
        (2, 14_414, 24),
        (4, 14_460, 70),
    ]


def test_penalty_counts_from_its_stage() -> None:
    events = {
        1: road_finishes((1, "4:00:00"), (2, "4:00:00.500")),
        2: [fin(1, 1_500_000), fin(2, 1_500_000), ev("PENALTY", [1], penalty="TIME", amount=60)],
    }
    assert _gc([S1, S2], events, 1, n=2)[0][0] == 1
    assert _gc([S1, S2], events, 2, n=2)[0][0] == 2


def test_gc_tie_broken_by_itt_fractions_first() -> None:
    # after two stages 1 and 2 have the same time; 2 was faster in the ITT fractions
    events = {
        1: road_finishes((1, "4:00:00"), (2, "4:00:00.500"), (3, "4:10:00")),
        2: [fin(2, 1_504_100), fin(1, 1_500_900), fin(3, 1_600_000)],
    }
    # 1: 14400 - 10 + 1500 = 15890; 2: 14400 - 6 + 1504 = 15898; an 8 s penalty ties them
    events[2].append(ev("PENALTY", [1], penalty="TIME", amount=8))
    gc = _gc([S1, S2], events, 2, n=3)
    assert gc[0][1] == gc[1][1] == 15_898
    assert [g[0] for g in gc[:2]] == [2, 1]  # 100 ms of ITT fraction beats 900 ms


def test_gc_tie_then_sum_of_places_then_last_stage() -> None:
    flat2 = StageIn(stage_id=4, number=2, stage_type="FLAT", distance_km=170)
    no_bonus = replace(SETTINGS, finish_bonuses_s=())
    events = {
        1: road_finishes((1, "4:00:00"), (2, "4:00:00.500"), (3, "4:00:00.700")),
        4: road_finishes((3, "4:00:00"), (2, "4:00:00.300"), (1, "4:00:00.600")),
    }
    outcome = calculate(no_bonus, entries(3), [S1, flat2], events, 4)
    # all on equal time, no ITT; place sums 1+3=4, 2+2=4, 3+1=4 -> last stage decides
    assert [s.subject_id for s in outcome.gc] == [3, 2, 1]
    assert {s.value for s in outcome.gc} == {28_800}


def test_correction_to_early_stage_changes_later_gc() -> None:
    first = road_finishes((1, "4:00:00"), (2, "4:00:30"))
    events = {1: first, 2: [fin(1, 1_500_000), fin(2, 1_500_000)]}
    assert _gc([S1, S2], events, 2, n=2)[0][0] == 1
    corrected = [*first, ev("VOID", voids=[first[1].seq]), fin(2, "3:59:00", place=1)]
    corrected.append(ev("VOID", voids=[first[0].seq]))
    corrected.append(fin(1, "4:00:00", place=2))
    events[1] = corrected
    assert _gc([S1, S2], events, 2, n=2)[0][0] == 2


def test_disqualified_rider_with_later_entries_is_out_everywhere() -> None:
    events = {
        1: [*road_finishes((1, "4:00:00"), (2, "4:00:30")), ev("DISQUALIFICATION", [1])],
        2: [fin(1, 1_400_000), fin(2, 1_500_000)],
    }
    outcome = calculate(SETTINGS, entries(2), [S1, S2], events, 2)
    assert [s.subject_id for s in outcome.gc] == [2]
    assert [r.entry_id for r in outcome.rows] == [2]
    assert outcome.out == (1,)


def test_abandon_leaves_gc() -> None:
    events = {1: [*road_finishes((1, "4:00:00")), ev("ABANDON", [2], status="DNF")]}
    outcome = calculate(SETTINGS, entries(2), [S1], events, 1)
    assert [s.subject_id for s in outcome.gc] == [1] and outcome.out == (2,)


def test_rider_still_on_the_road_is_not_ranked() -> None:
    events = {1: road_finishes((1, "4:00:00"), (2, "4:00:00.500"))}
    outcome = calculate(SETTINGS, entries(3), [S1], events, 1)
    assert [s.subject_id for s in outcome.gc] == [1, 2]
    assert outcome.out == ()


def test_cancelled_stage_is_skipped() -> None:
    cancelled = StageIn(stage_id=2, number=2, stage_type="ITT", distance_km=20, cancelled=True)
    events = {1: road_finishes((1, "4:00:00"), (2, "4:00:30")), 2: [fin(2, 1_000_000)]}
    outcome = calculate(SETTINGS, entries(2), [S1, cancelled], events, 2)
    assert [(s.subject_id, s.value) for s in outcome.gc] == [(1, 14_390), (2, 14_424)]


def test_summit_finish_stage_has_no_final_km_check() -> None:
    events = {
        3: [
            *road_finishes((1, "4:00:00"), (2, "4:00:30")),
            ev("INCIDENT", [2], incident="CRASH", km=149.5),
        ]
    }
    outcome = calculate(SETTINGS, entries(2), [S3], events, 3)
    assert outcome.checks == ()


def test_one_day_race_has_stage_result_only() -> None:
    one_day = default_settings("ONE_DAY", 2026)
    events = {1: road_finishes((1, "4:00:00"), (2, "4:00:30"))}
    outcome = calculate(one_day, entries(2), [S1], events, 1)
    assert [r.official_place for r in outcome.rows] == [1, 2]
    assert outcome.gc == () and outcome.jerseys == {}
