from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.live import changes, snapshot
from tests.api.conftest import ALL, Desk, Org, build_edition, ok, stage_body


def _road_edition(client: TestClient, org: Org, riders: int = 24) -> dict[str, Any]:
    stages = [
        stage_body(
            1,
            checkpoints=[{"kind": "SPRINT", "name": "Sprint", "km": 75, "bonus": True}],
        ),
        stage_body(2),
    ]
    return build_edition(client, org, stages=stages, riders=riders, name="Sim Tour")


def test_finish_now_records_every_starter_and_leaves_stage_live(
    client: TestClient, desk: Desk, org_a: Org
) -> None:
    edition = _road_edition(client, org_a)
    stage_id = edition["stages"][0]["id"]
    body = ok(desk.post(f"/stages/{stage_id}/simulation", {"finish_now": True}))
    assert body["status"] == "LIVE"
    assert {c["kind"] for c in body["open_checks"]} >= {"TIME_LIMIT", "FINAL_KM"}
    console = ok(desk.get(f"/stages/{stage_id}/console"))
    accounted = {e["bibs"][0] for e in console["events"] if e["kind"] in ("FINISH", "ABANDON")}
    assert accounted == set(range(1, 25))
    assert ok(desk.close(stage_id))["status"] == "PROVISIONAL"


def test_simulation_needs_desk_role_and_a_live_stage(
    client: TestClient, desk: Desk, org_a: Org
) -> None:
    edition = _road_edition(client, org_a)
    stage_id = edition["stages"][0]["id"]
    organiser = desk.post(f"/stages/{stage_id}/simulation", {"finish_now": True}, "ORGANISER")
    assert organiser.status_code == 403
    ok(desk.post(f"/stages/{stage_id}/simulation", {"finish_now": True}))
    ok(desk.close(stage_id))
    again = desk.post(f"/stages/{stage_id}/simulation", {"finish_now": True})
    assert again.status_code == 409


def test_finish_now_after_manual_entries_records_only_the_rest(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, [1, 2])
    ok(desk.post(f"/stages/{live_stage}/simulation", {"finish_now": True}))
    events = desk.events(live_stage)
    finishes = [e["bibs"][0] for e in events if e["kind"] in ("FINISH", "ABANDON")]
    assert sorted(finishes) == ALL


def test_live_messages_only_when_the_public_view_changes(
    db: Session, desk: Desk, edition: dict[str, Any], live_stage: int
) -> None:
    before = snapshot(db, edition["id"])
    desk.finishes(live_stage, [1])
    after = snapshot(db, edition["id"])
    assert changes(before, after) == [
        {"stage_id": live_stage, "status": "LIVE", "version": after[live_stage][1]}
    ]
    rest = [{"kind": "FINISH", "bibs": [b], "place": b, "time": f"4:00:{b:02d}"} for b in ALL[1:]]
    ok(desk.record(live_stage, rest))
    ok(desk.close(live_stage))
    ok(desk.publish(live_stage))
    official = snapshot(db, edition["id"])
    ok(
        desk.post(
            f"/stages/{live_stage}/corrections",
            {
                "void_seqs": [1],
                "events": [{"kind": "FINISH", "bibs": [1], "place": 1, "time": "3:59:59"}],
                "reason": "clock",
            },
            "JURY",
        )
    )
    review = snapshot(db, edition["id"])
    assert changes(official, review) == [
        {"stage_id": live_stage, "status": "UNDER_REVIEW", "version": official[live_stage][1]}
    ]
    ok(
        desk.post(
            f"/stages/{live_stage}/events",
            {
                "events": [{"kind": "PENALTY", "bibs": [2], "penalty": "TIME", "amount": 10}],
                "reason": "feeding",
            },
            "JURY",
        )
    )
    assert changes(review, snapshot(db, edition["id"])) == []


def test_live_stream_404_for_a_draft(client: TestClient, org_a: Org) -> None:
    draft = build_edition(client, org_a, ready=False)
    assert client.get(f"/api/v1/stages/{draft['stages'][0]['id']}/live").status_code == 404
