"""Points, mountains, youth and team classifications (spec §7.7).

Every classification ranks only riders who are still in the race. A rider who leaves
leaves all of them at once (spec §7.5).
"""

from collections import Counter, defaultdict
from collections.abc import Callable, Collection, Hashable, Mapping, Sequence
from datetime import date

from app.calculator.played import Played
from app.calculator.types import EntryIn, Standing

CLIMB_ORDER = ("HC", "1", "2", "3", "4")


def _rank(
    values: Mapping[int, int], tie_break: Callable[[int], Hashable], higher_is_better: bool
) -> list[Standing]:
    sign = -1 if higher_is_better else 1
    order = sorted(values, key=lambda s: (sign * values[s], tie_break(s), s))
    if not order:
        return []
    best = values[order[0]]
    return [
        Standing(rank=i + 1, subject_id=s, value=values[s], gap=abs(best - values[s]))
        for i, s in enumerate(order)
    ]


def points(
    played: Sequence[Played], ranked: Collection[int], gc_rank: Mapping[int, int]
) -> list[Standing]:
    """Points minus points penalties, totals above zero only. Ties: stage wins, then
    sprint wins, then GC."""
    totals: Counter[int] = Counter()
    stage_wins: Counter[int] = Counter()
    sprint_wins: Counter[int] = Counter()
    for p in played:
        for row in p.rows:
            totals[row.entry_id] += row.points - p.penalty(row.entry_id, "POINTS")
        if (winner := p.winner()) is not None:
            stage_wins[winner] += 1
        for checkpoint in p.stage.checkpoints:
            if checkpoint.kind == "SPRINT" and (first := p.first_over(checkpoint)) is not None:
                sprint_wins[first] += 1
    values = {e: v for e, v in totals.items() if e in ranked and v > 0}
    return _rank(
        values,
        lambda e: (-stage_wins[e], -sprint_wins[e], gc_rank.get(e, 0)),
        higher_is_better=True,
    )


def mountains(
    played: Sequence[Played], ranked: Collection[int], gc_rank: Mapping[int, int]
) -> list[Standing]:
    """Climb points minus mountains penalties, above zero only. Ties: first places on the
    hardest climbs (HC, then 1, 2, 3, 4), then GC."""
    totals: Counter[int] = Counter()
    firsts: dict[int, Counter[str]] = defaultdict(Counter)
    for p in played:
        for row in p.rows:
            totals[row.entry_id] += row.mountain_points - p.penalty(row.entry_id, "MOUNTAINS")
        for checkpoint in p.stage.checkpoints:
            if checkpoint.kind != "CLIMB" or checkpoint.category is None:
                continue
            if (first := p.first_over(checkpoint)) is not None:
                firsts[first][checkpoint.category] += 1
    values = {e: v for e, v in totals.items() if e in ranked and v > 0}
    return _rank(
        values,
        lambda e: (tuple(-firsts[e][c] for c in CLIMB_ORDER), gc_rank.get(e, 0)),
        higher_is_better=True,
    )


def youth(
    gc: Sequence[Standing], entries: Collection[EntryIn], born_on_or_after: date
) -> list[Standing]:
    """The GC limited to young riders, ranked again from 1."""
    young = {e.entry_id for e in entries if e.birth_date >= born_on_or_after}
    rows = [s for s in gc if s.subject_id in young]
    if not rows:
        return []
    best = rows[0].value
    return [
        Standing(rank=i + 1, subject_id=s.subject_id, value=s.value, gap=s.value - best)
        for i, s in enumerate(rows)
    ]


TEAM_COUNTED = 3


def team_day(p: Played, team_of: Mapping[int, int]) -> list[Standing]:
    """Sum of the three best stage times in whole seconds, no penalties. Teams with fewer
    than three finishers that day are out. Ties: sum of those places, then the best place."""
    by_team: dict[int, list[tuple[int, int]]] = defaultdict(list)
    for row in p.rows:
        if row.status != "FINISHED" or row.official_time_ms is None or not row.official_place:
            continue
        by_team[team_of[row.entry_id]].append((row.official_time_ms // 1000, row.official_place))
    values: dict[int, int] = {}
    places: dict[int, tuple[int, int]] = {}
    for team, results in by_team.items():
        if len(results) < TEAM_COUNTED:
            continue
        best = sorted(results)[:TEAM_COUNTED]
        values[team] = sum(t for t, _ in best)
        places[team] = (sum(pl for _, pl in best), min(pl for _, pl in best))
    return _rank(values, lambda t: places[t], higher_is_better=False)


def team_gc(
    played: Sequence[Played],
    team_of: Mapping[int, int],
    ranked: Collection[int],
    gc_rank: Mapping[int, int],
) -> tuple[list[Standing], list[Standing]]:
    """Team GC (sum of day totals) and the last day's ranking. Ties: day wins, then
    second places, and so on, then the team's best rider in GC.

    Only teams with three riders still in the race, and a day total on every stage, are
    ranked.
    """
    totals: Counter[int] = Counter()
    days: Counter[int] = Counter()
    day_places: dict[int, Counter[int]] = defaultdict(Counter)
    day: list[Standing] = []
    for p in played:
        day = team_day(p, team_of)
        for standing in day:
            totals[standing.subject_id] += standing.value
            days[standing.subject_id] += 1
            day_places[standing.subject_id][standing.rank] += 1
    riders_left = Counter(team_of[e] for e in ranked)
    best_rider: dict[int, int] = {}
    for entry_id, rank in gc_rank.items():
        team = team_of[entry_id]
        best_rider[team] = min(best_rider.get(team, rank), rank)
    values = {
        t: v for t, v in totals.items() if riders_left[t] >= TEAM_COUNTED and days[t] == len(played)
    }
    places = range(1, len(totals) + 1)
    standings = _rank(
        values,
        lambda t: (tuple(-day_places[t][r] for r in places), best_rider.get(t, 0)),
        higher_is_better=False,
    )
    return standings, day
