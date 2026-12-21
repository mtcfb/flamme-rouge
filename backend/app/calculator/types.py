"""Inputs and outputs of the results calculator. Times are integer milliseconds (ADR-006)."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from datetime import date
from typing import Any, Literal

StageType = Literal["FLAT", "HILLY", "MOUNTAIN", "ITT"]
RiderStatus = Literal["FINISHED", "DNS", "DNF", "OTL", "DSQ"]
EventKind = Literal[
    "PASSAGE",
    "FINISH",
    "ABANDON",
    "INCIDENT",
    "TIME_LIMIT_DECISION",
    "FINAL_KM_DECISION",
    "PENALTY",
    "RELEGATION",
    "FINE",
    "DISQUALIFICATION",
    "VOID",
]
CheckKind = Literal["TIME_LIMIT", "FINAL_KM", "UNACCOUNTED", "DECISION_STALE"]


@dataclass(frozen=True)
class EntryIn:
    entry_id: int
    bib: int
    team_id: int
    birth_date: date


@dataclass(frozen=True)
class CheckpointIn:
    checkpoint_id: int
    kind: Literal["SPRINT", "CLIMB"]
    km: float
    category: Literal["HC", "1", "2", "3", "4"] | None = None
    bonus: bool = False


@dataclass(frozen=True)
class StageIn:
    stage_id: int
    number: int
    stage_type: StageType
    distance_km: float
    summit_finish: bool = False
    protected_km: float = 3.0
    checkpoints: tuple[CheckpointIn, ...] = ()
    finish_closed: bool = False
    cancelled: bool = False


@dataclass(frozen=True)
class EventIn:
    """One recorded event. Payload keys are fixed per kind (implementation plan, Task 2)."""

    seq: int
    kind: EventKind
    entry_ids: tuple[int, ...] = ()
    payload: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class StageRow:
    entry_id: int
    status: RiderStatus
    raw_place: int | None
    raw_time_ms: int | None
    group: int | None
    official_time_ms: int | None
    official_place: int | None
    bonus_s: int = 0
    points: int = 0
    mountain_points: int = 0


@dataclass(frozen=True)
class Check:
    key: str
    kind: CheckKind
    entry_ids: tuple[int, ...]
    facts: Mapping[str, Any]
    open: bool
    suggestion: str | None = None


@dataclass(frozen=True)
class Standing:
    """A place in a classification. ``subject_id`` is an entry, or a team for team standings."""

    rank: int
    subject_id: int
    value: int
    gap: int


@dataclass(frozen=True)
class StageOutcome:
    stage_id: int
    rows: tuple[StageRow, ...]
    passages: Mapping[int, tuple[int, ...]]
    checks: tuple[Check, ...]
    gc: tuple[Standing, ...] = ()
    points: tuple[Standing, ...] = ()
    mountains: tuple[Standing, ...] = ()
    youth: tuple[Standing, ...] = ()
    team_day: tuple[Standing, ...] = ()
    team_gc: tuple[Standing, ...] = ()
    jerseys: Mapping[str, int] = field(default_factory=dict)
    out: tuple[int, ...] = ()

    def to_json(self) -> dict[str, Any]:
        data = asdict(self)
        data["passages"] = {str(k): list(v) for k, v in self.passages.items()}
        return data

    @staticmethod
    def from_json(data: Mapping[str, Any]) -> StageOutcome:
        def standings(name: str) -> tuple[Standing, ...]:
            return tuple(Standing(**s) for s in data.get(name, ()))

        return StageOutcome(
            stage_id=data["stage_id"],
            rows=tuple(StageRow(**r) for r in data["rows"]),
            passages={int(k): tuple(v) for k, v in data["passages"].items()},
            checks=tuple(
                Check(**{**c, "entry_ids": tuple(c["entry_ids"])}) for c in data["checks"]
            ),
            gc=standings("gc"),
            points=standings("points"),
            mountains=standings("mountains"),
            youth=standings("youth"),
            team_day=standings("team_day"),
            team_gc=standings("team_gc"),
            jerseys=dict(data.get("jerseys", {})),
            out=tuple(data.get("out", ())),
        )
