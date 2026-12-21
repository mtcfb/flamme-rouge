"""From effective events to a stage's rows and checks.

``build_rows`` turns finishes, abandons, relegations and disqualifications into rows.
``apply_decisions`` applies the jury's answers and raises the checks that are still open
(spec §7.3–7.5). The calculator never decides for the jury: it states facts and, where a
decision exists, applies it.
"""

from collections.abc import Collection, Mapping, Sequence
from dataclasses import replace
from typing import Any

from app.calculator import final_km
from app.calculator.effective import effective_events
from app.calculator.settings import RuleSettings
from app.calculator.stage_result import order_itt, order_road, renumber_itt, renumber_road
from app.calculator.time_limit import limit_ms
from app.calculator.types import Check, EventIn, StageIn, StageRow

Facts = Mapping[str, Any]


def build_rows(
    stage: StageIn, starters: Collection[int], events: Sequence[EventIn]
) -> list[StageRow]:
    """Rows in official order: finishers (removed ones without a place), then non-finishers.

    An abandon wins over a finish recorded for the same rider. Riders still on the road
    have no row yet.
    """
    effective = [e for e in effective_events(events) if set(e.entry_ids) <= set(starters)]
    abandoned = {e.entry_ids[0]: e.payload["status"] for e in effective if e.kind == "ABANDON"}
    disqualified = {i for e in effective if e.kind == "DISQUALIFICATION" for i in e.entry_ids}
    relegated = {i for e in effective if e.kind == "RELEGATION" for i in e.entry_ids}

    latest_finish: dict[int, EventIn] = {}
    for e in effective:
        if e.kind == "FINISH" and e.entry_ids[0] not in abandoned:
            latest_finish[e.entry_ids[0]] = e
    finishes = list(latest_finish.values())

    if stage.stage_type == "ITT":
        rows = order_itt(finishes, removed=disqualified)
    else:
        rows = order_road(finishes, relegated=relegated, removed=disqualified)
    rows = [replace(r, status="DSQ") if r.entry_id in disqualified else r for r in rows]

    finished = {r.entry_id for r in rows}
    for entry_id in sorted(disqualified - finished):
        rows.append(_empty_row(entry_id, "DSQ"))
    for entry_id, status in sorted(abandoned.items()):
        rows.append(_empty_row(entry_id, "DSQ" if entry_id in disqualified else status))
    return rows


def _empty_row(entry_id: int, status: Any) -> StageRow:
    return StageRow(entry_id, status, None, None, None, None, None)


def apply_decisions(
    stage: StageIn,
    rows: Sequence[StageRow],
    events: Sequence[EventIn],
    settings: RuleSettings,
    starters: Collection[int],
) -> tuple[list[StageRow], list[Check]]:
    """Apply final-km then time-limit decisions; return the rows and every check."""
    effective = effective_events(events)
    decisions = _latest_decisions(effective)
    checks: list[Check] = []
    current_facts: dict[str, Facts] = {}

    result, fk_checks = _final_km(stage, list(rows), effective, decisions, current_facts)
    checks += fk_checks
    result, tl_checks = _time_limit(stage, result, settings, decisions, current_facts)
    checks += tl_checks
    checks += _stale(decisions, current_facts)
    checks += _unaccounted(stage, result, starters)
    return result, checks


def _latest_decisions(effective: Sequence[EventIn]) -> dict[str, EventIn]:
    latest: dict[str, EventIn] = {}
    for e in effective:
        if e.kind in ("TIME_LIMIT_DECISION", "FINAL_KM_DECISION"):
            latest[e.payload["check_key"]] = e
    return latest


