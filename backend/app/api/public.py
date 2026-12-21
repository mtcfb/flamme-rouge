"""Public reads: no sign-in. A versioned result never changes, so it may be cached for a year;
the latest one for two seconds (spec §9)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.db.session import get_session
from app.services import public

router = APIRouter(tags=["public"])
DbSession = Annotated[Session, Depends(get_session)]

IMMUTABLE = "public, max-age=31536000, immutable"
SHORT = "public, max-age=2"


@router.get("/editions")
def calendar(session: DbSession) -> list[dict[str, Any]]:
    """Every edition that is ready or later, of every organisation."""
    return public.calendar(session)


@router.get("/editions/{edition_id}")
def edition(edition_id: int, session: DbSession) -> dict[str, Any]:
    return public.edition_page(session, edition_id)


@router.get("/stages/{stage_id}")
def stage(stage_id: int, session: DbSession, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = SHORT
    return public.stage_page(session, stage_id)


@router.get("/stages/{stage_id}/standings")
def standings(
    stage_id: int, session: DbSession, response: Response, version: int | None = None
) -> dict[str, Any]:
    body = public.standings(session, stage_id, version)
    response.headers["Cache-Control"] = IMMUTABLE if version is not None else SHORT
    return body


@router.get("/stages/{stage_id}/changes")
def changes(stage_id: int, session: DbSession) -> dict[str, Any]:
    return public.changes(session, stage_id)


@router.get("/stages/{stage_id}/bulletins/{number}")
def bulletin(stage_id: int, number: int, session: DbSession, response: Response) -> dict[str, Any]:
    response.headers["Cache-Control"] = IMMUTABLE
    return public.bulletin(session, stage_id, number)
