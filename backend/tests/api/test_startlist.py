from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Entry, Rider
from app.services.startlist import parse
from tests.api.conftest import Org, build_edition, ok

API = "/api/v1"


def test_paste_tolerates_crlf_tabs_header_and_blank_lines() -> None:
    text = (
        "bib\trider\tnat\tborn\tteam\r\n"
        "1\t Ana Ruiz \tesp\t1999-01-02\tTeam Sol\r\n"
        "\r\n"
        "  \n"
        "2, Bo Li ,CHN,2001-05-06, Team Sol  \n"
    )
    rows = parse(text)
    assert [(r.bib, r.name, r.nationality, r.team, r.error) for r in rows] == [
        (1, "Ana Ruiz", "ESP", "Team Sol", None),
        (2, "Bo Li", "CHN", "Team Sol", None),
    ]


def test_each_wrong_line_has_its_own_message() -> None:
    text = "\n".join(
        [
            "1, A One, FRA, 1990-01-01, T",
            "2, B Two, FRA, 1990-01-01, T",
            "2, C Three, FRA, 1990-01-01, T",
            "4, D Four, FRA, 1990-01-01",
            "5, E Five, FRA, 01/02/1990, T",
            "-6, F Six, FRANCE, 1990-01-01, T",
        ]
    )
    errors = {r.row: r.error for r in parse(text) if r.error}
    assert set(errors) == {3, 4, 5, 6}
    assert "already used on line 2" in str(errors[3])
    assert "expected 5 fields" in str(errors[4])
    assert "YYYY-MM-DD" in str(errors[5])
    assert "positive whole number" in str(errors[6]) and "3-letter code" in str(errors[6])


def test_preview_marks_each_wrong_row_and_saves_nothing(
    client: TestClient, db: Session, org_a: Org
) -> None:
    view = build_edition(client, org_a, riders=3, ready=False)
    text = "\n".join(
        [
            "1, A, FRA, 1990-01-01, T",
            "2, B, FRA, 1990-01-01, T",
            "2, C, FRA, 1990-01-01, T",
            "4, D, FRA, 1990-01-01, T",
            "5, E, FRA, 1990-13-01, T",
        ]
    )
    url = f"{API}/editions/{view['id']}/start-list"
    headers = org_a.headers("ORGANISER")
    preview = ok(client.post(url + "/preview", json={"text": text}, headers=headers))
    assert preview["valid"] is False
    assert [r["row"] for r in preview["rows"] if r["error"]] == [3, 5]

    response = client.put(url, json={"text": text}, headers=headers)
    assert response.status_code == 422
    assert [r["row"] for r in response.json()["error"]["rows"]] == [3, 5]
    count = db.scalar(select(func.count()).select_from(Entry).where(Entry.edition_id == view["id"]))
    assert count == 3  # the earlier list is untouched


def test_accented_names_survive_and_match_case_insensitively(
    client: TestClient, db: Session, org_a: Org
) -> None:
    headers = org_a.headers("ORGANISER")
    first = build_edition(client, org_a, riders=1, ready=False, name="Race One")
    second = build_edition(client, org_a, riders=1, ready=False, name="Race Two")
    names = (
        "1, Çelik Ödegaard, TUR, 1998-02-03, Żyła Team\n"
        "2, Ødegaard Żyła, NOR, 1997-04-05, Żyła Team"
    )
    again = (
        "7,  çelik ödegaard , TUR, 1998-02-03, żyła team \n"
        "8, Ødegaard Żyła, NOR, 1997-04-05, ŻYŁA TEAM"
    )
    ok(
        client.put(
            f"{API}/editions/{first['id']}/start-list", json={"text": names}, headers=headers
        )
    )
    ok(
        client.put(
            f"{API}/editions/{second['id']}/start-list", json={"text": again}, headers=headers
        )
    )
    riders = db.scalars(
        select(Rider.name).where(Rider.organisation_id == org_a.id, Rider.name.not_like("Rider %"))
    ).all()
    assert len(riders) == 2
    assert set(riders) == {"Çelik Ödegaard", "Ødegaard Żyła"}
    view = ok(client.get(f"{API}/editions/{second['id']}/setup", headers=headers))
    assert {e["team"] for e in view["entries"]} == {"Żyła Team"}
