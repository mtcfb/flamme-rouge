from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.auth.access import require
from app.auth.memberships import add_membership, create_user
from app.config import jwt_secret
from app.db.models import Membership
from app.errors import Conflict, Forbidden, NotFound
from tests.api.conftest import PASSWORD, Org, ok


def test_login_returns_token_without_role(client: TestClient, org_a: Org) -> None:
    body = ok(
        client.post("/api/v1/auth/login", json={"email": "JURY@a.test ", "password": PASSWORD})
    )
    claims = jwt.decode(body["token"], jwt_secret(), algorithms=["HS256"])
    assert "role" not in claims
    assert body["user"]["memberships"] == [
        {"organisation_id": org_a.id, "organisation_name": "Club a", "role": "JURY"}
    ]


def test_wrong_password_401_with_error_body(client: TestClient, org_a: Org) -> None:
    response = client.post("/api/v1/auth/login", json={"email": "jury@a.test", "password": "x"})
    assert response.status_code == 401
    assert response.json() == {
        "error": {"code": "unauthorized", "message": "wrong email or password"}
    }


def _token(secret: str, minutes: int) -> str:
    now = datetime.now(UTC)
    return jwt.encode({"sub": "1", "exp": now + timedelta(minutes=minutes)}, secret, "HS256")


@pytest.mark.parametrize(
    "header",
    [
        None,
        "Bearer ",
        "Bearer garbage",
        "Basic abc",
        "EXPIRED",
        "OTHER_KEY",
    ],
)
def test_bad_tokens_401(client: TestClient, org_a: Org, header: str | None) -> None:
    if header == "EXPIRED":
        header = "Bearer " + _token(jwt_secret(), -1)
    elif header == "OTHER_KEY":
        header = "Bearer " + _token("another key that is long enough to sign", 10)
    headers = {"Authorization": header} if header is not None else {}
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401


def test_me_with_valid_token(client: TestClient, org_a: Org) -> None:
    body = ok(client.get("/api/v1/auth/me", headers=org_a.headers("ORGANISER")))
    assert body["display_name"] == "Organiser a"


def test_organiser_and_jury_same_org_refused(db: Session, org_a: Org) -> None:
    with pytest.raises(Conflict):
        add_membership(db, org_a.organiser.id, org_a.id, "JURY")
    with pytest.raises(Conflict):
        add_membership(db, org_a.jury.id, org_a.id, "ORGANISER")
    # the timekeeper may also be jury
    add_membership(db, org_a.timekeeper.id, org_a.id, "JURY")


def test_require_404_outside_organisation_403_without_role(
    db: Session, org_a: Org, org_b: Org
) -> None:
    with pytest.raises(NotFound):
        require(db, org_b.organiser.id, org_a.id, "ORGANISER")
    with pytest.raises(Forbidden):
        require(db, org_a.timekeeper.id, org_a.id, "ORGANISER")
    assert require(db, org_a.jury.id, org_a.id, "TIMEKEEPER", "JURY") == "JURY"


def test_removed_role_stops_working_at_once(db: Session, org_a: Org) -> None:
    user = create_user(db, "solo@a.test", PASSWORD, "Solo")
    add_membership(db, user.id, org_a.id, "TIMEKEEPER")
    assert require(db, user.id, org_a.id, "TIMEKEEPER") == "TIMEKEEPER"
    db.execute(delete(Membership).where(Membership.user_id == user.id))
    with pytest.raises(NotFound):
        require(db, user.id, org_a.id, "TIMEKEEPER")
