from typing import Any

from tests.api.conftest import ALL, Desk, ok


def test_record_finishes_creates_new_version(desk: Desk, live_stage: int) -> None:
    first = ok(desk.get(f"/stages/{live_stage}/console"))["version"]
    body = desk.finishes(live_stage, [3, 1, 2])
    assert body["version"] == first + 1
    assert body["status"] == "LIVE"
    assert [e["seq"] for e in desk.events(live_stage)] == [1, 2, 3]


def test_paste_list_all_or_nothing_with_row_errors(desk: Desk, live_stage: int) -> None:
    text = "1, 3, 4:12:07.31\r\n2, 1, 4:12:07,31\r\n\r\n3, 2, 12:07\n4, 99, 4:12:09\n"
    response = desk.post(
        f"/stages/{live_stage}/events", {"paste": {"kind": "FINISH", "text": text}}
    )
    assert response.status_code == 422, response.text
    rows = response.json()["error"]["rows"]
    assert [r["row"] for r in rows] == [2, 4, 5]
    assert "not on the start list" in rows[2]["message"]
    assert desk.events(live_stage) == []

    good = "1, 3, 4:12:07.31\n2, 1, 4:12:08\n"
    ok(desk.post(f"/stages/{live_stage}/events", {"paste": {"kind": "FINISH", "text": good}}))
    assert len(desk.events(live_stage)) == 2


def test_second_finish_for_same_rider_refused(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, [1])
    again = desk.record(
        live_stage, [{"kind": "FINISH", "bibs": [1], "place": 2, "time": "4:00:05"}]
    )
    assert again.status_code == 422
    abandon = desk.record(live_stage, [{"kind": "ABANDON", "bibs": [1], "status": "DNF"}])
    assert abandon.status_code == 422


def test_swap_two_places_in_one_correction(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, [1, 2])
    before = ok(desk.get(f"/stages/{live_stage}/console"))["version"]
    body = ok(
        desk.post(
            f"/stages/{live_stage}/corrections",
            {
                "void_seqs": [1, 2],
                "events": [
                    {"kind": "FINISH", "bibs": [2], "place": 1, "time": "4:00:00"},
                    {"kind": "FINISH", "bibs": [1], "place": 2, "time": "4:00:01"},
                ],
                "reason": "photo finish read again",
            },
        )
    )
    assert body["version"] == before + 1
    events = desk.events(live_stage)
    void = next(e for e in events if e["kind"] == "VOID")
    assert void["payload"]["voids"] == [1, 2]
    assert {e["correction_id"] for e in events if e["seq"] > 2} == {void["correction_id"]}
    assert [e["voided"] for e in events if e["seq"] <= 2] == [True, True]


def test_second_correction_of_same_entry_409(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, [1])
    body = {
        "void_seqs": [1],
        "events": [{"kind": "FINISH", "bibs": [1], "place": 1, "time": "4:00:02"}],
        "reason": "wrong time",
    }
    ok(desk.post(f"/stages/{live_stage}/corrections", body))
    assert desk.post(f"/stages/{live_stage}/corrections", body).status_code == 409


def test_void_of_void_refused(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, [1])
    ok(desk.post(f"/stages/{live_stage}/corrections", {"void_seqs": [1], "reason": "not him"}))
    response = desk.post(f"/stages/{live_stage}/corrections", {"void_seqs": [2], "reason": "undo"})
    assert response.status_code == 409


def test_correction_needs_a_reason(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, [1])
    response = desk.post(f"/stages/{live_stage}/corrections", {"void_seqs": [1], "reason": "  "})
    assert response.status_code == 422


def test_close_refused_with_unaccounted_starter_and_stale_version(
    desk: Desk, live_stage: int
) -> None:
    desk.finishes(live_stage, ALL[:-1])
    response = desk.close(live_stage)
    assert response.status_code == 422
    assert "bibs 9" in response.json()["error"]["message"]
    ok(desk.record(live_stage, [{"kind": "ABANDON", "bibs": [9], "status": "DNF"}]))
    stale = desk.post(f"/stages/{live_stage}/close", {"expected_version": 1})
    assert stale.status_code == 409
    assert ok(desk.close(live_stage))["status"] == "PROVISIONAL"


def test_close_refused_when_places_do_not_add_up(desk: Desk, live_stage: int) -> None:
    events: list[dict[str, Any]] = [
        {"kind": "FINISH", "bibs": [b], "place": b, "time": f"4:00:{b:02d}"} for b in ALL
    ]
    events[1] = {"kind": "FINISH", "bibs": [2], "place": 1, "time": "4:00:02"}
    ok(desk.record(live_stage, events))
    message = desk.close(live_stage).json()["error"]["message"]
    assert "used twice: 1" in message
    assert "missing: 2" in message


def test_timekeeper_cannot_correct_after_close_403(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, ALL)
    ok(desk.close(live_stage))
    body = {"void_seqs": [1], "reason": "late fix"}
    assert desk.post(f"/stages/{live_stage}/corrections", body).status_code == 403
    assert desk.post(f"/stages/{live_stage}/corrections", body, "JURY").status_code == 200


def test_jury_action_needs_jury_and_reason(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, ALL)
    penalty = [{"kind": "PENALTY", "bibs": [2], "penalty": "TIME", "amount": 20}]
    assert desk.record(live_stage, penalty).status_code == 403
    assert desk.record(live_stage, penalty, role="JURY").status_code == 422
    ok(desk.record(live_stage, penalty, role="JURY", reason="pushed by a car"))


def test_stage_cannot_start_before_previous_is_official(
    desk: Desk, edition: dict[str, Any]
) -> None:
    first, second = edition["stages"][0]["id"], edition["stages"][1]["id"]
    assert desk.post(f"/stages/{second}/start").status_code == 409
    desk.run_stage(first, ALL)
    assert desk.post(f"/stages/{second}/start").status_code == 200


def test_first_start_locks_set_up(desk: Desk, edition: dict[str, Any], live_stage: int) -> None:
    response = desk.client.put(
        f"/api/v1/editions/{edition['id']}/start-list",
        json={"text": "1, A, FRA, 1990-01-01, T"},
        headers=desk.org.headers("ORGANISER"),
    )
    assert response.status_code == 409
    assert "locked" in response.json()["error"]["message"]


def test_time_limit_check_answered_by_jury(desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, ALL[:-1])
    late = {"kind": "FINISH", "bibs": [9], "place": 9, "time": "5:00:00"}
    ok(desk.record(live_stage, [late]))
    ok(desk.close(live_stage))
    console = ok(desk.get(f"/stages/{live_stage}/console"))
    [check] = [c for c in console["checks"] if c["open"]]
    assert check["kind"] == "TIME_LIMIT"
    decision = {"kind": "TIME_LIMIT_DECISION", "check_key": check["key"], "answer": "CONFIRM"}
    wrong_facts = {**decision, "facts": {"time_ms": 1, "limit_ms": 2}}
    assert desk.record(live_stage, [wrong_facts], role="JURY", reason="x").status_code == 409
    ok(desk.record(live_stage, [decision], role="JURY", reason="outside the limit"))
    console = ok(desk.get(f"/stages/{live_stage}/console"))
    assert not [c for c in console["checks"] if c["open"]]
    again = desk.record(live_stage, [decision], role="JURY", reason="twice")
    assert again.status_code == 409
