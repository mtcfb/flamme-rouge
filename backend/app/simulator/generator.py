"""A believable stage, as a list of timed steps of race-desk events (spec §9, the simulator).

Pure and deterministic: the same seed (the stage id) gives the same race. The simulator only
records what a timekeeper would record; it never decides for the jury and never closes. So a
road stage leaves the jury work: one rider over the time limit, and an incident inside the
protected final kilometres when the rule applies there.
"""

from __future__ import annotations

import random
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field

from app.calculator import final_km
from app.calculator.settings import RuleSettings
from app.calculator.time_limit import limit_ms
from app.calculator.timefmt import format_time
from app.calculator.types import EventIn, StageIn
from app.services.recording import NewEvent

SPEED_KMH = {"FLAT": 44.0, "HILLY": 40.0, "MOUNTAIN": 33.0, "ITT": 48.0}


@dataclass(frozen=True)
class SimStep:
    at_s: float
    label: str
    events: tuple[NewEvent, ...]


@dataclass(frozen=True)
class Done:
    """What is already on the stage, so a resumed simulation records only the rest."""

    accounted: frozenset[int] = frozenset()  # bibs with a finish or an abandon
    passed: frozenset[tuple[int, int]] = frozenset()  # (checkpoint id, bib)
    incident: bool = False


@dataclass
class _Rider:
    bib: int
    time_ms: int = 0
    group: str = ""


@dataclass
class _Race:
    finishes: list[_Rider] = field(default_factory=list)
    dnf: tuple[int, float] | None = None  # bib, km
    incident: tuple[tuple[int, ...], float] | None = None  # bibs, km
    passage_order: list[int] = field(default_factory=list)


def clock(ms: int) -> str:
    text = format_time(ms)
    return f"{text}.{ms % 1000:03d}"


