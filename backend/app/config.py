"""Settings from the environment.

The database connection comes from ``DATABASE_URL`` when it is set, or else from the same
``POSTGRES_*`` variables the database container reads. Their defaults are for the local
demo only, so ``docker compose up`` needs no ``.env``; set your own values in ``.env``
(see ``.env.example``) for anything else.
"""

import os
import secrets
from functools import lru_cache
from urllib.parse import quote

LOCAL_DEFAULTS = {
    "POSTGRES_USER": "flamme",
    "POSTGRES_PASSWORD": "flamme",
    "POSTGRES_DB": "flamme",
    "POSTGRES_HOST": "db",
    "POSTGRES_PORT": "5432",
}


def _env(name: str) -> str:
    return os.environ.get(name) or LOCAL_DEFAULTS[name]


def database_url() -> str:
    if url := os.environ.get("DATABASE_URL"):
        return url
    user = quote(_env("POSTGRES_USER"), safe="")
    password = quote(_env("POSTGRES_PASSWORD"), safe="")
    host, port, name = _env("POSTGRES_HOST"), _env("POSTGRES_PORT"), _env("POSTGRES_DB")
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{name}"


@lru_cache(maxsize=1)
def jwt_secret() -> str:
    """Signing key for tokens. Without JWT_SECRET a random key is made at start: tokens then
    last until the API restarts, and no key is ever written in the repository."""
    return os.environ.get("JWT_SECRET") or secrets.token_urlsafe(32)


def jwt_minutes() -> int:
    """How long a token is valid. A race day is long; the default is 12 hours."""
    return int(os.environ.get("JWT_MINUTES") or 720)
