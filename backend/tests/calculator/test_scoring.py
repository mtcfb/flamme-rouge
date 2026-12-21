from app.calculator.checks import build_rows
from app.calculator.scoring import passages, penalties, score_stage
from app.calculator.settings import default_settings
from app.calculator.types import CheckpointIn, StageIn
from tests.calculator.helpers import ev, fin, passage, road_finishes

SETTINGS = default_settings("STAGE_RACE", 2026)
FLAT = StageIn(stage_id=1, number=1, stage_type="FLAT", distance_km=180)


def _scored(stage, starters, events):
    rows = build_rows(stage, starters, events)
    return {r.entry_id: r for r in score_stage(SETTINGS, stage, rows, passages(events, starters))}


def test_photo_finish_swap_moves_bonus_and_points() -> None:
    # spec §7.0: after the swap bib 3 has 6 s and 30 points, bib 24 has 4 s and 20 points
    swapped = road_finishes(
        (11, "4:12:07.310"),
        (3, "4:12:07.450"),
        (24, "4:12:07.470"),
        (15, "4:12:08.350"),
        (42, "4:12:09.480"),
    )
    rows = _scored(FLAT, {11, 3, 24, 15, 42}, swapped)
    assert (rows[3].bonus_s, rows[3].points) == (6, 30)
    assert (rows[24].bonus_s, rows[24].points) == (4, 20)
    assert rows[3].official_time_ms == rows[24].official_time_ms
    assert (rows[11].bonus_s, rows[11].points) == (10, 50)


def test_no_bonus_in_time_trial() -> None:
    itt = StageIn(stage_id=2, number=2, stage_type="ITT", distance_km=20)
    rows = _scored(itt, {1, 2}, [fin(1, 1_500_000), fin(2, 1_510_000)])
    assert rows[1].bonus_s == 0 and rows[1].points == 20


def test_itt_tied_riders_share_points() -> None:
    itt = StageIn(stage_id=2, number=2, stage_type="ITT", distance_km=20)
    rows = _scored(itt, {1, 2, 3}, [fin(1, 1_500_000), fin(2, 1_500_000), fin(3, 1_501_000)])
    assert [rows[i].points for i in (1, 2, 3)] == [20, 20, 15]


def test_only_three_bonus_sprints_count() -> None:
    sprints = tuple(
        CheckpointIn(checkpoint_id=c, kind="SPRINT", km=20.0 * c, bonus=True) for c in (1, 2, 3, 4)
    )
    stage = StageIn(stage_id=1, number=1, stage_type="FLAT", distance_km=180, checkpoints=sprints)
    events = [passage(c, 7, 1) for c in (1, 2, 3, 4)]
    events += road_finishes((1, "4:00:00"), (7, "4:00:00.100"))
    rows = _scored(stage, {1, 7}, events)
    assert rows[7].bonus_s == 3 * 3 + 6  # three bonus sprints, then 2nd at the finish
    assert rows[7].points == 4 * 20 + 30  # every sprint still gives points


def test_climb_on_a_climb_point_uses_passages() -> None:
    climb = CheckpointIn(checkpoint_id=5, kind="CLIMB", km=96, category="2")
    stage = StageIn(
        stage_id=1, number=1, stage_type="MOUNTAIN", distance_km=148, checkpoints=(climb,)
    )
    events = [passage(5, 3, 1), passage(5, 1, 2), *road_finishes((1, "4:00:00"), (3, "4:01:00"))]
    rows = _scored(stage, {1, 3}, events)
    assert (rows[3].mountain_points, rows[1].mountain_points) == (5, 3)


def test_climb_at_finish_scored_from_stage_result_with_relegation_applied() -> None:
    summit = CheckpointIn(checkpoint_id=9, kind="CLIMB", km=148, category="HC")
    stage = StageIn(
        stage_id=6,
        number=6,
        stage_type="MOUNTAIN",
        distance_km=148,
        summit_finish=True,
        checkpoints=(summit,),
    )
    events = road_finishes((1, "4:38:12"), (2, "4:38:12.500"), (3, "4:38:40"))
    events.append(ev("RELEGATION", [1]))
    rows = _scored(stage, {1, 2, 3}, events)
    assert [rows[i].mountain_points for i in (2, 1, 3)] == [20, 15, 12]


def test_removed_rider_passage_place_not_closed_up() -> None:
    sprint = CheckpointIn(checkpoint_id=1, kind="SPRINT", km=50, bonus=True)
    stage = StageIn(stage_id=1, number=1, stage_type="FLAT", distance_km=180, checkpoints=(sprint,))
    events = [passage(1, 4, 1), passage(1, 5, 2)]
    events += road_finishes((4, "4:00:00"), (5, "4:00:00.500"), (6, "4:00:00.900"))
    events.append(ev("DISQUALIFICATION", [4]))
    rows = _scored(stage, {4, 5, 6}, events)
    assert rows[4].points == 0 and rows[4].bonus_s == 0
    # rider 5 keeps second-place sprint points; at the finish places close up
    assert rows[5].points == 17 + 50 and rows[5].bonus_s == 2 + 10


def test_penalties_add_up_per_kind() -> None:
    events = [
        ev("PENALTY", [3], penalty="TIME", amount=20),
        ev("PENALTY", [3], penalty="TIME", amount=10),
        ev("PENALTY", [3], penalty="POINTS", amount=13),
    ]
    assert penalties(events) == {3: {"TIME": 30, "POINTS": 13, "MOUNTAINS": 0}}


def test_voided_penalty_does_not_count() -> None:
    penalty = ev("PENALTY", [3], penalty="TIME", amount=20)
    assert penalties([penalty, ev("VOID", voids=[penalty.seq])]) == {}
