"""Final-kilometres rule (spec §7.4): a rider held up near the finish may get their group's time."""

from app.calculator.types import EventIn, StageIn

SOLO_CRASH_SUGGESTION = (
    "DISMISS: solo crash, no protected time since 2025 (press reports, unverified)"
)


def eligible(stage: StageIn, incident: EventIn) -> bool:
    """True when the incident is inside the protected zone of a stage where the rule applies.

    The rule does not apply to time trials or summit finishes. ``protected_km`` is 3 by
    default; the organiser may set 5 with an approval reference.
    """
    if stage.stage_type == "ITT" or stage.summit_finish:
        return False
    km = float(incident.payload["km"])
    return 0 <= stage.distance_km - km <= stage.protected_km


def suggestion(incident: EventIn) -> str | None:
    """A hint for the jury; the jury still decides."""
    if incident.payload.get("incident") == "CRASH" and len(incident.entry_ids) == 1:
        return SOLO_CRASH_SUGGESTION
    return None
