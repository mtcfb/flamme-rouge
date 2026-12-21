"""Stage result from the recorded finish: groups, relegations, removals, time trials."""

from collections.abc import Collection, Sequence
from dataclasses import replace

from app.calculator.groups import form_groups, group_times_ms
from app.calculator.types import EventIn, StageRow


def _by_place(finishes: Sequence[EventIn]) -> list[EventIn]:
    return sorted(finishes, key=lambda e: (e.payload["place"], e.payload["time_ms"], e.seq))


def order_road(
    finishes: Sequence[EventIn], relegated: Collection[int], removed: Collection[int]
) -> list[StageRow]:
    """Road stage result, in official order.

    Groups come from all finishers, removed riders included, so nobody else's time moves
    (spec §7.5). A relegated rider goes last in their own group; several keep their order
    (spec §7.2). Official places close up after removals; removed rows have no place and
    keep status FINISHED here: the caller sets their status.
    """
    ordered = _by_place(finishes)
    times = [e.payload["time_ms"] for e in ordered]
    groups = form_groups(times)
    official = group_times_ms(times, groups)
    rows = [
        StageRow(
            entry_id=e.entry_ids[0],
            status="FINISHED",
            raw_place=e.payload["place"],
            raw_time_ms=t,
            group=g,
            official_time_ms=o,
            official_place=None,
        )
        for e, t, g, o in zip(ordered, times, groups, official, strict=True)
    ]
    order = sorted(
        range(len(rows)), key=lambda i: (rows[i].group, rows[i].entry_id in relegated, i)
    )
    return renumber_road([rows[i] for i in order], removed)


def renumber_road(rows: Sequence[StageRow], removed: Collection[int]) -> list[StageRow]:
    """Number official places 1..n in the given order, skipping removed riders."""
    place = 0
    result = []
    for row in rows:
        if row.entry_id in removed or row.status != "FINISHED":
            result.append(replace(row, official_place=None))
        else:
            place += 1
            result.append(replace(row, official_place=place))
    return result


def order_itt(finishes: Sequence[EventIn], removed: Collection[int]) -> list[StageRow]:
    """Time trial: each rider keeps their own time; identical times share the place.

    Tied riders are listed by entry, not by the order the times were typed in, so the same
    times always give the same result.
    """
    ordered = sorted(finishes, key=lambda e: (e.payload["time_ms"], e.entry_ids[0]))
    rows = [
        StageRow(
            entry_id=e.entry_ids[0],
            status="FINISHED",
            raw_place=i + 1,
            raw_time_ms=e.payload["time_ms"],
            group=None,
            official_time_ms=e.payload["time_ms"],
            official_place=None,
        )
        for i, e in enumerate(ordered)
    ]
    return renumber_itt(rows, removed)


def renumber_itt(rows: Sequence[StageRow], removed: Collection[int]) -> list[StageRow]:
    """Competition ranking on time (1, 1, 3), skipping removed riders."""
    result = []
    counted = 0
    last_time: int | None = None
    last_place = 0
    for row in rows:
        if row.entry_id in removed or row.status != "FINISHED":
            result.append(replace(row, official_place=None))
            continue
        counted += 1
        if row.official_time_ms != last_time:
            last_place, last_time = counted, row.official_time_ms
        result.append(replace(row, official_place=last_place))
    return result
