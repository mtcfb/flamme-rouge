from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Bulletin
from tests.api.conftest import ALL, Desk, ok


def _ids(edition: dict[str, Any]) -> list[int]:
    return [int(s["id"]) for s in edition["stages"]]


def _with_late_rider(desk: Desk, stage_id: int) -> None:
    desk.finishes(stage_id, ALL[:-1])
    ok(desk.record(stage_id, [{"kind": "FINISH", "bibs": [9], "place": 9, "time": "5:00:00"}]))
    ok(desk.close(stage_id))


def _correct_time(desk: Desk, stage_id: int, bib: int, time: str, reason: str) -> Any:
    seq = next(e["seq"] for e in desk.events(stage_id) if e["bibs"] == [bib] and not e["voided"])
    place = next(e["payload"]["place"] for e in desk.events(stage_id) if e["seq"] == seq)
    return desk.post(
        f"/stages/{stage_id}/corrections",
        {
            "void_seqs": [seq],
            "events": [{"kind": "FINISH", "bibs": [bib], "place": place, "time": time}],
            "reason": reason,
        },
        "JURY",
    )


def test_publish_refused_with_open_checks_listed(desk: Desk, live_stage: int) -> None:
    _with_late_rider(desk, live_stage)
    response = desk.publish(live_stage)
    assert response.status_code == 422
    assert f"TL:{live_stage}:" in response.json()["error"]["message"]


def test_answer_checks_then_publish_creates_bulletin_1_and_official(
    desk: Desk, live_stage: int
) -> None:
    _with_late_rider(desk, live_stage)
    preview = ok(desk.get(f"/stages/{live_stage}/publish-preview"))
    [check] = preview["open_checks"]
    assert check["bibs"] == [9]
    assert preview["out"] == []
    decision = {"kind": "TIME_LIMIT_DECISION", "check_key": check["key"], "answer": "REINSTATE"}
    ok(desk.record(live_stage, [decision], role="JURY", reason="crash in the last 10 km"))
    body = ok(desk.publish(live_stage))
    assert body["number"] == 1
    assert body["status"] == "OFFICIAL"
    assert body["published_by"] == "Jury a"
    bulletin = ok(desk.client.get(f"/api/v1/stages/{live_stage}/bulletins/1"))
    assert bulletin["decisions"][0]["reason"] == "crash in the last 10 km"
    assert bulletin["official"] is True


def test_only_jury_publishes(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, ALL)
    ok(desk.close(live_stage))
    version = ok(desk.get(f"/stages/{live_stage}/console"))["version"]
    response = desk.post(f"/stages/{live_stage}/publish", {"expected_version": version})
    assert response.status_code == 403


def test_publish_refused_while_earlier_stage_not_official(
    desk: Desk, edition: dict[str, Any], db: Session
) -> None:
    first, second, _ = _ids(edition)
    desk.run_stage(first, ALL)
    desk.run_stage(second, ALL)
    ok(_correct_time(desk, first, 9, "4:00:20", "timing loop error"))
    # stage 1 is under review; stage 2 cannot be republished before it
    ok(_correct_time(desk, second, 9, "4:00:30", "timing loop error"))
    response = desk.publish(second)
    assert response.status_code == 422
    assert "stage 1" in response.json()["error"]["message"]


def test_correction_keeps_public_on_v1_until_republished(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, ALL)
    ok(desk.close(live_stage))
    published = ok(desk.publish(live_stage))
    ok(_correct_time(desk, live_stage, 9, "4:00:30", "wrong transponder read"))
    page = ok(desk.client.get(f"/api/v1/stages/{live_stage}"))
    assert page["status"] == "UNDER_REVIEW"
    assert page["version"] == published["version"]
    assert page["notice"]["under_review_stage_numbers"] == [1]
    ok(desk.publish(live_stage))
    page = ok(desk.client.get(f"/api/v1/stages/{live_stage}"))
    assert page["status"] == "OFFICIAL"
    assert page["version"] > published["version"]
    changes = ok(desk.client.get(f"/api/v1/stages/{live_stage}/changes"))
    second = changes["bulletins"][1]["changes"][0]
    assert second["reason"] == "wrong transponder read"
    assert second["role"] == "JURY"
    assert "Jury a" not in str(changes)


