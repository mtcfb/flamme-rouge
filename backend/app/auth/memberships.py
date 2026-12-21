"""Giving users roles. The organiser and the jury are never the same person in one organisation:
the jury checks the organiser's race (spec §4)."""

from sqlalchemy.orm import Session

from app.auth.access import roles_in
from app.auth.passwords import hash_password
from app.db.models import ROLES, Membership, User
from app.errors import Conflict, Invalid


def add_membership(session: Session, user_id: int, organisation_id: int, role: str) -> Membership:
    if role not in ROLES:
        raise Invalid(f"unknown role {role}")
    held = roles_in(session, user_id, organisation_id)
    if role in held:
        raise Conflict(f"the user already has the role {role}")
    if {role} | held >= {"ORGANISER", "JURY"}:
        raise Conflict("organiser and jury cannot be the same user")
    membership = Membership(user_id=user_id, organisation_id=organisation_id, role=role)
    session.add(membership)
    session.flush()
    return membership


def create_user(session: Session, email: str, password: str, display_name: str) -> User:
    user = User(
        email=email.strip().lower(),
        password_hash=hash_password(password),
        display_name=display_name,
    )
    session.add(user)
    session.flush()
    return user
