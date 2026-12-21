from dataclasses import replace
from datetime import date

from app.calculator import classifications
from app.calculator.calculate import calculate
from app.calculator.jerseys import assign
from app.calculator.played import Played
from app.calculator.settings import default_settings
from app.calculator.types import CheckpointIn, StageIn, StageRow, Standing
from tests.calculator.helpers import entries, ev, passage, road_finishes

SETTINGS = default_settings("STAGE_RACE", 2026)
SPRINT = CheckpointIn(checkpoint_id=1, kind="SPRINT", km=60, bonus=True)
CAT1 = CheckpointIn(checkpoint_id=2, kind="CLIMB", km=90, category="1")
HC = CheckpointIn(checkpoint_id=3, kind="CLIMB", km=120, category="HC")
STAGE = StageIn(
    stage_id=1, number=1, stage_type="HILLY", distance_km=160, checkpoints=(SPRINT, CAT1, HC)
)


def row(entry_id: int, place: int, points: int = 0, mountains: int = 0, time_s: int = 14_400):
    return StageRow(
        entry_id, "FINISHED", place, time_s * 1000, 1, time_s * 1000, place, 0, points, mountains
    )


def played(rows, passages=None, penalties=None, stage=STAGE):
    return Played(stage, rows, penalties or {}, passages or {})


def ids(standings):
    return [s.subject_id for s in standings]


def test_points_ties_stage_wins_then_sprint_wins_then_gc() -> None:
    gc_rank = {1: 3, 2: 2, 3: 1}
    # 1 won the stage; 2 and 3 have no stage win, 3 won the sprint
    p = played([row(1, 1, 30), row(2, 2, 30), row(3, 3, 30)], passages={1: (3, 2, 1)})
    assert ids(classifications.points([p], {1, 2, 3}, gc_rank)) == [1, 3, 2]
    # nobody won anything: GC decides
    p = played([row(9, 1, 0), row(1, 2, 30), row(2, 3, 30)])
    assert ids(classifications.points([p], {1, 2, 9}, {1: 2, 2: 1, 9: 3})) == [2, 1]


def test_points_penalty_and_zero_totals_left_out() -> None:
    p = played([row(1, 1, 30), row(2, 2, 10)], penalties={2: {"POINTS": 10}})
    standings = classifications.points([p], {1, 2}, {1: 1, 2: 2})
    assert [(s.subject_id, s.value, s.gap) for s in standings] == [(1, 30, 0)]


def test_mountains_ties_by_hardest_category_first_places() -> None:
    # 1 was first on the Cat 1, 2 first on the HC: same points, the HC wins
    p = played([row(1, 2, 0, 20), row(2, 3, 0, 20), row(3, 1)], passages={2: (1, 2), 3: (2, 1)})
    assert ids(classifications.mountains([p], {1, 2, 3}, {1: 1, 2: 2, 3: 3})) == [2, 1]


def test_youth_uses_birth_date_limit() -> None:
    gc = [Standing(1, 1, 100, 0), Standing(2, 2, 110, 10), Standing(3, 3, 130, 30)]
    young = entries(3, young=[2, 3])
    standings = classifications.youth(gc, young, date(2001, 1, 1))
    assert [(s.rank, s.subject_id, s.gap) for s in standings] == [(1, 2, 0), (2, 3, 20)]


def test_team_day_three_best_and_team_with_two_finishers_excluded() -> None:
    team_of = {1: 1, 2: 1, 3: 1, 4: 1, 5: 2, 6: 2}
    rows = [
        row(1, 1, time_s=100),
        row(5, 2, time_s=101),
        row(2, 3, time_s=102),
        row(3, 4, time_s=103),
        row(4, 5, time_s=200),
        row(6, 6, time_s=104),
    ]
    [team] = classifications.team_day(played(rows), team_of)
    assert (team.subject_id, team.value) == (1, 305)


def test_team_times_ignore_individual_penalties() -> None:
    team_of = {1: 1, 2: 1, 3: 1}
    p = played(
        [row(1, 1, time_s=100), row(2, 2, time_s=100), row(3, 3, time_s=100)],
        penalties={1: {"TIME": 60}},
    )
    assert classifications.team_day(p, team_of)[0].value == 300


