"""API fixtures: a client bound to the test session, and factories for organisations, users and
races. Stage states are built through the services, the same way the API builds them."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth import tokens
from app.auth.memberships import add_membership, create_user
from app.db.models import Organisation, User
from app.db.session import get_session
from app.main import app

PASSWORD = "correct horse battery staple"


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: db
    yield TestClient(app)
    app.dependency_overrides.clear()


@dataclass
class Org:
    """An organisation with one user per role, and their auth headers."""

    organisation: Organisation
    organiser: User
    timekeeper: User
    jury: User

    @property
    def id(self) -> int:
        return self.organisation.id

    def headers(self, role: str) -> dict[str, str]:
        user = {"ORGANISER": self.organiser, "TIMEKEEPER": self.timekeeper, "JURY": self.jury}
        return {"Authorization": f"Bearer {tokens.issue(user[role].id)}"}


def make_org(db: Session, slug: str) -> Org:
    organisation = Organisation(name=f"Club {slug}", slug=slug)
    db.add(organisation)
    db.flush()
    users = {}
    for role in ("ORGANISER", "TIMEKEEPER", "JURY"):
        user = create_user(db, f"{role.lower()}@{slug}.test", PASSWORD, f"{role.title()} {slug}")
        add_membership(db, user.id, organisation.id, role)
        users[role] = user
    db.commit()
    return Org(organisation, users["ORGANISER"], users["TIMEKEEPER"], users["JURY"])


@pytest.fixture
def org_a(db: Session) -> Org:
    return make_org(db, "a")


@pytest.fixture
def org_b(db: Session) -> Org:
    return make_org(db, "b")


Post = Callable[..., Any]


def ok(response: Any, status: int = 200) -> Any:
    assert response.status_code == status, response.text
    return response.json()


def stage_body(number: int, stage_type: str = "FLAT", **extra: Any) -> dict[str, Any]:
    body = {
        "number": number,
        "date": f"2027-06-{number:02d}",
        "start_place": f"Town {number}",
        "finish_place": f"Town {number + 1}",
        "stage_type": stage_type,
        "distance_km": 30 if stage_type == "ITT" else 150,
        "summit_finish": False,
        "checkpoints": [],
    }
    return {**body, **extra}


def start_list(riders: int, team_size: int = 3) -> str:
    lines = []
    for i in range(1, riders + 1):
        team = (i - 1) // team_size + 1
        born = "2004-03-01" if i % 4 == 0 else "1996-07-15"
        lines.append(f"{i}, Rider {i}, FRA, {born}, Team {team}")
    return "\n".join(lines)


def build_edition(
    client: TestClient,
    org: Org,
    kind: str = "STAGE_RACE",
    stages: list[dict[str, Any]] | None = None,
    riders: int = 9,
    ready: bool = True,
    name: str = "Tour of Testland",
) -> dict[str, Any]:
    """Race → edition → stages → start list → READY, through the API. Returns the set-up view."""
    headers = org.headers("ORGANISER")
    race = ok(
        client.post(
            "/api/v1/races",
            json={"organisation_id": org.id, "name": name, "country": "FRA", "kind": kind},
            headers=headers,
        ),
        201,
    )
    edition = ok(
        client.post(f"/api/v1/races/{race['id']}/editions", json={"year": 2027}, headers=headers),
        201,
    )
    if stages is None:
        stages = [stage_body(1)] if kind == "ONE_DAY" else [stage_body(1), stage_body(2)]
    ok(client.put(f"/api/v1/editions/{edition['id']}/stages", json=stages, headers=headers))
    ok(
        client.put(
            f"/api/v1/editions/{edition['id']}/start-list",
            json={"text": start_list(riders)},
            headers=headers,
        )
    )
    if ready:
        ok(client.post(f"/api/v1/editions/{edition['id']}/ready", headers=headers))
    return ok(client.get(f"/api/v1/editions/{edition['id']}/setup", headers=headers))


class Desk:
    """Race-day calls for one organisation, as the race desk makes them."""

    def __init__(self, client: TestClient, org: Org) -> None:
        self.client, self.org = client, org

    def post(self, path: str, body: Any = None, role: str = "TIMEKEEPER") -> Any:
        return self.client.post(f"/api/v1{path}", json=body, headers=self.org.headers(role))

    def get(self, path: str, role: str = "JURY") -> Any:
        return self.client.get(f"/api/v1{path}", headers=self.org.headers(role))

    def start(self, stage_id: int) -> Any:
        return ok(self.post(f"/stages/{stage_id}/start"))

    def record(self, stage_id: int, events: list[dict[str, Any]], **body: Any) -> Any:
        role = body.pop("role", "TIMEKEEPER")
        return self.post(f"/stages/{stage_id}/events", {"events": events, **body}, role)

    def finishes(self, stage_id: int, bibs: list[int], first: int = 4 * 3600_000) -> Any:
        """Road finishes in the order given, one second apart (each rider its own group)."""
        events = [
            {"kind": "FINISH", "bibs": [bib], "place": i + 1, "time": _clock(first + i * 1000)}
            for i, bib in enumerate(bibs)
        ]
        return ok(self.record(stage_id, events))

    def close(self, stage_id: int) -> Any:
        version = ok(self.get(f"/stages/{stage_id}/console"))["version"]
        return self.post(f"/stages/{stage_id}/close", {"expected_version": version})

    def publish(self, stage_id: int) -> Any:
        version = ok(self.get(f"/stages/{stage_id}/console"))["version"]
        return self.post(f"/stages/{stage_id}/publish", {"expected_version": version}, "JURY")

    def events(self, stage_id: int) -> list[dict[str, Any]]:
        return list(ok(self.get(f"/stages/{stage_id}/console"))["events"])

    def run_stage(self, stage_id: int, bibs: list[int]) -> Any:
        """Start, every rider finishes, close, publish."""
        self.start(stage_id)
        self.finishes(stage_id, bibs)
        ok(self.close(stage_id))
        return ok(self.publish(stage_id))


def _clock(ms: int) -> str:
    seconds, rest = divmod(ms, 1000)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}.{rest:03d}"


@pytest.fixture
def desk(client: TestClient, org_a: Org) -> Desk:
    return Desk(client, org_a)


@pytest.fixture
def edition(client: TestClient, org_a: Org) -> dict[str, Any]:
    """A ready stage race: three flat stages, nine riders in three teams."""
    return build_edition(client, org_a, stages=[stage_body(1), stage_body(2), stage_body(3)])


@pytest.fixture
def live_stage(desk: Desk, edition: dict[str, Any]) -> int:
    stage_id = int(edition["stages"][0]["id"])
    desk.start(stage_id)
    return stage_id


ALL = list(range(1, 10))
