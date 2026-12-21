"""Who may do what. Every staff endpoint calls ``require`` with the organisation that owns the
thing it touches. Another organisation's data answers 404, not 403, so it does not leak."""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import tokens
from app.db.models import Edition, Membership, Race, Stage, User
from app.db.session import get_session
from app.errors import Conflict, Forbidden, NotFound, Unauthorized

bearer = HTTPBearer(auto_error=False)


def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    session: Annotated[Session, Depends(get_session)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise Unauthorized("sign in first")
    user = session.get(User, tokens.verify(credentials.credentials))
    if user is None:
        raise Unauthorized("sign in again: this account no longer exists")
    return user


CurrentUser = Annotated[User, Depends(current_user)]


def roles_in(session: Session, user_id: int, organisation_id: int) -> set[str]:
    rows = session.scalars(
        select(Membership.role).where(
            Membership.user_id == user_id, Membership.organisation_id == organisation_id
        )
    )
    return set(rows)


def require(session: Session, user_id: int, organisation_id: int, *roles: str) -> str:
    """The role the user acts with. No membership in the organisation → 404; none of ``roles``
    → 403. ORGANISER and JURY together are refused, even if the data says so."""
    held = roles_in(session, user_id, organisation_id)
    if not held:
        raise NotFound()
    if {"ORGANISER", "JURY"} <= held:
        raise Conflict("organiser and jury cannot be the same user")
    for role in roles:
        if role in held:
            return role
    raise Forbidden(f"this needs the role {' or '.join(roles)}")


def organisation_of_race(session: Session, race_id: int) -> int:
    race = session.get(Race, race_id)
    if race is None:
        raise NotFound()
    return race.organisation_id


def organisation_of_edition(session: Session, edition_id: int) -> int:
    edition = session.get(Edition, edition_id)
    if edition is None:
        raise NotFound()
    return organisation_of_race(session, edition.race_id)


def organisation_of_stage(session: Session, stage_id: int) -> int:
    stage = session.get(Stage, stage_id)
    if stage is None:
        raise NotFound()
    return organisation_of_edition(session, stage.edition_id)
