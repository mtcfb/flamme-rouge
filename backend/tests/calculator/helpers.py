"""Small builders for calculator tests."""

from collections.abc import Iterable
from datetime import date
from typing import Any

from app.calculator.timefmt import parse_time
from app.calculator.types import EntryIn, EventIn, EventKind

_seq = 0


def ev(kind: EventKind, entry_ids: Iterable[int] = (), **payload: Any) -> EventIn:
    global _seq
    _seq += 1
    return EventIn(seq=_seq, kind=kind, entry_ids=tuple(entry_ids), payload=payload)


def fin(entry_id: int, time: str | int, place: int | None = None) -> EventIn:
    """A FINISH event; ``time`` as ``h:mm:ss.fff`` or ms."""
    ms = parse_time(time) if isinstance(time, str) else time
    return ev("FINISH", [entry_id], place=place, time_ms=ms)


def entries(n: int, team_size: int = 3, young: Iterable[int] = ()) -> list[EntryIn]:
    """Entries 1..n in teams of ``team_size``; the ids in ``young`` are born in 2004."""
    young = set(young)
    return [
        EntryIn(
            entry_id=i,
            bib=i,
            team_id=(i - 1) // team_size + 1,
            birth_date=date(2004 if i in young else 1995, 5, 1),
        )
        for i in range(1, n + 1)
    ]


def passage(checkpoint_id: int, entry_id: int, place: int) -> EventIn:
    return ev("PASSAGE", [entry_id], checkpoint_id=checkpoint_id, place=place, time_ms=None)


def road_finishes(*rows: tuple[int, str | int]) -> list[EventIn]:
    """FINISH events with places 1..n in the order given."""
    return [fin(entry, time, place=i + 1) for i, (entry, time) in enumerate(rows)]
