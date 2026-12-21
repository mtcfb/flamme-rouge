# Flamme Rouge

*Flamme rouge* ("red flag") is the red banner over the road that marks the last kilometre of a bike race: the moment the result is decided.

Flamme Rouge is a platform to run, publish and follow bicycle races. Organisers set up an edition and its stages, timekeepers record the race, the jury checks and publishes the official result, and the public follows stage results and standings as they change.

> **Status: work in progress.** This repository is being built in milestones. The results calculator comes first; the database, API, live updates, seed data and web app follow. This README grows with them.

## Documents

- [DESIGN.md](DESIGN.md): product and technical design (users, MVP scope, domain, flows, architecture, decisions, scale).
- [docs/](docs/): the MVP spec, decision records and the AWS design.
- [AI_USAGE.md](AI_USAGE.md): how AI tools were used, where they helped and where they failed.

## Layout

```
backend/
  app/calculator/   results calculator: pure functions, no database, no web framework
  tests/calculator/ its tests
```

## Run the calculator tests

Requires Python 3.12 or later.

```
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install pytest hypothesis ruff mypy   # on macOS/Linux: .venv/bin/python
.venv/Scripts/python -m pytest
.venv/Scripts/python -m ruff check app tests
.venv/Scripts/python -m mypy
```

The one-command `docker compose up` setup arrives with the infrastructure milestone.
