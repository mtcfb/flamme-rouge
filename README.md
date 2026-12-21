# Flamme Rouge

*Flamme rouge* ("red flag") is the red banner over the road that marks the last kilometre of a bike race: the moment the result is decided.

Flamme Rouge is a platform to run, publish and follow bicycle races. Organisers set up an edition and its stages, timekeepers record the race, the jury checks and publishes the official result, and the public follows stage results and standings as they change.

> **Status:** the MVP is built: results calculator, data model and API, live updates, race simulator, seed data and the web app. The tag `v1.0.0` marks the delivered version.
>
> The calculator came first on purpose: the race rules are the riskiest part, and as pure functions they could be built and tested before any container existed.

## Run it

Requires Docker. No accounts, no `.env` file: the database uses local demo credentials unless you set your own (copy `.env.example` to `.env`).

```
docker compose up --build
```

- Web: http://localhost:8080
- API docs: http://localhost:8080/api/docs
- Port 8080 taken? `WEB_PORT=8090 docker compose up --build`, or set it in `.env`.

On the first start the API fills the database with demo data (set `SEED_DEMO=0` to start empty). An old database volume keeps its old data: to start again from the seed, run `docker compose down -v` first.

### What you will find

- **Tour of the Taurus 2026**, a seven-stage race caught mid-race: stages 1–4 are official (stage 3 was republished after a correction), stage 5 is closed with open checks for the jury, stages 6 and 7 are scheduled.
- **Bosphorus Classic**: the 2025 edition is completed, the 2026 edition is ready. **Cappadocia GP** is still a draft.
- Two organisations, so you can see that each one sees only its own races.

### Sign in (demo only)

The public pages need no sign-in. For the staff pages, use **Staff sign-in**; the page lists the demo accounts and fills the form when you pick one. Every demo account has the same password, `demo1234` (local demo only; the sign-in page shows it too).

| Account | Role |
|---|---|
| `organiser@taurus.test` | organiser of Taurus Cycling |
| `timekeeper@taurus.test` | timekeeper |
| `jury@taurus.test` | jury |
| `organiser@anatolia.test` | organiser of a second organisation |

### A short walk-through

1. Open the home page. Follow **Tour of the Taurus** to see a stage result, the standings tabs (stage, GC, points, mountains, youth, team) and an official bulletin.
2. Sign in as the timekeeper, open the race office and the race desk of stage 6, and press **Simulate the race**. In another tab, open the public page of stage 6: it updates as the simulator records the stage.
3. When the simulator is done, close the finish. Sign in as the jury, answer the open checks with a reason and publish: the stage becomes official and a numbered bulletin appears.
4. Sign in as an organiser to set up a new race: race and rules, stages, start list (with a row-by-row preview), then "ready".

The simulator records through the same path a timekeeper uses; it never closes a finish and never decides a check. [`/simulator-preview.html`](frontend/public/simulator-preview.html) is a draft sketch of how it plays a stage; it will be redesigned in phase 2.

## Screenshots

Taken from the demo data, after `docker compose up`.

**Home page.** The race on the road now, the number of races and stages, and a way into every list.

![Home page: the race in progress, with a stage-by-stage status strip, the race leader and a link to the live stage](docs/img/home.png)

**Official stage result and standings.** Stage 4 is official; the tabs switch between the stage, general, points, mountains, youth and team classifications.

![Stage 4 of the Tour of the Taurus, official, with the stage result and the classification tabs](docs/img/stage-result.png)

**Race desk for the jury.** Stage 5 is closed but not published: two checks wait for a decision, each answered with a reason, and publishing stays blocked until both are answered.

![Race desk for stage 5: the list of recorded entries and the two checks that need a jury decision](docs/img/race-desk.png)

**On a phone.** A provisional result says so in words, so nobody mistakes it for the official one.

<img src="docs/img/stage-phone.png" alt="Stage 5 on a phone: a notice says the result is provisional until the jury publishes it" width="300">

## Documents

- [DESIGN.md](DESIGN.md): product and technical design (users, MVP scope, domain, flows, architecture, decisions, scale).
- [docs/](docs/): the MVP spec, decision records and the [AWS design](docs/aws-infra.md).
- [AI_USAGE.md](AI_USAGE.md): how AI tools were used, where they helped and where they failed.

The diagrams are written as code, not drawn by hand: the architecture and flow diagrams are Mermaid blocks inside the Markdown files, which GitHub draws, and the AWS picture was generated from an Eraser diagram-as-code source (kept in [docs/aws-infra.md](docs/aws-infra.md)) and exported as a PNG.

## Layout

```
docker-compose.yml   db (PostgreSQL 16), api (FastAPI), web (React behind nginx, proxies /api)
backend/
  app/calculator/    results calculator: pure functions, no database, no web framework
  app/db/            models, session; schema built by Alembic migrations (alembic/)
  app/auth/          sign-in, JWT, roles per organisation
  app/services/      set-up, recording, versions, publishing, public reads
  app/api/           the API under /api/v1: public, auth, set-up, race day, live stream, simulation
  app/simulator/     deterministic stage plan and the runner that records it
  app/seed/          demo data
  tests/             calculator, API, simulation and acceptance tests
frontend/            Vite, React and TypeScript: public pages, race desk, organiser set-up
.github/workflows/   CI on pull requests and on main: lint, types, tests on PostgreSQL, and a full
                     compose start (GitHub's ubuntu-latest; the CI_RUNS_ON variable can point it at
                     your own runner)
```

## Develop and test without Docker

Backend (Python 3.12 or later). The tests use an in-memory SQLite database; set `TEST_DATABASE_URL` to run them on PostgreSQL, as CI does.

```
cd backend
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"   # on macOS/Linux: .venv/bin/python
.venv/Scripts/python -m pytest
.venv/Scripts/python -m ruff check app tests
.venv/Scripts/python -m mypy
```

To run the API on its own, point `DATABASE_URL` at a database, create the schema and seed it:

```
export DATABASE_URL=sqlite:///demo.db   # PowerShell: $env:DATABASE_URL = "sqlite:///demo.db"
.venv/Scripts/python -m alembic upgrade head
.venv/Scripts/python -m app.seed.seed
.venv/Scripts/python -m uvicorn app.main:app --reload   # API on :8000
```

Without `JWT_SECRET` a random key is made at each start, so sign-ins end when the API restarts. Set `JWT_SECRET` if you run more than one API process.

Frontend (Node 22):

```
cd frontend
npm ci
npm test
npm run dev   # on :5173, proxies /api to :8000
```
