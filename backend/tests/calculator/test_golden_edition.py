"""A whole mini edition against values worked out by hand (golden/mini_edition.json).

The expected file was written before the code ran on it; when this test fails, check the
hand calculation as well as the code, and say which was wrong in the commit.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from app.calculator.calculate import calculate
from app.calculator.settings import default_settings
from app.calculator.types import CheckpointIn, StageIn, StageOutcome
from tests.calculator.helpers import entries, ev, fin, passage

GOLDEN = json.loads((Path(__file__).parent / "golden" / "mini_edition.json").read_text("utf-8"))
SETTINGS = default_settings("STAGE_RACE", 2026)

STAGES = [
    StageIn(
        stage_id=1,
        number=1,
        stage_type="FLAT",
        distance_km=160,
        checkpoints=(
            CheckpointIn(checkpoint_id=1, kind="SPRINT", km=80, bonus=True),
            CheckpointIn(checkpoint_id=2, kind="CLIMB", km=100, category="3"),
        ),
    ),
    StageIn(stage_id=2, number=2, stage_type="ITT", distance_km=20),
    StageIn(
        stage_id=3,
        number=3,
        stage_type="MOUNTAIN",
        distance_km=150,
        summit_finish=True,
        checkpoints=(
            CheckpointIn(checkpoint_id=3, kind="CLIMB", km=100, category="1"),
            CheckpointIn(checkpoint_id=4, kind="CLIMB", km=150, category="HC"),
        ),
    ),
]


def _road(*rows: tuple[int, str]) -> list:
    return [fin(entry, time, place=i + 1) for i, (entry, time) in enumerate(rows)]


EVENTS = {
    1: [
        passage(1, 4, 1),
        passage(1, 7, 2),
        passage(1, 1, 3),
        passage(2, 8, 1),
        passage(2, 5, 2),
        *_road(
            (1, "3:40:00.200"),
            (4, "3:40:00.500"),
            (7, "3:40:00.900"),
            (10, "3:40:01.300"),
            (2, "3:40:01.800"),
            (5, "3:40:03.000"),
            (8, "3:40:03.400"),
            (11, "3:40:03.900"),
            (3, "3:40:10.000"),
            (6, "3:40:10.100"),
            (9, "3:40:10.700"),
            (12, "3:40:20.000"),
        ),
        ev("RELEGATION", [4]),
    ],
    2: [
        fin(1, 1_500_400),
        fin(2, 1_510_000),
        fin(3, 1_495_900),
        fin(4, 1_505_000),
        fin(5, 1_500_700),
        fin(6, 1_530_000),
        fin(7, 1_498_000),
        fin(8, 1_500_400),
        ev("ABANDON", [9], status="DNF"),
        fin(10, 1_520_000),
        fin(11, 1_540_000),
        fin(12, 1_499_500),
    ],
    3: [
        passage(3, 5, 1),
        passage(3, 3, 2),
        passage(3, 12, 3),
        passage(3, 8, 4),
        *_road(
            (3, "4:20:00.000"),
            (8, "4:20:00.600"),
            (1, "4:20:05.000"),
            (7, "4:20:05.500"),
            (5, "4:20:20.000"),
            (12, "4:20:20.300"),
            (4, "4:21:00.000"),
            (2, "4:21:00.900"),
            (10, "4:22:00.000"),
            (6, "4:25:00.000"),
            (11, "4:30:00.000"),
        ),
        ev("PENALTY", [10], penalty="TIME", amount=20),
    ],
}


def _actual(outcome: StageOutcome) -> dict[str, Any]:
    def pairs(standings: Any) -> list[list[int]]:
        return [[s.subject_id, s.value] for s in standings]

    def triples(standings: Any) -> list[list[int]]:
        return [[s.subject_id, s.value, s.gap] for s in standings]

    return {
        "stage_id": outcome.stage_id,
        "result": [
            [r.entry_id, r.official_place, r.official_time_ms, r.status] for r in outcome.rows
        ],
        "gc": triples(outcome.gc),
        "points": pairs(outcome.points),
        "mountains": pairs(outcome.mountains),
        "youth": triples(outcome.youth),
        "team_day": pairs(outcome.team_day),
        "team_gc": pairs(outcome.team_gc),
        "jerseys": dict(outcome.jerseys),
        "out": list(outcome.out),
    }


@pytest.mark.parametrize("expected", GOLDEN["stages"], ids=lambda s: f"stage-{s['stage_id']}")
def test_golden_edition_after_each_stage(expected: dict[str, Any]) -> None:
    outcome = calculate(
        SETTINGS,
        entries(12, young=GOLDEN["riders"]["young"]),
        STAGES,
        EVENTS,
        expected["stage_id"],
    )
    actual = _actual(outcome)
    for name, value in expected.items():
        assert actual[name] == value, name


def test_golden_teams_match_the_entries_helper() -> None:
    teams = {str(e.team_id): [] for e in entries(12)}
    for e in entries(12):
        teams[str(e.team_id)].append(e.entry_id)
    assert teams == GOLDEN["riders"]["teams"]
