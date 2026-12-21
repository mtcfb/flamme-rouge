"""The demo, walked through the API on freshly seeded data (spec §9.1, steps 2–6 and 8).

Each step is its own test and starts from the seed, replaying the steps before it, so a failure
names the step that broke.
"""

from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Edition, Race, Stage
from app.seed.seed import PASSWORD, seed
from app.simulator.generator import clock
from tests.api.conftest import ok

API = "/api/v1"
TODAY = date(2026, 12, 21)


class Staff:
    """Signs in like the web app does, with the demo accounts."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.tokens: dict[str, str] = {}

    def headers(self, email: str) -> dict[str, str]:
        if email not in self.tokens:
            body = ok(
                self.client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
            )
            self.tokens[email] = body["token"]
        return {"Authorization": f"Bearer {self.tokens[email]}"}

    def get(self, path: str, email: str = "jury@taurus.test") -> Any:
        return self.client.get(API + path, headers=self.headers(email))

    def post(self, path: str, body: Any, email: str) -> Any:
        return self.client.post(API + path, json=body, headers=self.headers(email))


JURY, DESK = "jury@taurus.test", "timekeeper@taurus.test"


@pytest.fixture
def staff(client: TestClient, db: Session) -> Staff:
    assert seed(db, TODAY)
    return Staff(client)


@pytest.fixture
def tour(db: Session) -> dict[int, int]:
    """Stage number → id of the Tour of the Taurus."""
    rows = db.execute(
        select(Stage.number, Stage.id)
        .join(Edition, Edition.id == Stage.edition_id)
        .join(Race, Race.id == Edition.race_id)
        .where(Race.name == "Tour of the Taurus")
    )
    return dict(rows.all())


def answer_and_publish(staff: Staff, stage_id: int) -> dict[str, Any]:
    console = ok(staff.get(f"/stages/{stage_id}/console"))
    for check in [c for c in console["checks"] if c["open"]]:
        if check["kind"] == "TIME_LIMIT":
            event = {"kind": "TIME_LIMIT_DECISION", "check_key": check["key"], "answer": "CONFIRM"}
        else:
            event = {"kind": "FINAL_KM_DECISION", "check_key": check["key"], "answer": "DISMISS"}
        event["facts"] = check["facts"]
        body = {"events": [event], "reason": "Decided by the president of the jury."}
        ok(staff.post(f"/stages/{stage_id}/events", body, JURY))
    version = ok(staff.get(f"/stages/{stage_id}/console"))["version"]
    return ok(staff.post(f"/stages/{stage_id}/publish", {"expected_version": version}, JURY))


def run_stage_6(staff: Staff, stage_id: int) -> None:
    ok(staff.post(f"/stages/{stage_id}/simulation", {"finish_now": True}, DESK))
    version = ok(staff.get(f"/stages/{stage_id}/console", DESK))["version"]
    ok(staff.post(f"/stages/{stage_id}/close", {"expected_version": version}, DESK))


def test_step1_public_sees_the_calendar_without_signing_in(
    client: TestClient, staff: Staff
) -> None:
    names = {(e["race"]["name"], e["year"], e["status"]) for e in ok(client.get(f"{API}/editions"))}
    assert names == {
        ("Tour of the Taurus", 2026, "ACTIVE"),
        ("Bosphorus Classic", 2026, "READY"),
        ("Bosphorus Classic", 2025, "COMPLETED"),
    }


def test_step2_publish_stage5_refused_with_open_checks(staff: Staff, tour: dict[int, int]) -> None:
    version = ok(staff.get(f"/stages/{tour[5]}/console"))["version"]
    response = staff.post(f"/stages/{tour[5]}/publish", {"expected_version": version}, JURY)
    assert response.status_code == 422
    message = response.json()["error"]["message"]
    assert f"TL:{tour[5]}:" in message and f"FK:{tour[5]}:" in message


def test_step3_answer_checks_publish_see_bulletin_and_new_gc(
    client: TestClient, staff: Staff, tour: dict[int, int]
) -> None:
    gc_after_4 = ok(client.get(f"{API}/stages/{tour[4]}/standings"))["gc"]
    bulletin = answer_and_publish(staff, tour[5])
    assert bulletin["number"] == 1 and bulletin["published_by"] == "Elif Demir"
    standings = ok(client.get(f"{API}/stages/{tour[5]}/standings"))
    assert standings["official"] is True
    assert standings["gc"] != gc_after_4
    page = ok(client.get(f"{API}/stages/{tour[5]}/bulletins/1"))
    assert {d["reason"] for d in page["decisions"]} == {"Decided by the president of the jury."}


def test_step4_simulate_stage6_public_updates_then_close(
    client: TestClient, staff: Staff, tour: dict[int, int]
) -> None:
    answer_and_publish(staff, tour[5])
    ok(staff.post(f"/stages/{tour[6]}/simulation", {"finish_now": True}, DESK))
    page = ok(client.get(f"{API}/stages/{tour[6]}"))
    assert page["status"] == "LIVE" and page["live"]["finishers"]
    assert client.get(f"{API}/stages/{tour[6]}/standings").status_code == 404
    version = ok(staff.get(f"/stages/{tour[6]}/console", DESK))["version"]
    ok(staff.post(f"/stages/{tour[6]}/close", {"expected_version": version}, DESK))
    standings = ok(client.get(f"{API}/stages/{tour[6]}/standings"))
    assert standings["status"] == "PROVISIONAL" and standings["official"] is False


def test_step5_jury_decides_and_publishes_stage6(
    client: TestClient, staff: Staff, tour: dict[int, int]
) -> None:
    answer_and_publish(staff, tour[5])
    run_stage_6(staff, tour[6])
    bulletin = answer_and_publish(staff, tour[6])
    assert bulletin["number"] == 1
    assert ok(client.get(f"{API}/stages/{tour[6]}"))["status"] == "OFFICIAL"


def test_step6_correct_stage4_public_keeps_v1_then_v2_for_4_5_6(
    client: TestClient, staff: Staff, tour: dict[int, int]
) -> None:
    answer_and_publish(staff, tour[5])
    run_stage_6(staff, tour[6])
    answer_and_publish(staff, tour[6])
    published = ok(client.get(f"{API}/stages/{tour[4]}"))["version"]

    events = ok(staff.get(f"/stages/{tour[4]}/console"))["events"]
    fastest = min(
        (e for e in events if e["kind"] == "FINISH"), key=lambda e: e["payload"]["time_ms"]
    )
    correction = {
        "void_seqs": [fastest["seq"]],
        "events": [
            {
                "kind": "FINISH",
                "bibs": fastest["bibs"],
                "time": clock(fastest["payload"]["time_ms"] + 2_000),
            }
        ],
        "reason": "Transponder read the wrong lap: time from the backup timing.",
    }
    ok(staff.post(f"/stages/{tour[4]}/corrections", correction, JURY))
    page = ok(client.get(f"{API}/stages/{tour[4]}"))
    assert page["status"] == "UNDER_REVIEW" and page["version"] == published
    for later in (5, 6):
        notice = ok(client.get(f"{API}/stages/{tour[later]}"))["notice"]
        assert notice["under_review_stage_numbers"] == [4]

    version = ok(staff.get(f"/stages/{tour[4]}/console"))["version"]
    ok(staff.post(f"/stages/{tour[4]}/publish", {"expected_version": version}, JURY))
    for number in (4, 5, 6):
        page = ok(client.get(f"{API}/stages/{tour[number]}"))
        assert page["status"] == "OFFICIAL", number
        assert page["bulletins"] == [1, 2], number
        changes = ok(client.get(f"{API}/stages/{tour[number]}/changes"))["bulletins"][1]
        assert changes["changes"][0]["reason"].startswith("Transponder")
    assert ok(client.get(f"{API}/stages/{tour[4]}"))["version"] > published


def test_step8_second_org_cannot_open_first_orgs_data(
    client: TestClient, staff: Staff, tour: dict[int, int], db: Session
) -> None:
    anatolia = "organiser@anatolia.test"
    assert staff.get(f"/stages/{tour[5]}/console", anatolia).status_code == 404
    assert ok(staff.get("/races", anatolia))[0]["name"] == "Cappadocia Grand Prix"
    draft = db.scalar(select(Edition.id).join(Race).where(Race.name == "Cappadocia Grand Prix"))
    assert staff.get(f"/editions/{draft}/setup", "organiser@taurus.test").status_code == 404
    assert client.get(f"{API}/editions/{draft}").status_code == 404
    taurus_races = {r["name"] for r in ok(staff.get("/races", "organiser@taurus.test"))}
    assert taurus_races == {"Tour of the Taurus", "Bosphorus Classic"}


def test_seed_is_idempotent(db: Session, staff: Staff) -> None:
    assert seed(db, TODAY) is False
