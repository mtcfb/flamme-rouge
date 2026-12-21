#!/bin/sh
# Bring the schema up to date, fill the demo data once, then serve. Both steps are idempotent,
# so every start runs them. SEED_DEMO=0 starts with an empty database instead.
set -e
alembic upgrade head
if [ "${SEED_DEMO:-1}" != "0" ]; then
    python -m app.seed.seed
fi
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
