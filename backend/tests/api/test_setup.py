from fastapi.testclient import TestClient

from tests.api.conftest import Org, build_edition, ok, stage_body

API = "/api/v1"


def test_create_race_edition_stages_startlist_ready(client: TestClient, org_a: Org) -> None:
    view = build_edition(client, org_a, ready=False)
    assert view["status"] == "DRAFT"
    assert view["next_step"] == "ready"
    assert [s["number"] for s in view["stages"]] == [1, 2]
    assert len(view["entries"]) == 9
    assert view["settings"]["time_limit_pct"]["FLAT"] == 8
    ready = ok(
        client.post(f"{API}/editions/{view['id']}/ready", headers=org_a.headers("ORGANISER"))
    )
    assert ready["status"] == "READY"
    assert ready["next_step"] == "run"

    races = ok(client.get(f"{API}/races", headers=org_a.headers("TIMEKEEPER")))
    assert races[0]["editions"][0]["status"] == "READY"


def test_ready_lists_what_is_missing(client: TestClient, org_a: Org) -> None:
    headers = org_a.headers("ORGANISER")
    race = ok(
        client.post(
            f"{API}/races",
            json={
                "organisation_id": org_a.id,
                "name": "Empty",
                "country": "BEL",
                "kind": "ONE_DAY",
            },
            headers=headers,
        ),
        201,
    )
    edition = ok(
        client.post(f"{API}/races/{race['id']}/editions", json={"year": 2027}, headers=headers), 201
    )
    assert edition["next_step"] == "stages"
    response = client.post(f"{API}/editions/{edition['id']}/ready", headers=headers)
    assert response.status_code == 422
    assert "one stage" in response.json()["error"]["message"]
    assert "a start list" in response.json()["error"]["message"]


def test_one_day_race_needs_exactly_one_stage(client: TestClient, org_a: Org) -> None:
    view = build_edition(client, org_a, kind="ONE_DAY", ready=False)
    response = client.put(
        f"{API}/editions/{view['id']}/stages",
        json=[stage_body(1), stage_body(2)],
        headers=org_a.headers("ORGANISER"),
    )
    assert response.status_code == 422
    assert "exactly one stage" in response.json()["error"]["message"]


def test_zone_above_3km_needs_approval_reference(client: TestClient, org_a: Org) -> None:
    view = build_edition(client, org_a, ready=False)
    headers = org_a.headers("ORGANISER")
    url = f"{API}/editions/{view['id']}/stages"
    response = client.put(url, json=[stage_body(1, protected_km=5), stage_body(2)], headers=headers)
    assert response.status_code == 422
    assert "approval reference" in response.json()["error"]["message"]
    ok(
        client.put(
            url,
            json=[
                stage_body(1, protected_km=5, protected_approval_ref="UCI 2027/14"),
                stage_body(2),
            ],
            headers=headers,
        )
    )


def test_climb_needs_category_and_must_be_on_course(client: TestClient, org_a: Org) -> None:
    view = build_edition(client, org_a, ready=False)
    bad = stage_body(
        1,
        checkpoints=[
            {"kind": "CLIMB", "name": "Col", "km": 80},
            {"kind": "SPRINT", "name": "Far", "km": 400},
        ],
    )
    response = client.put(
        f"{API}/editions/{view['id']}/stages",
        json=[bad, stage_body(2)],
        headers=org_a.headers("ORGANISER"),
    )
    message = response.json()["error"]["message"]
    assert response.status_code == 422
    assert "needs a category" in message
    assert "must lie on the course" in message


def test_editing_a_ready_edition_sends_it_back_to_draft(client: TestClient, org_a: Org) -> None:
    view = build_edition(client, org_a)
    assert view["status"] == "READY"
    body = ok(
        client.patch(
            f"{API}/editions/{view['id']}",
            json={"settings": {"finish_bonuses_s": [10, 6, 4]}},
            headers=org_a.headers("ORGANISER"),
        )
    )
    assert body["status"] == "DRAFT"


def test_bad_settings_are_refused(client: TestClient, org_a: Org) -> None:
    view = build_edition(client, org_a, ready=False)
    response = client.patch(
        f"{API}/editions/{view['id']}",
        json={"settings": {"youth_born_on_or_after": "not a date"}},
        headers=org_a.headers("ORGANISER"),
    )
    assert response.status_code == 422


def test_timekeeper_cannot_set_up_403(client: TestClient, org_a: Org) -> None:
    response = client.post(
        f"{API}/races",
        json={"organisation_id": org_a.id, "name": "X", "country": "FRA", "kind": "ONE_DAY"},
        headers=org_a.headers("TIMEKEEPER"),
    )
    assert response.status_code == 403


def test_other_organisation_gets_404(client: TestClient, org_a: Org, org_b: Org) -> None:
    view = build_edition(client, org_a)
    for method, path in [
        ("get", f"/editions/{view['id']}/setup"),
        ("post", f"/editions/{view['id']}/ready"),
        ("put", f"/editions/{view['id']}/stages"),
    ]:
        response = client.request(
            method.upper(), API + path, json=[], headers=org_b.headers("ORGANISER")
        )
        assert response.status_code == 404, path
    assert ok(client.get(f"{API}/races", headers=org_b.headers("ORGANISER"))) == []


def test_race_name_unique_per_organisation(client: TestClient, org_a: Org, org_b: Org) -> None:
    build_edition(client, org_a, ready=False)
    body = {
        "organisation_id": org_a.id,
        "name": "Tour of Testland",
        "country": "FRA",
        "kind": "ONE_DAY",
    }
    assert (
        client.post(f"{API}/races", json=body, headers=org_a.headers("ORGANISER")).status_code
        == 409
    )
    other = {**body, "organisation_id": org_b.id}
    assert (
        client.post(f"{API}/races", json=other, headers=org_b.headers("ORGANISER")).status_code
        == 201
    )
