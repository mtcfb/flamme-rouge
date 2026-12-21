# Architecture Decision Records

Short records of the decisions summarised in [DESIGN.md §2.4](../DESIGN.md#24-decisions-benefit-cost-trigger). Each states the context, the decision, the alternatives and what it costs us.

---

## ADR-001: PostgreSQL as the single store

**Context.** The domain is strongly relational (races, editions, stages, entries) with integrity rules (one bib per edition, one stage number per edition). Regulations and snapshots are document-shaped.

**Decision.** PostgreSQL 16 for everything in the MVP: relational tables for reference data, JSONB for `rules` and snapshot rows.

**Alternatives.** *MongoDB*: natural for snapshots, but we would re-implement constraints and joins in code. *SQLite*: simplest, but weak concurrency and not what production would run, so tests would prove less.

**Consequences.** One technology to operate. A time-series store is added only when GPS tracking arrives.

---

## ADR-002: Server-Sent Events for live updates

**Context.** During a stage, data flows one way: from officials to viewers. Viewers need updates within seconds.

**Decision.** SSE (`EventSource`) carrying small `stage.updated {stage_id, status, version}` notifications, sent when the public version or the public status of a stage changes; clients fetch that version over normal HTTP. It covers open pages only, for live racing and for corrections.

**Alternatives.** *Polling*: simplest, but either wasteful or slow, and it multiplies origin load. *WebSocket*: bidirectional, which we do not need; harder through proxies and CDNs; manual reconnection.

**Consequences.** Built-in reconnection with `Last-Event-ID`. Long-lived connections need a dedicated push tier at scale (DESIGN §2.5). Because notifications carry no data, a client that misses one simply fetches the latest version.

---

## ADR-003: Append-only event log for results

**Context.** Results change after the finish: photo-finish corrections, penalties, 3 km decisions, reinstated riders. Juries must be able to explain every change.

**Decision.** Officials record `race_event`s: passages, finishes, abandons, incidents and jury decisions. An event holds what was recorded (for a finish: place and time); groups, official times and points are always calculated from it. A correction is a `VOID` of the old event plus a new event, with a mandatory reason. Results are derived from the non-voided events.

**Alternatives.** *Mutable result rows with an audit table*: familiar, but the audit table is a second source of truth that drifts.

**Consequences.** The audit trail is the data. The simulator and a future timing feed use the same write path. The per-stage bulletin is generated straight from the log. Reads never touch the log: see ADR-004.

---

## ADR-004: Compute on write, store versioned snapshots

**Context.** Reads outnumber writes by several orders of magnitude, and "GC after stage N" must be fast and stable.

**Decision.** On every accepted event, the ingest service recomputes the stage result and classifications for that stage and stores them as a new version. Later stages are recomputed only when the jury publishes, so an unfinished correction never reaches them.

**Alternatives.** *Compute on read*: simplest code, but every viewer pays the cost. *Database views or materialised views*: rules (same-time groups, tie-breaks) are awkward and hard to test in SQL.

**Consequences.** Snapshots for a version never change, so they can be cached indefinitely by a CDN. Publishing a correction to an early stage recomputes all later stages; the input is small (at most 180 riders × 21 stages).

---

## ADR-005: Rule settings per race, one function per rule

**Context.** Bonus seconds, points scales and time-limit percentages differ between organisers, race categories and years. Logic changes too, but we found one recent case: since 2025, a rider who crashes alone near the finish no longer automatically gets the group's time.

**Decision.** Numbers are settings, copied from a ready-made rule set into the edition (JSONB, validated by a Pydantic schema). Logic is plain code in the results calculator, one tested function per rule.

**Alternatives.** *Hard-coded constants*: fine for one race, wrong for a platform. *Versioned rule variants stored per edition*: our earlier decision, dropped, because one change of logic does not justify it and the jury decides that case anyway. *Plug-ins or a rule language for organisers*: far more to build and secure, with no proven need.

**Consequences.** A new number needs no code. New logic needs a code change and a release, not during a race. Frozen bulletins and archived editions keep old results stable.

**Revisit when** two races need different logic at the same time: add a second function and a setting to choose it.

**Known limit.** Organisers cannot write their own rules. If that need is confirmed, a rule engine may be required later, with its own safeguards: validation, a test run against past stages, and versions, because a wrong custom rule produces a wrong official result.

---

## ADR-006: Integer milliseconds for time

**Context.** Floating-point seconds accumulate rounding error across 21 stages, and regulations truncate to whole seconds on road stages.

**Decision.** Store and compute times as integers in milliseconds. Truncation to seconds is an explicit, tested step per stage type; time trials keep the raw value for tie-breaks.

**Consequences.** Exact arithmetic and equality; formatting happens only at the edge.

---

## ADR-007: Auth as a separate component, with JWT

**Context.** Only staff sign in; public reads are anonymous. Roles are held per organisation (ADR-012), and production will use an external identity provider.

**Decision.** Auth is its own component inside the API, with a small interface: sign in, verify a token, check a role in an organisation. `POST /auth/login` checks the password hash and returns a signed, short-lived JWT. **The token says who the user is, not what they may do**: the role is read from `membership` on each staff request. The signing key comes from the environment. Demo users are seeded.

**Alternatives.** *Auth inside the staff API*: less structure, but harder to replace later. *A separate auth container*: cleaner isolation, but another service to run for four demo users. *Role inside the token*: saves a query, but a removed role keeps working until the token expires, and one role does not fit several organisations. *Server sessions*: need shared storage once scaled. *Auth0 or another hosted provider*: needs an external account and network access at run time, which the brief rules out. *Keycloak*: can run in our own Docker Compose without an external account, but it adds a heavy service with its own configuration, for a few demo users.

**Consequences.** Every staff request costs one small indexed query. In production, an OIDC provider (Cognito, Entra ID, Auth0 or Keycloak) takes over sign-in and token issuing; the component keeps verifying tokens and checking roles, and the rest of the API does not change.

---

## ADR-008: FastAPI, SQLAlchemy 2 and Alembic

**Context.** Python backend required; we need SSE, typed request models and good API documentation.

**Decision.** FastAPI (async, Pydantic, OpenAPI at `/docs`), SQLAlchemy 2 ORM, Alembic migrations.

**Alternatives.** *Django + DRF*: the admin site would give an organiser UI for free, but async streaming is less natural and the extra weight is not needed for the MVP.

**Consequences.** We write the small admin features we need. If a large back office becomes central, Django admin is worth reconsidering.

---

## ADR-009: Vite + React SPA

**Context.** TypeScript and React required. The MVP has no SEO requirement and must run in Docker without external services.

**Decision.** Vite + React + TypeScript, TanStack Query for server state, served as static files by nginx, which also proxies `/api`.

**Alternatives.** *Next.js*: server rendering and SEO for public race pages, at the cost of a Node runtime container and more moving parts.

**Consequences.** Simple build and one origin. Public pages that need search visibility move to Next.js later; the API does not change.

---

## ADR-010: Simulator inside the API process

**Context.** Reviewers need to see a race in progress without real timing hardware.

**Decision.** An asyncio background task in the API process generates a plausible stage and sends events through the real ingest service.

**Alternatives.** *Separate worker container*: cleaner isolation, but another service to start and coordinate for a demo.

**Consequences.** With several API replicas, the simulator must move to a worker so that it runs once. Using the real ingest path means the demo also tests production code.

---

## ADR-011: Organiser first, fans second, by design

**Context.** The brief covers managing, viewing and tracking races and leaves the users and the order to us. Building for organisers and fans in equal depth does not fit an MVP.

**Decision.** Phase 1 is built around the organiser and the race officials. The fan experience is deliberately phase 2. Phase 1 still ships a simple public page, the read API and the live stream.

**Alternatives.** *Fans first*: a more striking demo, but it competes with established statistics sites and leaves the source of the data unsolved. *Both in equal depth*: two half-finished products.

**Consequences.** Rider and team pages, favourites, notifications and the detailed live view wait for phase 2. Public reads are kept separate from official writes, so the fan side can grow without changing how results are made. We revisit the order if organisers say that public reach, not results, is why they would adopt the platform.

---

## ADR-012: Organiser ownership in the data model from day one

**Context.** Serving many organisers is planned for phase 3, but the first data model had no owner for a race, roles that applied everywhere, and riders shared by all. Adding a column later is easy; splitting shared riders and rechecking every permission on real data is not. Riders' birth dates are personal data.

**Decision.** Shared tables with an owner. `race`, `team` and `rider` carry `organisation_id`; everything below a race gets its owner through it. Roles are held per organisation, and one access check guards every staff action and every draft. One user cannot be both organiser and jury in the same organisation, so the party that runs the race never publishes its results.

**Alternatives.** *Add tenancy later*: cheapest now, riskiest later. *`organisation_id` on every table*: simpler row-level security, but more places to disagree. *A schema or database per organiser*: strongest isolation, but too much to operate for small races, and the public calendar would have to read across all of them.

**Consequences.** Isolation depends on the access check, so it is tested with two organisations. The same rider in two organisers' races is stored twice; phase 2 rider pages need a link between them. Phase 3 adds organiser sign-up and PostgreSQL row-level security as a second barrier.