def test_republish_reissues_later_official_stages(
    desk: Desk, edition: dict[str, Any], db: Session
) -> None:
    stages = _ids(edition)
    for stage_id in stages:
        desk.run_stage(stage_id, ALL)
    ok(_correct_time(desk, stages[0], 5, "4:00:30", "photo finish"))
    ok(desk.publish(stages[0]))
    numbers = [
        (b.stage_id, b.number, b.changes[0]["reason"] if b.changes else None)
        for b in db.scalars(select(Bulletin).order_by(Bulletin.stage_id, Bulletin.number))
    ]
    assert numbers == [
        (stages[0], 1, None),
        (stages[0], 2, "photo finish"),
        (stages[1], 1, None),
        (stages[1], 2, "photo finish"),
        (stages[2], 1, None),
        (stages[2], 2, "photo finish"),
    ]


def test_cascade_stops_at_first_later_stage_with_open_check(
    desk: Desk, edition: dict[str, Any]
) -> None:
    first, second, third = _ids(edition)
    # stage 1: rider 9 abandons, so stages 2 and 3 run without them
    desk.start(first)
    desk.finishes(first, ALL[:-1])
    ok(desk.record(first, [{"kind": "ABANDON", "bibs": [9], "status": "DNF"}]))
    ok(desk.close(first))
    ok(desk.publish(first))
    for stage_id in (second, third):
        desk.run_stage(stage_id, ALL[:-1])
    # the jury finds rider 9 did finish stage 1: they are back in the race, but stage 2 has
    # no finish for them, so its recalculation raises a check
    abandon = next(e["seq"] for e in desk.events(first) if e["kind"] == "ABANDON")
    ok(
        desk.post(
            f"/stages/{first}/corrections",
            {
                "void_seqs": [abandon],
                "events": [{"kind": "FINISH", "bibs": [9], "place": 9, "time": "4:00:08"}],
                "reason": "transponder failed; finish on the photo",
            },
            "JURY",
        )
    )
    ok(desk.publish(first))
    second_page = ok(desk.client.get(f"/api/v1/stages/{second}"))
    third_page = ok(desk.client.get(f"/api/v1/stages/{third}"))
    assert second_page["status"] == "UNDER_REVIEW"
    assert second_page["bulletins"] == [1]
    assert third_page["status"] == "OFFICIAL"
    assert third_page["bulletins"] == [1]
    assert third_page["notice"]["under_review_stage_numbers"] == [2]


def test_unfinished_correction_never_reaches_later_stage_standings(
    desk: Desk, edition: dict[str, Any]
) -> None:
    first, second, _ = _ids(edition)
    desk.run_stage(first, ALL)
    desk.start(second)
    desk.finishes(second, ALL)
    before = ok(desk.get(f"/stages/{second}/console"))["outcome"]["gc"]
    ok(_correct_time(desk, first, 1, "4:10:00", "not yet published"))
    ok(desk.record(second, [{"kind": "INCIDENT", "bibs": [2], "incident": "CRASH", "km": 10}]))
    after = ok(desk.get(f"/stages/{second}/console"))["outcome"]["gc"]
    assert after == before


def test_bulletin_is_frozen(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, ALL)
    ok(desk.close(live_stage))
    ok(desk.publish(live_stage))
    first = ok(desk.client.get(f"/api/v1/stages/{live_stage}/bulletins/1"))
    ok(_correct_time(desk, live_stage, 1, "4:05:00", "late fix"))
    ok(desk.publish(live_stage))
    again = ok(desk.client.get(f"/api/v1/stages/{live_stage}/bulletins/1"))
    assert again == first
    second = ok(desk.client.get(f"/api/v1/stages/{live_stage}/bulletins/2"))
    assert second["result"][0]["time_ms"] != first["result"][0]["time_ms"]