def _final_km(
    stage: StageIn,
    rows: list[StageRow],
    effective: Sequence[EventIn],
    decisions: Mapping[str, EventIn],
    current_facts: dict[str, Facts],
) -> tuple[list[StageRow], list[Check]]:
    checks = []
    by_id = {r.entry_id: i for i, r in enumerate(rows)}
    for incident in (e for e in effective if e.kind == "INCIDENT"):
        if not final_km.eligible(stage, incident):
            continue
        key = f"FK:{stage.stage_id}:{incident.seq}"
        facts = {
            "incident_seq": incident.seq,
            "entry_ids": list(incident.entry_ids),
            "km": incident.payload["km"],
        }
        current_facts[key] = facts
        decision = decisions.get(key)
        checks.append(
            Check(
                key,
                "FINAL_KM",
                incident.entry_ids,
                facts,
                decision is None,
                final_km.suggestion(incident),
            )
        )
        if decision is None or decision.payload["answer"] != "GROUP_TIME":
            continue
        leader = by_id.get(decision.payload["group_of"])
        if leader is None:
            continue
        group_time = rows[leader].official_time_ms
        for entry_id in incident.entry_ids:
            i = by_id.get(entry_id)
            if i is not None and rows[i].raw_time_ms is not None:
                rows[i] = replace(rows[i], official_time_ms=group_time)
    return rows, checks


def _time_limit(
    stage: StageIn,
    rows: list[StageRow],
    settings: RuleSettings,
    decisions: Mapping[str, EventIn],
    current_facts: dict[str, Facts],
) -> tuple[list[StageRow], list[Check]]:
    winner = next((r for r in rows if r.official_place == 1), None)
    if winner is None or winner.official_time_ms is None:
        return rows, []
    limit = limit_ms(winner.official_time_ms, settings.time_limit_pct[stage.stage_type])
    checks = []
    confirmed: set[int] = set()
    for row in rows:
        if row.official_place is None or row.official_time_ms is None:
            continue
        if row.official_time_ms <= limit:
            continue
        key = f"TL:{stage.stage_id}:{row.entry_id}"
        facts = {"time_ms": row.official_time_ms, "limit_ms": limit}
        current_facts[key] = facts
        decision = decisions.get(key)
        checks.append(Check(key, "TIME_LIMIT", (row.entry_id,), facts, decision is None))
    # A decision stays in effect even when its facts changed (a stale check says so).
    for key, decision in decisions.items():
        if key.startswith(f"TL:{stage.stage_id}:") and decision.payload["answer"] == "CONFIRM":
            confirmed.add(int(key.rsplit(":", 1)[1]))
    rows = [
        replace(r, status="OTL") if r.entry_id in confirmed and r.status == "FINISHED" else r
        for r in rows
    ]
    renumber = renumber_itt if stage.stage_type == "ITT" else renumber_road
    return renumber(rows, removed=()), checks


def _stale(decisions: Mapping[str, EventIn], current_facts: Mapping[str, Facts]) -> list[Check]:
    checks = []
    for key, decision in decisions.items():
        now = current_facts.get(key)
        if now is not None and _same(decision.payload.get("facts"), now):
            continue
        checks.append(
            Check(
                f"ST:{decision.seq}",
                "DECISION_STALE",
                tuple(decision.entry_ids),
                {
                    "decision_seq": decision.seq,
                    "check_key": key,
                    "was": decision.payload.get("facts"),
                    "now": now,
                },
                True,
            )
        )
    return checks


def _same(a: Any, b: Facts) -> bool:
    """Compare facts as stored JSON: tuples and lists are the same thing there."""

    def norm(value: Any) -> Any:
        if isinstance(value, Mapping):
            return {k: norm(v) for k, v in value.items()}
        if isinstance(value, list | tuple):
            return [norm(v) for v in value]
        return value

    return bool(norm(a) == norm(b))


def _unaccounted(
    stage: StageIn,
    rows: Sequence[StageRow],
    starters: Collection[int],
) -> list[Check]:
    if not stage.finish_closed:
        return []
    accounted = {r.entry_id for r in rows}
    return [
        Check(
            f"UA:{stage.stage_id}:{entry_id}",
            "UNACCOUNTED",
            (entry_id,),
            {"entry_id": entry_id},
            True,
        )
        for entry_id in sorted(set(starters) - accounted)
    ]
