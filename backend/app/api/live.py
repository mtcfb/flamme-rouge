"""Live updates for the public pages: Server-Sent Events (ADR-004).

``GET /stages/{id}/live`` streams ``stage.updated`` with ``{stage_id, status, version}`` whenever
the public view of any stage of that edition changes: a new public version, or a new status.
Never results: the page fetches the stored version it is told about, so a cached, numbered read
does the heavy lifting. Staff-only changes (a correction still under review) say nothing.

The stream looks at the stored public view about once a second with a short-lived session, so it
holds no database connection while it waits, and works the same with several API processes.
"""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.db.session import get_session, session_factory
from app.services import public, versions

router = APIRouter(prefix="/stages", tags=["live"])
DbSession = Annotated[Session, Depends(get_session)]

POLL_S = 1.0
HEARTBEAT_S = 15.0

Snapshot = dict[int, tuple[str, int | None]]


def snapshot(session: Session, edition_id: int) -> Snapshot:
    """The public (status, version) of every stage of the edition."""
    return {s.id: versions.public_view(session, s) for s in versions.stages_of(session, edition_id)}


def changes(before: Snapshot, after: Snapshot) -> list[dict[str, Any]]:
    """One message per stage whose public status or version changed, in stage order."""
    return [
        {"stage_id": stage_id, "status": status, "version": version}
        for stage_id, (status, version) in after.items()
        if before.get(stage_id) != (status, version)
    ]


def _read(edition_id: int) -> Snapshot:
    with session_factory()() as session:
        return snapshot(session, edition_id)


def message(data: dict[str, Any]) -> str:
    return f"event: stage.updated\ndata: {json.dumps(data, separators=(',', ':'))}\n\n"


async def stream(request: Request, edition_id: int, first: Snapshot) -> AsyncIterator[str]:
    yield "retry: 3000\n\n"
    yield ": connected\n\n"
    before, quiet = first, 0.0
    while not await request.is_disconnected():
        await asyncio.sleep(POLL_S)
        after = await run_in_threadpool(_read, edition_id)
        sent = changes(before, after)
        for data in sent:
            yield message(data)
        before = after
        quiet = 0.0 if sent else quiet + POLL_S
        if quiet >= HEARTBEAT_S:
            yield ": ping\n\n"
            quiet = 0.0


@router.get("/{stage_id}/live")
def live(stage_id: int, request: Request, session: DbSession) -> StreamingResponse:
    """The stream for the stage's whole edition: a later stage changes when an earlier one does."""
    stage, edition = public.public_stage(session, stage_id)
    first = snapshot(session, edition.id)
    session.close()
    return StreamingResponse(
        stream(request, edition.id, first),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
