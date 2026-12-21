"""Scoring a stage (spec §7.2, §7.6): bonuses, points, climb points and penalties."""

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace

from app.calculator.effective import effective_events
from app.calculator.settings import RuleSettings
from app.calculator.types import CheckpointIn, EventIn, StageIn, StageRow

MAX_BONUS_SPRINTS = 3


def passages(events: Sequence[EventIn], starters: Collection[int]) -> dict[int, tuple[int, ...]]:
    """Riders per checkpoint in passage order. A later passage for the same rider replaces
    the earlier one only through a VOID, so the latest effective one is kept."""
    latest: dict[tuple[int, int], int] = {}
    for e in effective_events(events):
        if e.kind == "PASSAGE" and e.entry_ids and e.entry_ids[0] in starters:
            latest[(e.payload["checkpoint_id"], e.entry_ids[0])] = e.payload["place"]
    by_checkpoint: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for (checkpoint_id, entry_id), place in latest.items():
        by_checkpoint[checkpoint_id].append((place, entry_id))
    return {cp: tuple(e for _, e in sorted(riders)) for cp, riders in by_checkpoint.items()}


def score_stage(
    settings: RuleSettings,
    stage: StageIn,
    rows: Sequence[StageRow],
    stage_passages: Mapping[int, Sequence[int]],
) -> list[StageRow]:
    """Fill ``bonus_s``, ``points`` and ``mountain_points`` on each row.

    Removed riders score nothing, and passage places do not close up after a removal.
    """
    bonus: dict[int, int] = defaultdict(int)
    points: dict[int, int] = defaultdict(int)
    climbs: dict[int, int] = defaultdict(int)
    scoring = {r.entry_id for r in rows if r.status == "FINISHED" and r.official_place}
    by_place = sorted(
        (r for r in rows if r.entry_id in scoring), key=lambda r: r.official_place or 0
    )

    finish_scale = settings.finish_points[stage.stage_type]
    for row in by_place:
        place = row.official_place or 0
        if place <= len(finish_scale):
            points[row.entry_id] += finish_scale[place - 1]
        if stage.stage_type != "ITT" and place <= len(settings.finish_bonuses_s):
            bonus[row.entry_id] += settings.finish_bonuses_s[place - 1]

    bonus_sprints = sorted(
        (c for c in stage.checkpoints if c.kind == "SPRINT" and c.bonus), key=lambda c: c.km
    )[:MAX_BONUS_SPRINTS]
    for checkpoint in stage.checkpoints:
        order = list(stage_passages.get(checkpoint.checkpoint_id, ()))
        if checkpoint.kind == "SPRINT":
            _award(order, settings.sprint_points, scoring, points)
            if checkpoint in bonus_sprints:
                _award(order, settings.sprint_bonuses_s, scoring, bonus)
        elif _at_finish(stage, checkpoint):
            # a climb on the finish line is scored from the stage result, relegations applied
            _award(
                [r.entry_id for r in by_place], _climb_scale(settings, checkpoint), scoring, climbs
            )
        else:
            _award(order, _climb_scale(settings, checkpoint), scoring, climbs)

    return [
        replace(
            r,
            bonus_s=bonus.get(r.entry_id, 0),
            points=points.get(r.entry_id, 0),
            mountain_points=climbs.get(r.entry_id, 0),
        )
        for r in rows
    ]


def _at_finish(stage: StageIn, checkpoint: CheckpointIn) -> bool:
    return checkpoint.km >= stage.distance_km


def _climb_scale(settings: RuleSettings, checkpoint: CheckpointIn) -> tuple[int, ...]:
    return settings.climb_points.get(checkpoint.category or "", ())


def _award(
    order: Sequence[int], scale: Sequence[int], scoring: Collection[int], into: dict[int, int]
) -> None:
    for index, entry_id in enumerate(order[: len(scale)]):
        if entry_id in scoring:
            into[entry_id] += scale[index]


def penalties(events: Sequence[EventIn]) -> dict[int, dict[str, int]]:
    """Per entry ``{"TIME": s, "POINTS": n, "MOUNTAINS": n}`` from effective penalties."""
    result: dict[int, dict[str, int]] = {}
    for e in effective_events(events):
        if e.kind != "PENALTY":
            continue
        for entry_id in e.entry_ids:
            totals = result.setdefault(entry_id, {"TIME": 0, "POINTS": 0, "MOUNTAINS": 0})
            totals[e.payload["penalty"]] += int(e.payload["amount"])
    return result
