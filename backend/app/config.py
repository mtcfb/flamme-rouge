"""Settings from the environment.

The database connection comes from ``DATABASE_URL`` when it is set, or else from the same
``POSTGRES_*`` variables the database container reads. Their defaults are for the local
demo only, so ``docker compose up`` needs no ``.env``; set your own values in ``.env``
(see ``.env.example``) for anything else.
"""

import os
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