def _road(rng: random.Random, settings: RuleSettings, stage: StageIn, bibs: list[int]) -> _Race:
    race = _Race()
    order = bibs[:]
    rng.shuffle(order)
    speed = SPEED_KMH[stage.stage_type] + rng.uniform(-1.5, 1.5)
    winner = int(stage.distance_km / speed * 3_600_000) + rng.randint(0, 999)
    limit = limit_ms(winner, settings.time_limit_pct[stage.stage_type])

    if len(order) >= 6:
        race.dnf = (order.pop(), round(stage.distance_km * rng.uniform(0.3, 0.7), 1))
    otl = order.pop() if len(order) >= 5 else None
    break_size = min(rng.randint(3, 5), max(1, len(order) // 4))
    breakaway, rest = order[:break_size], order[break_size:]

    incident_riders: list[int] = []
    probe = EventIn(0, "INCIDENT", (), {"km": stage.distance_km - 1.0})
    if len(rest) >= 6 and final_km.eligible(stage, probe):
        incident_riders = rest[len(rest) // 3 : len(rest) // 3 + rng.randint(1, 2)]
        rest = [b for b in rest if b not in incident_riders]
        km = stage.distance_km - rng.uniform(0.5, max(0.6, stage.protected_km - 0.3))
        race.incident = (tuple(incident_riders), round(km, 1))

    mountain = stage.stage_type == "MOUNTAIN"
    peloton_gap = rng.randint(40_000, 180_000) if mountain else rng.randint(8_000, 45_000)
    cut1, cut2 = int(len(rest) * 0.6), int(len(rest) * 0.85)
    groups = [
        ("break", breakaway, 0),
        ("peloton", rest[:cut1], peloton_gap),
        ("crash", incident_riders, peloton_gap + rng.randint(25_000, 60_000)),
        ("chase", rest[cut1:cut2], peloton_gap + rng.randint(60_000, 240_000)),
        ("grupetto", rest[cut2:], 0),
    ]
    grupetto_gap = max(groups[3][2] + 30_000, limit - winner - rng.randint(20_000, 90_000))
    groups[4] = ("grupetto", rest[cut2:], min(grupetto_gap, limit - winner - 5_000))
    for name, members, gap in groups:
        t = winner + gap
        for bib in members:
            race.finishes.append(_Rider(bib, t, name))
            t += rng.randint(0, 400)  # inside a group: less than a second apart
    if otl is not None:
        over = limit_ms(winner, settings.time_limit_pct[stage.stage_type] + 3)
        race.finishes.append(_Rider(otl, over + rng.randint(0, 999), "late"))
    race.finishes.sort(key=lambda r: r.time_ms)
    race.passage_order = breakaway + rest + incident_riders + ([otl] if otl else [])
    return race


def _itt(rng: random.Random, stage: StageIn, bibs: list[int]) -> _Race:
    race = _Race()
    base = stage.distance_km / SPEED_KMH["ITT"] * 3_600_000
    for bib in bibs:
        race.finishes.append(_Rider(bib, int(base * rng.uniform(1.0, 1.09)), "itt"))
    return race


def _places(stage: StageIn, settings: RuleSettings, checkpoint_kind: str, cat: str | None) -> int:
    if checkpoint_kind == "SPRINT":
        return len(settings.sprint_points)
    return len(settings.climb_points.get(cat or "4", (1,)))


def plan_stage(
    seed: int,
    settings: RuleSettings,
    stage: StageIn,
    starters: Sequence[int],
    done: Done = Done(),
    duration_s: float = 180.0,
) -> list[SimStep]:
    """The stage as timed steps over about ``duration_s`` seconds; ``starters`` are bibs."""
    rng = random.Random(seed)
    bibs = sorted(starters)
    itt = stage.stage_type == "ITT"
    race = _itt(rng, stage, bibs) if itt else _road(rng, settings, stage, bibs)
    road_s = duration_s - 30

    def at(km: float) -> float:
        return 5 + road_s * km / stage.distance_km

    steps: list[SimStep] = []
    for cp in sorted(stage.checkpoints, key=lambda c: c.km):
        out = {race.dnf[0]} if race.dnf and race.dnf[1] < cp.km else set()
        riders = [b for b in race.passage_order if b not in out]
        count = _places(stage, settings, cp.kind, cp.category)
        events = tuple(
            NewEvent("PASSAGE", (bib,), {"checkpoint_id": cp.checkpoint_id, "place": place})
            for place, bib in enumerate(riders[:count], start=1)
            if (cp.checkpoint_id, bib) not in done.passed
        )
        if events:
            steps.append(SimStep(at(cp.km), f"{cp.kind.lower()} at km {cp.km:g}", events))
    if race.dnf and race.dnf[0] not in done.accounted:
        bib, km = race.dnf
        steps.append(
            SimStep(
                at(km), f"bib {bib} abandons", (NewEvent("ABANDON", (bib,), {"status": "DNF"}),)
            )
        )
    if race.incident and not done.incident:
        crashed, km = race.incident
        incident = NewEvent("INCIDENT", crashed, {"incident": "CRASH", "km": km})
        steps.append(SimStep(at(km), f"crash at km {km:g}", (incident,)))

    finish_at = {"break": 25, "peloton": 18, "crash": 14, "chase": 10, "grupetto": 5, "late": 0}
    by_group: dict[str, list[NewEvent]] = {}
    for place, rider in enumerate(race.finishes, start=1):
        if rider.bib in done.accounted:
            continue
        data: dict[str, object] = {"time": clock(rider.time_ms)}
        if not itt:
            data["place"] = place
        by_group.setdefault(rider.group, []).append(NewEvent("FINISH", (rider.bib,), data))
    if itt:
        finishers = by_group.get("itt", [])
        chunk = max(1, len(finishers) // 10)
        for i in range(0, len(finishers), chunk):
            when = 5 + road_s * (i + chunk) / max(1, len(finishers))
            steps.append(SimStep(when, "time-trial finishes", tuple(finishers[i : i + chunk])))
    else:
        for group, arrivals in by_group.items():
            steps.append(
                SimStep(duration_s - finish_at[group], f"{group} finishes", tuple(arrivals))
            )
    steps.sort(key=lambda s: s.at_s)
    return steps


def bibs_of(events: Collection[NewEvent]) -> set[int]:
    return {b for e in events for b in e.bibs}
