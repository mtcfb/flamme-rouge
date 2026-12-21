from typing import Any

from fastapi.testclient import TestClient

from tests.api.conftest import ALL, Desk, Org, build_edition, ok

API = "/api/v1"


def _publish(desk: Desk, stage_id: int) -> Any:
    """Every rider finishes a stage that is already live; close and publish."""
    desk.finishes(stage_id, ALL)
    ok(desk.close(stage_id))
    return ok(desk.publish(stage_id))


def test_calendar_hides_drafts(client: TestClient, org_a: Org, org_b: Org) -> None:
    build_edition(client, org_a, ready=False, name="Draft Race")
    build_edition(client, org_b, name="Ready Race")
    names = [e["race"]["name"] for e in ok(client.get(f"{API}/editions"))]
    assert names == ["Ready Race"]


def test_draft_edition_404_publicly(client: TestClient, org_a: Org) -> None:
    draft = build_edition(client, org_a, ready=False)
    assert client.get(f"{API}/editions/{draft['id']}").status_code == 404
    assert client.get(f"{API}/stages/{draft['stages'][0]['id']}").status_code == 404


def test_live_stage_has_no_standings(client: TestClient, desk: Desk, live_stage: int) -> None:
    desk.finishes(live_stage, [2, 1])
    page = ok(client.get(f"{API}/stages/{live_stage}"))
    assert page["status"] == "LIVE"
    assert page["official"] is False
    assert [f["bib"] for f in page["live"]["finishers"]] == [2, 1]
    assert client.get(f"{API}/stages/{live_stage}/standings").status_code == 404


def test_provisional_result_is_public_but_not_official(
    client: TestClient, desk: Desk, live_stage: int
) -> None:
    desk.finishes(live_stage, ALL)
    ok(desk.close(live_stage))
    body = ok(client.get(f"{API}/stages/{live_stage}/standings"))
    assert body["status"] == "PROVISIONAL"
    assert body["official"] is False
    assert body["result"][0]["bib"] == 1
    assert {"stage_id", "version", "status", "official"} <= set(body)


def test_versioned_standings_cached_long_latest_short(
    client: TestClient, desk: Desk, live_stage: int
) -> None:
    published = _publish(desk, live_stage)
    latest = client.get(f"{API}/stages/{live_stage}/standings")
    assert latest.headers["cache-control"] == "public, max-age=2"
    pinned = client.get(f"{API}/stages/{live_stage}/standings?version={published['version']}")
    assert pinned.headers["cache-control"] == "public, max-age=31536000, immutable"
    body = pinned.json()
    assert body["official"] is True
    assert body["gc"][0]["bib"] == 1
    assert body["jerseys"]["GC"]["bib"] == 1
    assert body["team_day"][0]["team"] == "Team 1"


def test_unpublished_version_not_readable_publicly(
    client: TestClient, desk: Desk, live_stage: int
) -> None:
    published = _publish(desk, live_stage)
    seq = next(e["seq"] for e in desk.events(live_stage) if e["bibs"] == [1])
    ok(
        desk.post(
            f"/stages/{live_stage}/corrections",
            {
                "void_seqs": [seq],
                "events": [{"kind": "FINISH", "bibs": [1], "place": 1, "time": "3:59:00"}],
                "reason": "clock offset",
            },
            "JURY",
        )
    )
    newer = published["version"] + 1
    assert client.get(f"{API}/stages/{live_stage}/standings?version={newer}").status_code == 404
    body = ok(client.get(f"{API}/stages/{live_stage}/standings"))
    assert body["version"] == published["version"]
    assert body["status"] == "UNDER_REVIEW"


def test_public_payload_has_birth_year_only(
    client: TestClient, desk: Desk, edition: dict[str, Any], live_stage: int
) -> None:
    page = ok(client.get(f"{API}/editions/{edition['id']}"))
    rider = page["start_list"][0]
    assert rider["birth_year"] == 1996
    assert "birth_date" not in str(page)
    assert [s["status"] for s in page["stages"]] == ["LIVE", "SCHEDULED", "SCHEDULED"]


def test_edition_page_shows_winner_and_jerseys(
    client: TestClient, desk: Desk, edition: dict[str, Any]
) -> None:
    desk.run_stage(edition["stages"][0]["id"], ALL)
    page = ok(client.get(f"{API}/editions/{edition['id']}"))
    assert page["stages"][0]["winner"]["bib"] == 1
    assert page["jerseys"]["GC"]["name"] == "Rider 1"


def test_console_lists_events_with_authors_and_what_is_allowed(
    client: TestClient, desk: Desk, live_stage: int
) -> None:
    desk.finishes(live_stage, [1])
    console = ok(desk.get(f"/stages/{live_stage}/console", role="TIMEKEEPER"))
    assert console["events"][0]["author_name"] == "Timekeeper a"
    assert console["events"][0]["author_role"] == "TIMEKEEPER"
    assert console["allowed"]["record"] is True
    assert console["allowed"]["publish"] is False
    assert console["starters"] == ALL


def test_console_404_for_other_organisation(
    client: TestClient, org_b: Org, live_stage: int
) -> None:
    response = client.get(f"{API}/stages/{live_stage}/console", headers=org_b.headers("JURY"))
    assert response.status_code == 404
    assert client.get(f"{API}/stages/{live_stage}/console").status_code == 401
