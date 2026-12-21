"""The one entry point: everything the public sees after a stage, from settings and events.

``calculate`` replays every stage up to ``through_stage_id`` (spec §7.7). It is pure: the
same input always gives the same output, so any version can be rebuilt from the log.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from app.calculator.checks import apply_decisions, build_rows
from app.calculator.gc import GcTotal, rank_gc
from app.calculator.scoring import passages, penalties, score_stage
from app.calculator.settings import RuleSettings
from app.calculator.types import EntryIn, EventIn, StageIn, StageOutcome, StageRow

OUT_STATUSES = frozenset({"DNS", "DNF", "OTL", "DSQ"})


@dataclass
class Replay:
    """What the replay keeps between stages. Later classifications read it too."""

    gc: dict[int, GcTotal] = field(default_factory=dict)
    stages: list[tuple[StageIn, list[StageRow], dict[int, dict[str, int]]]] = field(
        default_factory=list
    )
    out: set[int] = field(default_factory=set)
    missing: set[int] = field(default_factory=set)

    def ranked(self) -> set[int]:
        """Riders who are still in and have a finish on every stage so far."""
        return set(self.gc) - self.out - self.missing


def replay(
    settings: RuleSettings,
    entries: Sequence[EntryIn],
    stages: Sequence[StageIn],
    events: Mapping[int, Sequence[EventIn]],
    through_stage_id: int,
) -> tuple[Replay, StageOutcome]:
    state = Replay()
    ordered = sorted(stages, key=lambda s: s.number)
    through = next(s for s in ordered if s.stage_id == through_stage_id)
    outcome = StageOutcome(stage_id=through_stage_id, rows=(), passages={}, checks=())
    for stage in ordered:
        if stage.number > through.number:
            break
        if stage.cancelled:
            continue
        starters = {e.entry_id for e in entries if e.entry_id not in state.out}
        stage_events = events.get(stage.stage_id, ())
        rows = build_rows(stage, starters, stage_events)
        rows, checks = apply_decisions(stage, rows, stage_events, settings, starters)
        stage_passages = passages(stage_events, starters)
        rows = score_stage(settings, stage, rows, stage_passages)
        stage_penalties = {k: v for k, v in penalties(stage_events).items() if k in starters}

        state.out |= {r.entry_id for r in rows if r.status in OUT_STATUSES}
        finished = {r.entry_id: r for r in rows if r.status == "FINISHED" and r.official_place}
        for entry_id in starters - state.out:
            row = finished.get(entry_id)
            total = state.gc.setdefault(entry_id, GcTotal())
            if row is None or row.official_time_ms is None or row.official_place is None:
                continue
            total.add_stage(
                row.official_time_ms,
                row.official_place,
                row.bonus_s,
                stage_penalties.get(entry_id, {}).get("TIME", 0),
                stage.stage_type == "ITT",
            )
        # still on the road (live stage), or unaccounted: not ranked until there is a finish
        state.missing |= starters - state.out - set(finished)
        state.stages.append((stage, rows, stage_penalties))
        outcome = StageOutcome(
            stage_id=stage.stage_id,
            rows=tuple(rows),
            passages=stage_passages,
            checks=tuple(checks),
        )
    return state, outcome


def calculate(
    settings: RuleSettings,
    entries: Sequence[EntryIn],
    stages: Sequence[StageIn],
    events: Mapping[int, Sequence[EventIn]],
    through_stage_id: int,
) -> StageOutcome:
    """Stage result and classifications after ``through_stage_id``."""
    state, outcome = replay(settings, entries, stages, events, through_stage_id)
    if settings.kind == "ONE_DAY":
        return outcome
    return StageOutcome(
        stage_id=outcome.stage_id,
        rows=outcome.rows,
        passages=outcome.passages,
        checks=outcome.checks,
        gc=tuple(rank_gc({k: v for k, v in state.gc.items() if k in state.ranked()})),
        out=tuple(sorted(state.out)),
    )
