# AI Usage Note

## Tools and how I used them

- **Claude Code** was my assistant. It researched, drafted the documents and mockups, and wrote the code and tests.
- **Codex** was my reviewer. I took its reviews of the design back to Claude Code and decided which points to act on.
- **Plugins:** superpowers (an approved design before any code, then a written plan), UI/UX Pro Max (design and user-experience guidance for the web app), graphify and BuildPartner.ai.

For my day-to-day work I also automate tasks with Hermes agents and Paperclip. I kept them out of this project on purpose: for an MVP delivered against a deadline, I wanted two tools whose every step I could see, check and stop. Every turn is logged in a private journal: what I asked, what the AI did, where it was wrong and what I decided.

## Product design

The AI was fast at research and drafting, and weak at keeping the product aimed at the right user. The important product decisions came from me checking its work against the brief, and from outside reviews.

**1. Who the MVP is for**
- *How I used it:* I had Claude Code redo the analysis from the brief as a business analyst and product owner, and back every claim with web research.
- *Where it failed:* Its first product was built around fans. It named the commissaire and the fan as the main users, left the organiser with seed data and an API, and four of its five mockups were fan screens. It also claimed that no ready-made product existed.
- *Where it helped:* The research found four races that had publicly reversed a result, race rules that require set-up and results distribution from the organiser, and the existing tools (RaceResult, StageRaceGC) that disproved its own claim.
- *What I changed by hand:* The brief starts with "managing", and the organiser is the first user it lists. I set the order: organiser first, fans deliberately second, under one vision that grows towards fans. I also required thin set-up screens, because an organiser-first product must let an organiser create a race.

**2. Users and roles**
- *How I used it:* I compared the design against the five users the brief names, and brought in two Codex reviews.
- *Where it failed:* While cutting the document to five pages, the AI silently dropped the users table, so the design showed four internal roles instead of the brief's users. Codex found that one person could be both organiser and jury, which defeats an independent jury.
- *Where it helped:* Asked whether the brief's five users were the only ones, the AI grouped the others by what they need from us instead of adding rows: most only read what is published, and two have new needs (the federation and the platform operator).
- *What I changed by hand:* All five users are back with their needs. Commissaires are two roles (timekeeper records, jury decides and publishes), and the same person can no longer be organiser and jury in one organisation.

## Technical design

The AI produced a complete architecture quickly, but it missed things a production system needs. My questions and the reviews found them; the AI then fixed them well.

**1. Ownership from day one**
- *How I used it:* I asked directly: "Tenancy needs careful database design from day 1. Did we do that?"
- *Where it failed:* No. The AI had put tenancy in phase 3. Nothing said which organiser owns a race, so one organiser could change another's riders. A second AI agent that checked the design had missed it too. Later, when I asked for auth as a separate component with JWT, it turned out the AI had left one global role inside the token, which contradicted roles per organisation.
- *Where it helped:* Once asked, it proposed a small model: `organisation_id` on race, team and rider, roles per organisation, one access check, a second seeded organisation and an isolation test.
- *What I changed by hand:* I decided to add it now, not in phase 3, and that the token only says who the user is; the role is read on each request.

