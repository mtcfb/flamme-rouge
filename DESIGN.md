# Flamme Rouge: Design Document

> *Flamme rouge* ("red flag") is the red banner over the road that marks the last kilometre of a bike race: the moment the result is decided. A platform to run, publish and follow road bicycle races. This document holds the decisions. Details: [full MVP design](docs/specs/2026-12-19-mvp-design.md) ("spec" below), [decision records](docs/decisions.md), [AWS sketch](docs/aws-infra.md).

## Summary

**Vision.** The place where a bicycle race is run and followed: the organiser's race office and the fan's front-row seat, on one set of results everyone can trust.

**Problem.** Results are made under time pressure and then reversed in public. At O Gran Camiño 2026 [the wrong rider wore the leader's jersey on the podium](https://www.domestiquecycling.com/en/news/leader-switch-drama-at-o-gran-camino-as-pinarello-handed-yellow-after-review/); at the Tour de France 2018 [a stage result was revised almost four hours later](https://www.cyclingnews.com/news/tour-de-france-officials-make-late-revisions-to-stage-2-results). It is hard because the rules differ between races and keep changing: since 2025, [a rider who crashes alone near the finish no longer automatically gets the group's time](https://cyclingnews.com/news/the-3km-rule-will-no-longer-apply-to-riders-crashing-solo).

**Answer.** Every result is *provisional* until a jury publishes it as *official*, and every change keeps its reason.

**First customer:** the organiser of a small or mid-size race, because they choose the system and their officials produce the results. **Fans are deliberately second: in sequence, not in importance.** **Built:** web (nginx + React), API (FastAPI), PostgreSQL. **Only designed:** AWS, GPS tracking, large audiences (§2.5). **Still open:** no organiser interviewed yet; some race rules are our assumptions (§1.5).

# Part 1: Product

## 1.1 Users and responsibilities

| User (as the brief names them) | Key need | What the MVP gives them | Later |
|---|---|---|---|
| **Organiser**: the customer | Set up the race, share results, close it | Set-up screens, archive | Sign-up, billing |
| **Commissaires**: timekeeper and jury, the daily users | Turn the finish line into an official result | Recording, checks, decisions, bulletin | Timing import |
| **Team staff** | Their riders' official times, penalties and the reasons | The bulletin and results, no sign-in | Live gaps (GPS), phase 3 |
| **Media** | Correct results fast, safe to quote | The bulletin and the read API | Widgets, phase 2 |
| **Fans** | Who leads, and is it final | A simple public page | Rich experience, phase 2 |

**Others we considered.** Riders, the race speaker, jersey sponsors and statistics sites only read what is published, so the page, bulletin and API serve them. The **national federation** receives official results: an export in phase 2, obligation not yet verified. The **platform operator** (us) creates organisations: seeded in the MVP, an admin screen with sign-up. Police, medical teams and broadcasters work with the race, not its results: out.

**Commissaires get two roles because they do two jobs.** The timekeeper records what happened; the jury decides and publishes. The organiser prepares the race and its rules but cannot change a result: the jury must be independent of the party that runs the race. **So one user cannot be both organiser and jury in the same organisation**; the system refuses it. Other combinations are allowed, because small races are short of people. Team staff, media and fans need no account: they read what is published.

| Action (inside the user's own organisation) | Organiser | Timekeeper | Jury | Anyone: team staff, media, fans |
|---|---|---|---|---|
| Set up, make public, cancel a stage, archive | Yes | – | – | – |
| Start a stage, record, close the finish | – | Yes | Yes | – |
| Correct an entry | – | While live | Until archived | – |
| Answer checks, penalise, publish | – | – | Yes | – |
| See drafts, recorded events and authors' names | Yes | Yes | Yes | – |
| See published races, results and changes | Yes | Yes | Yes | Yes |

## 1.2 Scope

**In the MVP**, by user:

| For | Features |
|---|---|
| Organiser | Set-up in three steps (race and rule settings, stages with sprints and climbs, start list pasted and checked row by row); make public; archive |
| Timekeeper | Race desk: start a stage; record passages, finishes, abandons and incidents, one by one or pasted; fix typing errors; close the finish; race simulator |
| Jury | The same desk: open checks, decisions and penalties with reasons, publish a numbered bulletin, correct an official stage |
| Anyone | Calendar, live stage page, results and standings after any stage, bulletins with what changed and why |

| Left out | Why | When |
|---|---|---|
| Rich fan experience: rider and team pages, favourites, notifications | Rests on trusted results | Phase 2 |
| Timing-system import, team time trials, copying last year's race | Pasted lists and common stage types cover a first small race | Phase 2 |
| GPS tracking, team staff tools | Need hardware and a data feed | Phase 3 |
| Organiser sign-up, billing, assigning roles | No second customer yet; demo accounts prove the roles. Ownership *is* built (§2.2) | Phase 2–3 |
| Rule engine for organiser-written rules | Need not confirmed; a wrong custom rule makes a wrong official result | If confirmed |
| Ticketing, payments, fantasy, native apps, translations | Other products, or no help in testing the idea | – |

**Phases.** *1. Run the race*, until an organiser completes a real edition without a parallel spreadsheet. *2. Follow the race*, until the public returns from stage to stage. *3. Feel the race.*

## 1.3 Main flows

**Flow A: the organiser runs an edition**

```mermaid
flowchart LR
  A[Create race, choose rules] --> B[Add stages] --> C[Paste start list, fix errors] --> D[READY: public] --> E[Officials run each stage: flow B] --> F[Archive]
```

**Flow B: officials run a stage**

```mermaid
flowchart LR
  A[Timekeeper: start, record, close finish] --> B[PROVISIONAL] --> C[Jury: answer checks, decide, publish] --> D[OFFICIAL, bulletin v1] -. jury corrects, with a reason .-> E[UNDER REVIEW] --> F[Jury publishes again: bulletin v2]
```

**Checks.** The system raises a check (time limit, incident near the finish) but never decides: the jury answers each with a reason, false alarms included. **There is no "publish anyway".** If the facts behind an answer change, the check opens again.

**Flow C: anyone follows a stage.** Calendar → edition → live stage page (passages, abandons, finishers) → provisional result and standings → official, with the bulletin. No standings while live: half a finish gives a wrong table.

**Key screens** (wireframes; also: calendar, edition, printable bulletin, sign-in, my races, set-up). The desk opens on what needs a decision; the public page always says which version it shows and whether it is official.

```text
JURY: RACE DESK (laptop)                                    PUBLIC STAGE PAGE (phone)
+--------------------------------------------------------+  +-------------------------------------+
| Tour of the Taurus > Stage 5   PROVISIONAL  v7         |  | Stage 5  Kemer > Olympos            |
|--------------------------------------------------------|  | PROVISIONAL v7, not yet official    |
| NEEDS A DECISION (2)          [Publish] blocked        |  |-------------------------------------|
| ! Time limit: #47 over by 0:42  [Confirm][Reinstate]   |  | ! Stage 4 is under review           |
| ! Final km: crash at 1.8 km, #22  [Give time][Dismiss] |  |-------------------------------------|
|   Reason: [_________________________________]          |  |  1  #11 Aksoy         4:12:07       |
|--------------------------------------------------------|  |  2  #24 Varga           s.t.        |
| ENTRIES                     [+ Penalty] [Correct]      |  |  ...                                |
| 14:02 FINISH  place 5  #42  4:12:09.480  timekeeper    |  |  5  #42 Lindqvist      + 0:02       |
| 13:58 VOID    place 3  "photo finish"    jury          |  | [Stage] [GC] [Points] [Mtn] [Team]  |
|--------------------------------------------------------|  |-------------------------------------|
| BEFORE PUBLISHING: changes vs v6, riders out, fines    |  | What changed in v7, and why  >      |
+--------------------------------------------------------+  +-------------------------------------+
```

**When an early stage is corrected** (stage 1, after stage 2 became official):

| Moment | Stage 1 | Stage 2 and its GC | The public sees |
|---|---|---|---|
| Correction entered | Under review | Official v1, unchanged | v1 of both; each page says "stage 1 is under review" |
| Stage 1 published again | Official v2 | Official v2, reissued at once | v2 of both, with what changed and why |
| …but stage 2 now needs a decision | Official v2 | Under review | Stage 1 v2; stage 2 v1, marked "under review", until the jury publishes it |

## 1.4 Domain: from the finish line to the standings

A **race** (Tour of the Taurus) is held as yearly **editions**; an edition has **stages**, and a one-day classic is an edition with one stage. **Teams** and **riders** take part through an **entry** (rider, team, bib) in one edition. Officials enter only the **raw finish** (place and time); group, official time, place and effects are calculated, so an explanation always exists.

| Classification | Made of | Ties broken by |
|---|---|---|
| General (GC) | Stage times in whole seconds − bonuses (finish 10/6/4 s, sprints 3/2/1 s) + time penalties | Time-trial fractions, sum of stage places, last stage |
| Points / Mountains | Points at finishes and sprints / at categorised climbs, − points penalties | Wins (stages, sprints / hardest climbs first), then GC |
| Youth | The GC, for riders born on or after a date the organiser sets | As GC |
| Team | Sum of each team's three best stage times, per day and overall | Sum of places, then best rider |

- **Time gaps.** On the stage, a rider's gap is their group's time minus the winner's. In a classification it is the rider's total minus the leader's, in whole seconds.
- **Abandons.** Did not start, did not finish, outside the time limit and disqualified each remove the rider from that stage on, from every classification. Places close up; nobody else's time moves.
- **Penalties.** Time, points or mountains points, relegation, fine and disqualification: each is a jury event with a reason, counts from that stage on, and appears in the bulletin.

**Groups come from gaps, not places:** 1 s or more behind the rider **directly ahead** starts a new group, so a rider 1.04 s behind the winner but 0.88 s behind the next keeps the winner's time. If a photo finish swaps second and third, one correction replaces both raw finishes: places, bonuses and points swap; group and official time do not.

## 1.5 Rules: who sets them, and which are ours

| Setting | Scope | Default | Changed by |
|---|---|---|---|
| Bonuses, points scales, time limits, youth date | Edition | Ready-made rule set | Organiser |
| Stage type, summit finish, sprints, climbs | Stage | – | Organiser |
| Protected final zone | Stage | 3 km | Organiser, up to 5 km with an approval reference |
| Group gap, tie-breaks, jersey priority | Product | Spec §7 | Nobody |

**Everything locks when the first stage starts.** After that, only a jury decision can treat a case differently.

- **From published rules** (a federation's summary of the UCI regulations, and press reports; the official text was not available): groups, the final-kilometres rule, bonuses, tie-breaks, team classification.
- **Our assumptions, not confirmed rules** (spec §7.10): a solo crash near the finish gets no protected time (the system suggests it, the jury decides); exactly 1.000 s starts a new group; a relegated rider drops to the back of their group; removing a rider never moves another rider's time.

## 1.6 How we would know it works

**The MVP is done when** a reviewer, after `docker compose up`, can: try to publish stage 5 and be refused; answer its checks and publish; simulate and publish stage 6 while the public page updates; correct stage 4 and see new versions of stages 4–6; and set up a new race. Anything that does not serve this walk-through is out.

**First pilot.** After interviews with 3–5 organisers, one small stage race runs alongside the organiser's current method. Measured on the same day: minutes from last finisher to official, and official results corrected later. **Continue** if it was faster and the organiser signs a paid order for the next edition; **change direction** if wrong or late results are not a problem they would pay to solve.

# Part 2: Technical

## 2.1 Architecture

```mermaid
flowchart LR
  subgraph entry[Entry layer: the only way in]
    NGX[MVP: nginx container]
    EDGE[Production: CDN + WAF, then load balancer]
  end
  subgraph api[api: FastAPI]
    AUTH[Auth service: JWT]
    WRITE[Staff API]
    SIM[Race simulator]
    READ[Public read API]
    SSE[Live stream: SSE]
    ING[Ingest service]
    ENG[Results calculator]
    BUS[Event bus]
  end
  DB[(PostgreSQL)]
  entry -- sign in --> AUTH
  entry -- request + JWT --> WRITE
  entry --> READ
  entry --> SSE
  WRITE -- verify token and role --> AUTH
  WRITE --> ING
  SIM --> ING
  ING --> ENG
  ING --> BUS --> SSE
  AUTH ---> DB
  ING ---> DB
  READ ---> DB
```

- **Ingest service** is the only write path, one transaction per request (§2.3). The simulator uses it too, so the demo tests the real path.
- **Results calculator** is plain Python without a database: settings, start list and events in; results and checks out, one tested function per rule. Different numbers are settings; different logic is a code change.
- **Auth service** is a separate component. Its JWT says who the user is; the role is checked per organisation on every request.
- **Staff API** handles set-up and race-desk requests; **Public read API** only reads stored versions and never calculates; **Event bus** (in memory in the MVP) tells the **Live stream** that a stage has a new version or status; the **Race simulator** plays a stage in about three minutes with a fixed random seed.
- **Entry layer.** Only nginx is reachable from outside Docker. The MVP has no WAF, because it runs on one machine.

## 2.2 Data model

```mermaid
erDiagram
  ORGANISATION ||--o{ MEMBERSHIP : "gives roles"
  USER ||--o{ MEMBERSHIP : has
  ORGANISATION ||--o{ RACE : owns
  ORGANISATION ||--o{ TEAM : owns
  ORGANISATION ||--o{ RIDER : owns
  RACE ||--o{ EDITION : "held as"
  EDITION ||--o{ STAGE : has
  EDITION ||--o{ ENTRY : "start list"
  TEAM ||--o{ ENTRY : in
  RIDER ||--o{ ENTRY : in
  STAGE ||--o{ CHECKPOINT : has
  STAGE ||--o{ RACE_EVENT : records
  STAGE ||--o{ STAGE_VERSION : "calculated as"
  STAGE ||--o{ BULLETIN : "published as"
```

- **A one-day classic is an edition with one stage.** One calculator, no special case.
- **`race_event` is append-only:** stage, sequence, kind (`FINISH`, `ABANDON`, `PENALTY`, `VOID` and seven more), entry, payload, reason, author. A correction voids an entry and adds another, with one reason.
- **Results live in versions.** `stage_version` holds the calculated stage result, every classification after the stage and the open checks, as one JSON document per version. `bulletin` is a frozen copy of one version plus what changed, the jury member and the time. Neither is ever edited; the rule settings sit on `edition` and `stage`.
- **Ownership from day one.** Race, team and rider carry an `organisation_id`; everything else belongs to the race above it. Access follows one path: resource → edition → race → organisation → role. Public endpoints read only public races and public versions, so nothing unpublished leaks.

## 2.3 API and data movement

REST under `/api/v1`, documented at `/docs`.

| Purpose | Endpoints |
|---|---|
| Sign in | `POST /auth/login` |
| Set up | `GET`, `POST /races` (name, country, one-day or stage race), `POST /races/{id}/editions` (year, rule settings), `PUT /editions/{id}/stages`, `POST /editions/{id}/start-list/preview`, `PUT /editions/{id}/start-list`, `POST /editions/{id}/ready`, `/archive` |
| Run a stage | `GET /stages/{id}/console`; `POST /stages/{id}/start`, `/events`, `/corrections`, `/close`, `/publish`, `/simulation` |
| Public | `GET /editions`, `/editions/{id}` (stages, start list, jersey holders), `/stages/{id}`, `/stages/{id}/standings?version=`, `/stages/{id}/changes`, `/stages/{id}/bulletins/{version}`, `/stages/{id}/live` (SSE) |

**Conventions.** Every result carries `stage_id`, `version`, `status` and `official`; a `?version=` read never changes and is cached long. Errors: `401` no token, `403` wrong role, `404` for another organisation's data, `409` if the stage moved on since the user loaded it (close and publish send the version seen), `422` with one error per pasted row.

**Data flow, one line:** record event → *[one transaction: lock stage, validate, append, calculate, commit version 14]* → notify live viewers ("stage 6 has version 14") → the page fetches the public version, cached forever. A correction takes the same path (a `VOID` plus the new entry); only publishing changes which version the public sees.

## 2.4 Decisions: benefit, cost, trigger

| Choice | What it gives the race | What it costs | Simpler option, and its risk | Revisit when |
|---|---|---|---|---|
| **Event log** | Every change explained | Care in corrections | Editable rows + history table: they drift apart | – |
| **Calculate on write, store versions** | Fast pages; old versions readable | Storage, small for text | Calculate on read: slow, nothing frozen | Recalculation is felt |
| **SSE** | Finishers appear at once | Open connections | Polling: fine for a small race; our fallback | Clients must send data |
| **Rule settings per race** | A new race needs settings, not code | A form and validation | Constants: code change per race | Organisers need their own logic |
| **Ownership in the data** | A second customer, no migration | One check per request | Add later: splitting shared data | Physical isolation needed |
| **PostgreSQL** | Row lock per stage for two recorders; JSON for versions | A container to run | SQLite: one writer at a time | GPS positions (§2.5) |
| **FastAPI** | Typed models, docs at `/docs`, async SSE | No built-in admin | Django: heavier, sync | – |
| **Own auth, JWT** | No external account, as the brief asks | We own password storage | Auth0 (external account); Keycloak (heavy) | Production (Cognito) |

React with Vite and integer milliseconds are argued in the [decision records](docs/decisions.md).

## 2.5 Scale and evolution (design only, not an MVP requirement)

**Many viewers (hypothetical, not a target).** A small race needs one server. If a Grand Tour used it, with an assumed 500,000 viewers refreshing every 5 s, polling would mean 100,000 requests a second; because versions never change, **a CDN serves almost all of it**, and writes stay at a few a second. Steps, each with a trigger: a CDN when public traffic slows the server → Redis and an SSE tier when one API process is not enough → a stream and workers for GPS. On AWS, in two zones: CloudFront + WAF, Fargate, Redis, RDS Multi-AZ + replica, backups in a second region ([details](docs/aws-infra.md)).

**Live tracking during a stage (phase 3).** A GPS unit on each bike sends a position every second: 176 riders make about 180 messages a second per race, small next to the viewers. Path: GPS feed → buffered stream → race-situation worker every 5 s → numbered snapshot on the CDN → viewers, after an SSE ping. Raw positions go to a time-series store.

- **Positions are not results:** outside the event log, never changing an official time, labelled "unofficial".
- **The worker** places each rider on the route by distance, forms groups on the road by time gap, and works out gaps to the leader and a virtual GC every 5 seconds.
- **If the feed drops,** the page shows the last situation and its age. As with results, viewers never touch the database.

