"""Small builders for calculator tests."""

from collections.abc import Iterable
from typing import Any

from app.calculator.timefmt import parse_time
from app.calculator.types import EventIn, EventKind

_seq = 0


def ev(kind: EventKind, entry_ids: Iterable[int] = (), **payload: Any) -> EventIn:
    global _seq
    _seq += 1
    return EventIn(seq=_seq, kind=kind, entry_ids=tuple(entry_ids), payload=payload)


def fin(entry_id: int, time: str | int, place: int | None = None) -> EventIn:
    """A FINISH event; ``time`` as ``h:mm:ss.fff`` or ms."""
    ms = parse_time(time) if isinstance(time, str) else time
    return ev("FINISH", [entry_id], place=place, time_ms=ms)


def road_finishes(*rows: tuple[int, str | int]) -> list[EventIn]:
    """FINISH events with places 1..n in the order given."""
    return [fin(entry, time, place=i + 1) for i, (entry, time) in enumerate(rows)]
