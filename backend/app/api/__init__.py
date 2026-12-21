"""HTTP endpoints under /api/v1, one module per area."""

from fastapi import APIRouter

from app.api import auth

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
