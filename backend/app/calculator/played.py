"""One stage as the replay saw it; the classifications read these."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from app.calculator.types import CheckpointIn, StageIn, StageRow


@dataclass(frozen=True)
class Played:
    stage: StageIn
    rows: Sequence[StageRow]
    penalties: Mapping[int, Mapping[str, int]]
    passages: Mapping[int, Sequence[int]]

    def penalty(self, entry_id: int, kind: str) -> int:
        return self.penalties.get(entry_id, {}).get(kind, 0)

    def winner(self) -> int | None:
        return next((r.entry_id for r in self.rows if r.official_place == 1), None)

    def first_over(self, checkpoint: CheckpointIn) -> int | None:
        """First rider over a sprint or climb; a climb on the line goes by the result."""
        if checkpoint.kind == "CLIMB" and checkpoint.km >= self.stage.distance_km:
            return self.winner()
        order = self.passages.get(checkpoint.checkpoint_id, ())
        return order[0] if order else None