**2. The AWS design**
- *How I used it:* Claude Code drew the target architecture on AWS; I reviewed it, and Codex scored it 6.5/10.
- *Where it failed:* The architecture started at the browser, and the AWS design had no WAF. It proposed Timestream for LiveAnalytics, which AWS [closed to new customers in June 2025](https://docs.aws.amazon.com/timestream/latest/developerguide/AmazonTimestreamForLiveAnalytics-availability-change.html); its knowledge was out of date and it had not checked. Availability, recovery, failure behaviour, monitoring and cost had been left out.
- *Where it helped:* With the review in hand, it confirmed the Timestream change against the AWS notice, switched to Timestream for InfluxDB, which AWS now recommends for all time-series workloads ([FAQ](https://aws.amazon.com/timestream/faqs/)), and wrote what was missing: Multi-AZ vs read replica vs backups, recovery targets, what happens when Redis, SSE or a worker fails, race-day metrics and cost drivers.
- *What I changed by hand:* I required an entry layer (CDN, WAF, load balancer) in the architecture, and kept the reviewed design document unchanged unless I approve each edit.

Also worth noting: I first pushed for rules as replaceable components, then asked whether that was overthinking for a problem backed by one piece of research. It was. I simplified it to settings per race plus one tested function per rule.

## Implementation

The AI wrote code and tests quickly, and the checks (types, lint, tests, CI) caught its logic errors. What no check caught was security hygiene around the code: I found it by reading every diff, not only the result.

**1. Secrets in the repository and in CI**
- *How I used it:* Claude Code wrote the compose file, the CI workflow and the database setup. I reviewed each diff for secrets.
- *Where it failed:* It wrote the database password into the compose file. When it fixed that, it left the same password in the CI workflow it had written itself, in two places: the Postgres service and the test database URL. I found both; the AI had not. A reviewer reading the repository takes such a line for a real secret.
- *Where it helped:* Asked, it agreed and fixed each one without weakening the demo:
  - Compose reads the credentials from the environment with demo-only defaults, so `docker compose up` still needs no setup.
  - CI makes a random password for each run, masks it in the logs and passes it through the environment, which also tests the credentials-from-env path end to end.
  - For the database used by tests, it used trust authentication: the database exists only inside the job, so there is no password to leak. When I challenged that line a third time, it showed that the diff holds no password (`flamme` is the user name), and named what a real one would cost: a repository secret I would have to add.
- *What I changed by hand:* The rule: no password in any workflow or compose file; demo defaults only for the local one-command start.

**2. Checking the built app against the design**
- *How I used it:* After the AI had built the app and tested it running, I asked it to compare it with the user flows and features in `DESIGN.md`. Later I asked the same against the jury and timekeeper mockups, and for every function a staff member could need during a race.
- *Where it failed:* It had found the app working, yet three things the design promises were missing: the race desk had no button to cancel a stage (the API had it), the organiser could see the race rules but not change them, and set-up locked when a race became ready instead of when it starts. It found them only when asked to compare. The mockup comparison showed smaller differences: no pause for the simulator, no gap column in the last finishers, and no count of finished and still-racing riders.
- *Where it helped:* It read `DESIGN.md` without editing it and listed each gap with its cause (screen missing while the API existed, or a rule applied at the wrong moment). It also said what it had never run in a browser: the timekeeper role, a one-day race, correcting an official stage, and `docker compose up`; it did not claim everything was covered. It then built the three fixes with tests.
- *What I changed by hand:* I asked for the comparison and told it to fix the gaps in the app, not in the design: `DESIGN.md` stays the reference and changes only when I say so. The mockup differences I left for later.

Also worth noting: the look of the web app comes from the UI/UX Pro Max plugin. Its design-system search gave a dark, road-race style, and its interaction rules shaped the details: touch targets of at least 44 px, motion that stops for people who ask for less of it, and no external images. I kept the brand red, then pushed the result further: one style for every page including sign-in and staff pages, bicycle drawings riding along the hero road, and numbers on the home page that open filtered lists. I judged each result by looking at it in a browser, on a laptop and at phone width, and changed what looked wrong.

Also worth noting: I asked for Swagger early on, so a reviewer can try the API without reading code. The AI did not add a tool: it used the documentation FastAPI generates from the code, served at `/api/docs`, and CI checks that the page answers.

## What the research did not cover

I used AI to research the problem before choosing the MVP. All of the evidence comes from published sources: press reports and rule documents. **I have not spoken to any small-race organisers**, so their needs in `DESIGN.md` are informed assumptions, not findings.

With a real customer, my first step would be to talk to 3–5 organisers before building further.

## Guardrails I used

- **No code before an approved design.** The AI could research and write documents; it could not build.
- **Decisions are mine.** In the design, [Decided] marks my decisions, [Call] marks an AI proposal, and [Rule] marks something from a source.
- **Claims are checked.** Sources are linked, and unverified rules are listed as assumptions.
- **There is a record.** Every turn is logged: what I asked, what the AI did, where it was wrong and what I changed.
