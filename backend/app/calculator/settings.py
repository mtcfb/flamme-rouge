"""Rule settings of an edition (spec §7.8). Numbers are settings; logic is code (ADR-005).

A plain frozen dataclass keeps the calculator free of dependencies; the API validates the
same fields with a Pydantic schema before they reach here.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Literal

from app.calculator.types import StageType

RaceKind = Literal["STAGE_RACE", "ONE_DAY"]

_SCALE_15 = (20, 17, 15, 13, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1)


@dataclass(frozen=True)
class RuleSettings:
    kind: RaceKind
    finish_bonuses_s: tuple[int, ...]
    sprint_bonuses_s: tuple[int, ...]
    finish_points: Mapping[StageType, tuple[int, ...]]
    sprint_points: tuple[int, ...]
    climb_points: Mapping[str, tuple[int, ...]]
    time_limit_pct: Mapping[StageType, int]
    youth_born_on_or_after: date
    use_points: bool = True
    use_mountains: bool = True
    use_youth: bool = True


def default_settings(kind: RaceKind, edition_year: int) -> RuleSettings:
    """The ready-made rule sets *Stage race* and *One-day race* with the spec's defaults."""
    return RuleSettings(
        kind=kind,
        finish_bonuses_s=(10, 6, 4),
        sprint_bonuses_s=(3, 2, 1),
        finish_points={
            "FLAT": (50, 30, 20, 18, 16, 14, 12, 10, 8, 7, 6, 5, 4, 3, 2),
            "HILLY": (30, 25, 22, 19, 17, 15, 13, 11, 9, 7, 6, 5, 4, 3, 2),
            "MOUNTAIN": _SCALE_15,
            "ITT": _SCALE_15,
        },
        sprint_points=_SCALE_15,
        climb_points={
            "HC": (20, 15, 12, 10, 8, 6, 4, 2),
            "1": (10, 8, 6, 4, 2, 1),
            "2": (5, 3, 2, 1),
            "3": (2, 1),
            "4": (1,),
        },
        time_limit_pct={"FLAT": 8, "HILLY": 12, "MOUNTAIN": 15, "ITT": 30},
        youth_born_on_or_after=date(edition_year - 25, 1, 1),
    )
