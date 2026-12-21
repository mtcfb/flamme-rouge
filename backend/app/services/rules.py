"""Rule settings as stored in ``edition.settings`` (JSON) and as the calculator takes them."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.calculator.settings import RuleSettings, default_settings


def to_json(settings: RuleSettings) -> dict[str, Any]:
    return {
        "kind": settings.kind,
        "finish_bonuses_s": list(settings.finish_bonuses_s),
        "sprint_bonuses_s": list(settings.sprint_bonuses_s),
        "finish_points": {k: list(v) for k, v in settings.finish_points.items()},
        "sprint_points": list(settings.sprint_points),
        "climb_points": {k: list(v) for k, v in settings.climb_points.items()},
        "time_limit_pct": dict(settings.time_limit_pct),
        "youth_born_on_or_after": settings.youth_born_on_or_after.isoformat(),
        "use_points": settings.use_points,
        "use_mountains": settings.use_mountains,
        "use_youth": settings.use_youth,
    }


def from_json(data: dict[str, Any]) -> RuleSettings:
    return RuleSettings(
        kind=data["kind"],
        finish_bonuses_s=tuple(data["finish_bonuses_s"]),
        sprint_bonuses_s=tuple(data["sprint_bonuses_s"]),
        finish_points={k: tuple(v) for k, v in data["finish_points"].items()},
        sprint_points=tuple(data["sprint_points"]),
        climb_points={k: tuple(v) for k, v in data["climb_points"].items()},
        time_limit_pct=dict(data["time_limit_pct"]),
        youth_born_on_or_after=date.fromisoformat(data["youth_born_on_or_after"]),
        use_points=data.get("use_points", True),
        use_mountains=data.get("use_mountains", True),
        use_youth=data.get("use_youth", True),
    )


def defaults_json(kind: str, year: int) -> dict[str, Any]:
    if kind not in ("STAGE_RACE", "ONE_DAY"):
        raise ValueError(kind)
    return to_json(default_settings(kind, year))  # type: ignore[arg-type]