def test_team_gc_ties_by_day_wins() -> None:
    team_of = {1: 1, 2: 1, 3: 1, 4: 2, 5: 2, 6: 2}
    day1 = played(
        [
            row(1, 1, time_s=100),
            row(2, 2, time_s=100),
            row(3, 3, time_s=100),
            row(4, 4, time_s=101),
            row(5, 5, time_s=101),
            row(6, 6, time_s=101),
        ]
    )
    day2 = played(
        [
            row(4, 1, time_s=100),
            row(5, 2, time_s=100),
            row(6, 3, time_s=100),
            row(1, 4, time_s=101),
            row(2, 5, time_s=101),
            row(3, 6, time_s=101),
        ]
    )
    day3 = played(
        [
            row(1, 1, time_s=100),
            row(4, 2, time_s=100),
            row(2, 3, time_s=100),
            row(5, 4, time_s=100),
            row(3, 5, time_s=100),
            row(6, 6, time_s=100),
        ]
    )
    gc_rank = {4: 1, 1: 2, 2: 3, 3: 4, 5: 5, 6: 6}
    standings, day = classifications.team_gc([day1, day2, day3], team_of, set(team_of), gc_rank)
    # equal totals (903 s); day 3 is a tie on time that team 1 wins on places, so team 1
    # has two day wins to one
    assert [s.value for s in standings] == [903, 903]
    assert ids(standings) == [1, 2] and ids(day) == [1, 2]


def test_team_with_two_riders_left_leaves_team_gc() -> None:
    team_of = {1: 1, 2: 1, 3: 1, 4: 2, 5: 2, 6: 2}
    p = played([row(i, i, time_s=100 + i) for i in range(1, 7)])
    standings, _ = classifications.team_gc([p], team_of, {1, 2, 4, 5, 6}, {})
    assert ids(standings) == [2]


def test_jersey_goes_to_next_rider_when_leader_wears_higher() -> None:
    gc = [Standing(1, 1, 0, 0), Standing(2, 2, 0, 0)]
    points = [Standing(1, 1, 80, 0), Standing(2, 3, 60, 20)]
    mountains = [Standing(1, 1, 30, 0), Standing(2, 3, 20, 10), Standing(3, 4, 5, 25)]
    youth = [Standing(1, 2, 0, 0), Standing(2, 4, 0, 5)]
    assert assign({"GC": gc, "POINTS": points, "MOUNTAINS": mountains, "YOUTH": youth}) == {
        "GC": 1,
        "POINTS": 3,
        "MOUNTAINS": 4,
        "YOUTH": 2,
    }


def test_jersey_left_out_when_nobody_can_wear_it() -> None:
    gc = [Standing(1, 1, 0, 0)]
    assert assign({"GC": gc, "POINTS": [Standing(1, 1, 50, 0)]}) == {"GC": 1}


def test_unused_classifications_are_left_out() -> None:
    settings = replace(SETTINGS, use_points=False, use_youth=False)
    events = {1: road_finishes((1, "4:00:00"), (2, "4:00:00.500"), (3, "4:00:30"))}
    outcome = calculate(settings, entries(3), [STAGE], events, 1)
    assert outcome.points == () and outcome.youth == ()
    assert set(outcome.jerseys) == {"GC"}


def test_calculate_fills_every_classification() -> None:
    events = {
        1: [
            passage(1, 3, 1),
            passage(2, 3, 1),
            passage(3, 2, 1),
            *road_finishes(
                (1, "4:00:00"),
                (2, "4:00:00.500"),
                (3, "4:00:30"),
                (4, "4:00:31"),
                (5, "4:00:32"),
                (6, "4:00:33"),
            ),
            ev("PENALTY", [1], penalty="POINTS", amount=5),
        ]
    }
    outcome = calculate(SETTINGS, entries(6, young=[3]), [STAGE], events, 1)
    assert ids(outcome.gc)[:2] == [1, 2]
    # 3: sprint 20 + third 22; 1: winner 30 minus a 5-point penalty; 2: second 25
    assert [(s.subject_id, s.value) for s in outcome.points][:3] == [(3, 42), (1, 25), (2, 25)]
    assert ids(outcome.mountains) == [2, 3]  # HC 20 beats Cat 1 10
    assert ids(outcome.youth) == [3]
    assert ids(outcome.team_gc) == [1, 2]
    assert outcome.jerseys == {"GC": 1, "POINTS": 3, "MOUNTAINS": 2}
