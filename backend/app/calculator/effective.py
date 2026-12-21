"""Events that still count: the log is never edited, a correction voids entries (ADR-003)."""

from collections.abc import Sequence

from app.calculator.types import EventIn


def effective_events(events: Sequence[EventIn]) -> list[EventIn]:
    """Drop voided events and the VOIDs themselves; keep the rest in ``seq`` order."""
    voided = {seq for e in events if e.kind == "VOID" for seq in e.payload.get("voids", ())}
    return sorted(
        (e for e in events if e.kind != "VOID" and e.seq not in voided), key=lambda e: e.seq
    )
