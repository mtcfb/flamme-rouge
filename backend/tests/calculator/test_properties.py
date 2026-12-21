"""Properties that must hold for any race, checked on random finishes (Hypothesis)."""

import random

from hypothesis import given, settings
from hypothesis import strategies as st

from app.calculator.calculate import calculate
from app.calculator.settings import default_settings
from app.calculator.types import EventIn, StageIn
from tests.calculator.helpers import entries

SETTINGS = default_settings("STAGE_RACE", 2026)
TYPES = ("FLAT", "HILLY", "ITT", "MOUNTAIN")


@st.composite
def races(draw: st.DrawFn) -> tuple[int, list[StageIn], dict[int, list[EventIn]]]:
    riders = draw(st.integers(min_value=10, max_value=48))
    stage_count = draw(st.integers(min_value=1, max_value=4))
    stages: list[StageIn] = []
    events: dict[int, list[EventIn]] = {}
    seq = 0
    for number in range(1, stage_count + 1):
        stage_type = draw(st.sampled_from(TYPES))
        stages.append(
            StageIn(stage_id=number, number=number, stage_type=stage_type, distance_km=150)
        )
        order = draw(st.permutations(list(range(1, riders + 1))))
        gaps = draw(st.lists(st.integers(0, 4000), min_size=riders, max_size=riders))
        time = 14_400_000 if stage_type != "ITT" else 1_500_000
        stage_events = []
        for place, (entry_id, gap) in enumerate(zip(order, gaps, strict=True), start=1):
            time += gap
            seq += 1
            payload = {"place": None if stage_type == "ITT" else place, "time_ms": time}
            stage_events.append(EventIn(seq, "FINISH", (entry_id,), payload))
        events[number] = stage_events
    return riders, stages, events


@settings(max_examples=60, deadline=None)
@given(races())
def test_leader_gap_is_zero_and_gaps_never_shrink_down_the_gc(race) -> None:
    riders, stages, events = race
    outcome = calculate(SETTINGS, entries(riders), stages, events, stages[-1].stage_id)
    gaps = [s.gap for s in outcome.gc]
    assert gaps[0] == 0
    assert gaps == sorted(gaps)
    assert [s.rank for s in outcome.gc] == list(range(1, len(outcome.gc) + 1))


@settings(max_examples=40, deadline=None)
@given(races(), st.randoms(use_true_random=False))
def test_entry_order_does_not_change_result(race, rnd: random.Random) -> None:
    riders, stages, events = race
    shuffled: dict[int, list[EventIn]] = {}
    for stage_id, stage_events in events.items():
        copy = list(stage_events)
        rnd.shuffle(copy)
        seqs = sorted(e.seq for e in stage_events)
        shuffled[stage_id] = [
            EventIn(s, e.kind, e.entry_ids, e.payload) for s, e in zip(seqs, copy, strict=True)
        ]
    through = stages[-1].stage_id
    assert calculate(SETTINGS, entries(riders), stages, shuffled, through) == calculate(
        SETTINGS, entries(riders), stages, events, through
    )


@settings(max_examples=40, deadline=None)
@given(races())
def test_every_rider_appears_once_in_each_result(race) -> None:
    riders, stages, events = race
    outcome = calculate(SETTINGS, entries(riders), stages, events, stages[-1].stage_id)
    assert sorted(r.entry_id for r in outcome.rows) == list(range(1, riders + 1))
    assert len({s.subject_id for s in outcome.gc}) == len(outcome.gc)
