# AI Usage Note

## Tools and how I used them

- **Claude Code** was my assistant. It researched, drafted the documents and mockups, and will write the code.
- **Codex** was my reviewer. I took its reviews of the design back to Claude Code and decided which points to act on.
- **Plugins:** superpowers (an approved design before any code, then a written plan), graphify and BuildPartner.ai.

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

## What the research did not cover

I used AI to research the problem before choosing the MVP. All of the evidence comes from published sources: press reports and rule documents. **I have not spoken to any small-race organisers**, so their needs in `DESIGN.md` are informed assumptions, not findings.

With a real customer, my first step would be to talk to 3–5 organisers before building further.

## Guardrails I used

- **No code before an approved design.** The AI could research and write documents; it could not build.
- **Decisions are mine.** In the design, [Decided] marks my decisions, [Call] marks an AI proposal, and [Rule] marks something from a source.
- **Claims are checked.** Sources are linked, and unverified rules are listed as assumptions.
- **There is a record.** Every turn is logged: what I asked, what the AI did, where it was wrong and what I changed.
