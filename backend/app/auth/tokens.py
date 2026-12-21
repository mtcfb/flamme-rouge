"""Signed tokens (JWT, HS256). A token says who you are, never what you may do: roles are read
from the database on every request, so a removed role stops working at once (ADR-008)."""

from datetime import UTC, datetime, timedelta

import jwt

from app.config import jwt_minutes, jwt_secret
from app.errors import Unauthorized

ALGORITHM = "HS256"


def issue(user_id: int) -> str:
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "iat": now, "exp": now + timedelta(minutes=jwt_minutes())}
    return jwt.encode(claims, jwt_secret(), algorithm=ALGORITHM)


def verify(token: str) -> int:
    """The user id in a valid token. Missing, expired or tampered tokens raise Unauthorized."""
    try:
        claims = jwt.decode(
            token, jwt_secret(), algorithms=[ALGORITHM], options={"require": ["exp", "sub"]}
        )
        return int(claims["sub"])
    except (jwt.PyJWTError, ValueError) as exc:
        raise Unauthorized("sign in again: the token is missing, expired or not valid") from exc
