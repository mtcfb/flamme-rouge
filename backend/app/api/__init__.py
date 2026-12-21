"""HTTP endpoints under /api/v1, one module per area."""

from fastapi import APIRouter

from app.api import auth, console, live, public, run, setup

router = APIRouter(prefix="/api/v1")
router.include_router(auth.router)
router.include_router(setup.router)
router.include_router(run.router)
router.include_router(console.router)
router.include_router(public.router)
router.include_router(live.router)
