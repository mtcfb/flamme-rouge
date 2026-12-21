# Flamme Rouge

*Flamme rouge* ("red flag") is the red banner over the road that marks the last kilometre of a bike race: the moment the result is decided.

Flamme Rouge is a platform to run, publish and follow bicycle races. Organisers set up an edition and its stages, timekeepers record the race, the jury checks and publishes the official result, and the public follows stage results and standings as they change.

> **Status: work in progress.** Built in milestones. Done so far: the results calculator, then the runnable skeleton (database, API, web) and CI. Next: the data model and API, live updates and the simulator, seed data, and the web app. This README grows with them.
>
> The calculator came before the skeleton on purpose: the race rules are the riskiest part, and as pure functions they could be built and tested before any container existed.

## Run it

Requires Docker. No accounts, no `.env` file: the database uses local demo credentials unless you set your own (copy `.env.example` to `.env`).

```
docker compose up --build
```

- Web: http://localhost:8080 (shows "API ok · database ok" once everything is up)
- API docs: http://localhost:8080/api/docs
- Port 8080 taken? `WEB_PORT=8090 docker compose up --build`, or set it in `.env`.

## Documents

- [DESIGN.md](DESIGN.md): product and technical design (users, MVP scope, domain, flows, architecture, decisions, scale).
- [docs/](docs/): the MVP spec, decision records and the AWS design.
- [AI_USAGE.md](AI_USAGE.md): how AI tools were used, where they helped and where they failed.

## Layout

```
docker-compose.yml   db (PostgreSQL 16), api (FastAPI), web (React behind nginx, proxies /api)
backend/
  app/calculator/    results calculator: pure functions, no database, no web framework
  app/main.py        the API, under /api/v1
  tests/             calculator and API tests
frontend/            Vite, React and TypeScript
.github/workflows/   CI on pull requests and on main: lint, types, tests, and a full compose start
                     (GitHub's ubuntu-latest; the CI_RUNS_ON variable can point it at your own runner)
```

## Develop and test without Docker

Backend (Python 3.12 or later):

```
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"   # on macOS/Linux: .venv/bin/python
.venv/Scripts/python -m pytest
.venv/Scripts/python -m ruff check app tests
.venv/Scripts/python -m mypy
.venv/Scripts/python -m uvicorn app.main:app --reload   # API on :8000
```

Frontend (Node 22):

```
cd frontend
npm ci
npm test
npm run dev   # on :5173, proxies /api to :8000
```
