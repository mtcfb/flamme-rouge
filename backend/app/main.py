"""The API. Everything lives under /api/v1; the docs are at /api/docs."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, FastAPI, Response, status
from pydantic import BaseModel

from app import errors
from app.api import router
from app.db import database_ok

app = FastAPI(
    title="Flamme Rouge API",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)
errors.install(app)
app.include_router(router)


class Health(BaseModel):
    api: str
    database: str


def database_check() -> Callable[[], bool]:
    """A dependency so tests can swap the check without a database."""
    return database_ok


@app.get("/api/v1/health", response_model=Health, tags=["health"])
def health(
    response: Response, check: Annotated[Callable[[], bool], Depends(database_check)]
) -> Health:
    """The API is up; says whether the database answers. 503 when it does not."""
    if check():
        return Health(api="ok", database="ok")
    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return Health(api="ok", database="unavailable")
