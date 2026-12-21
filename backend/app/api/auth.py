"""Sign-in. The answer carries the token and the user's roles per organisation."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import passwords, tokens
from app.auth.access import CurrentUser
from app.db.models import Membership, Organisation, User
from app.db.session import get_session
from app.errors import Unauthorized

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: str
    password: str


class MembershipOut(BaseModel):
    organisation_id: int
    organisation_name: str
    role: str


class UserOut(BaseModel):
    id: int
    display_name: str
    memberships: list[MembershipOut]


class LoginOut(BaseModel):
    token: str
    user: UserOut


def user_out(session: Session, user: User) -> UserOut:
    rows = session.execute(
        select(Membership.organisation_id, Organisation.name, Membership.role)
        .join(Organisation, Organisation.id == Membership.organisation_id)
        .where(Membership.user_id == user.id)
        .order_by(Organisation.name, Membership.role)
    )
    return UserOut(
        id=user.id,
        display_name=user.display_name,
        memberships=[
            MembershipOut(organisation_id=org_id, organisation_name=name, role=role)
            for org_id, name, role in rows
        ],
    )


@router.post("/login")
def login(body: LoginIn, session: Annotated[Session, Depends(get_session)]) -> LoginOut:
    """Wrong email and wrong password give the same 401, so neither can be guessed apart."""
    user = session.scalar(select(User).where(User.email == body.email.strip().lower()))
    if user is None or not passwords.verify(body.password, user.password_hash):
        raise Unauthorized("wrong email or password")
    return LoginOut(token=tokens.issue(user.id), user=user_out(session, user))


@router.get("/me")
def me(user: CurrentUser, session: Annotated[Session, Depends(get_session)]) -> UserOut:
    return user_out(session, user)
