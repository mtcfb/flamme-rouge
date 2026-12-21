#!/bin/sh
# Bring the schema up to date, then serve. Migrations are idempotent, so every start runs them.
set -e
alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
