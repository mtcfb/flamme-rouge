"""General classification (spec §7.7): total time minus bonuses plus time penalties."""

from collections.abc import Mapping
from dataclasses import dataclass

from app.calculator.types import Standing


@dataclass
class GcTotal:
    """What a rider has built up so far; all lower-is-better."""

    time_s: int = 0
    itt_fraction_ms: int = 0
    places: int = 0
    last_place: int = 0

    def add_stage(
        self, official_time_ms: int, place: int, bonus_s: int, penalty_s: int, itt: bool
    ) -> None:
        self.time_s += official_time_ms // 1000 - bonus_s + penalty_s
        if itt:
            self.itt_fraction_ms += official_time_ms % 1000
        self.places += place
        self.last_place = place


def rank_gc(totals: Mapping[int, GcTotal]) -> list[Standing]:
    """Rank on time; ties go to the sum of time-trial fractions, then the sum of places,
    then the place on the last stage ridden."""
    order = sorted(
        totals.items(),
        key=lambda item: (
            item[1].time_s,
            item[1].itt_fraction_ms,
            item[1].places,
            item[1].last_place,
            item[0],
        ),
    )
    if not order:
        return []
    leader = order[0][1].time_s
    return [
        Standing(rank=i + 1, subject_id=entry_id, value=t.time_s, gap=t.time_s - leader)
        for i, (entry_id, t) in enumerate(order)
    ]
