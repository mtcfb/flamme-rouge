# Flamme Rouge MVP: Full Design

Date: 2026-12-19 · Status: draft, waiting for approval

This is the working specification a builder plans from. The five-page `DESIGN.md` for the reviewers is condensed from it. Where the two disagree, this document wins until `DESIGN.md` is updated.

Labels used below: **[Decided]** was chosen by the product owner. **[Call]** is a proposal made while writing, open to correction. **[Rule]** comes from the rules research in §13.

## 1. Intent

Design and build a system for managing, viewing and tracking bicycle races, both multi-stage tours and one-day classics. It is a take-home assignment for a Solutions Architect role. Reviewers judge product thinking, technical design, working software, code quality and use of AI. The result must be something its author can defend decision by decision in a technical interview.

**Vision [Decided].** The place where a bicycle race is run and followed: the organiser's race office and the fan's front-row seat, on one set of results everyone can trust.

**Problem.** Results are announced under pressure and then reversed.

| Race | What happened | Time to correct |
|---|---|---|
| O Gran Camiño 2026, stage 3 | The wrong rider was announced as leader and wore the jersey on the podium | Over an hour |
| Tour of Britain 2022, stage 3 | Time gaps were amended and the race lead changed | Several hours |
| Tour de France 2018, stage 2 | 52 riders had been given the winner's time; only 11 kept it | Almost four hours |
| Tour of Denmark 2026, stage 2 | The wrong stage winner was declared from transponder data | About ten minutes |

The common failure is not that a result changed. It is that an unconfirmed result was presented as final.

**Why it is hard [Decided].** The rules are complex, differ between races and keep changing. Since 2025, [a rider who crashes alone no longer automatically gets the group's time](https://cyclingnews.com/news/the-3km-rule-will-no-longer-apply-to-riders-crashing-solo), and the protected zone [can be extended to 5 km](https://www.uci.org/pressrelease/the-uci-introduces-new-measures-to-promote-safety-at-road-races/2yeZpcND1F42EPkuML6VWo). The design answers with settings per race and one small function per rule (§7.9).

**What makes this product different.** Calculating standings is already solved: RaceResult supports stage races, and the free StageRaceGC calculates classifications from Excel. Flamme Rouge is about **confidence in a result**: is it provisional or official, who confirmed it, what changed and why.

## 2. Who it is for

| User | Phase | What they need |
|---|---|---|
| **Organiser** of a small or mid-size race | 1, the customer | Set up an edition, see where it stands, distribute results, close the race |
| **Commissaires: timekeeper** (results office) | 1, daily user | Enter passages, finishes and abandons quickly; fix typing errors |
| **Commissaires: jury** (the panel) | 1, daily user | See what needs a decision, decide with a reason, publish |
| **Team staff** | 1 reads; own tools in 3 | Their riders' official times, penalties and the reasons: in phase 1 the bulletin and results, no sign-in. Live gaps on the road need GPS (phase 3) |
| **Media** | 1 reads; widgets in 2 | Correct results fast, safe to quote: in phase 1 the bulletin and the public read API |
| **Fan** | 1 reads; deliberately second | Who leads and whether it is final: in phase 1 a simple public page; the rich experience in phase 2 |

**Why commissaires are two roles [Call].** The brief names commissaires as one group, but they do two jobs: the timekeeper records, the jury decides and publishes. Splitting them lets a race give the keyboard to a volunteer without giving away the power to publish. Team staff, media and fans have no account in the MVP; in the tables below they are "Public".

**Others we considered [Call].** The brief's five users are examples, so we looked further and grouped the rest by what they need from us:

| Users | What they need from us | Answer |
|---|---|---|
| Riders, race speaker and race radio, jersey sponsors, statistics sites | Correct, current results | Already served by the public page, the bulletin and the read API |
| National federation (and the UCI for ranked races) | The official results, delivered | A results export (CSV) in phase 2. **Not verified:** what an organiser must deliver, in which format and by when. To ask in the organiser interviews |
| Platform operator (us: support, onboarding) | Create organisations, help an organiser | Seeded in the MVP. An admin screen comes with organiser sign-up (phase 2–3) |
| Police, medical teams, local authorities, broadcast graphics, betting, fantasy | They work with the race, not its results, or are other products | Out of scope |

**Organiser first, fans second [Decided].** Fans are second in sequence, not in importance. Their features are only as good as the results beneath them.

### 2.1 Who decides what

**The organiser prepares the race and its rules. The timekeeper records what happened. The jury decides and publishes.** The organiser cannot change or publish a result: the jury must be independent of the party that runs the race.

| Action | Organiser | Timekeeper | Jury | Public |
|---|---|---|---|---|
| Create and edit a race, stages, start list, rules (until the first start) | Yes | – | – | – |
| Make a race public (READY), cancel a stage, archive | Yes | – | – | – |
| Start a stage, record, close the finish | – | Yes | Yes | – |
| Correct an entry while the stage is LIVE | – | Yes | Yes | – |
| Correct an entry after the finish is closed | – | – | Yes | – |
| Answer checks, penalties, relegations, disqualifications | – | – | Yes | – |
| Publish and republish | – | – | Yes | – |
| Run the simulator | Yes | Yes | Yes | – |
| See a draft race | Yes | Yes | Yes | – |
| See recorded events, open checks, names of authors | Yes | Yes | Yes | – |
| See published races, results, bulletins and the list of changes (role only, no name) | Yes | Yes | Yes | Yes |

"Yes" always means **inside the user's own organisation**. Each action records the role it was done in.

**Which roles can be combined [Call].** Small races are short of people, so a user may be organiser and timekeeper, or timekeeper and jury. **A user cannot be organiser and jury in the same organisation**, demo accounts included. The combination is refused when a membership is saved, and checked again on every jury action. A timekeeper who is also jury may publish a stage they recorded; the bulletin names them. *Known limit:* the system separates accounts, not people. One person with two accounts can get around it, so the jury's name is printed on every bulletin.

Assigning roles to people is not in the MVP: demo accounts are seeded (§11).

**How it is enforced.** Every staff request follows the same path: the resource (stage, event, entry, bulletin) → its edition → its race → the organisation → the user's role there. Public endpoints are separate and read only editions that are READY or later, and only the public version of a stage, so a draft or an unpublished correction cannot leak through them.

## 3. Goals, non-goals, anti-goals

**Goals**
1. An organiser can take a race from an empty form to a public archive without leaving the product.
2. Every public number says whether it is provisional or official.
3. Every change after a first entry shows what changed, when and why.
4. Classifications and time gaps are correct for the rules in §7, and tests prove it.
5. A reviewer can see all of this within minutes of `docker compose up`.

**Non-goals.** Everything in §11, each with its reason.

**Anti-goals.** The work has failed, even if it runs, if:
- a provisional result can be mistaken for an official one;
- a result can change without a trace;
- the system makes a decision that belongs to the jury;
- many features exist and none is finished.

## 4. Constraints

- Backend in Python, frontend in TypeScript and React.
- One `docker compose up` on a clean machine. No manual steps, external accounts, paid keys, or network access at run time (fonts are bundled).
- About two days of work. Submission by Wednesday 23 December 2026, Turkish time.
- `DESIGN.md` is at most five pages.
- The interface is in English. Public pages work on a phone; staff pages are designed for a laptop.

## 5. Approaches considered

**Who the MVP is built around.** *Organiser first* [Decided] covers managing, viewing and tracking in one thin line. *Fans first* makes a more striking demo, but competes with established statistics sites and leaves the source of the data unsolved.

**How a race is set up.** *Thin set-up screens* [Decided] let an organiser create a race. *Seeded data that can only be edited* is faster to build, but the first step of the lifecycle would not really work.

**How race-day results are stored.**

| Approach | For | Against |
|---|---|---|
| **Event log** [Decided]: entries are never edited; a correction voids one and adds another; results are calculated from what remains | The explanation is part of the data; the simulator and manual entry share one path | Corrections and recalculation need more care |
| Editable results plus a history table | Fastest to build | The history can drift from the result it explains |
| Editable draft with frozen publications | Easy to explain | Loses who changed what between publications; live racing needs a second path |

The event log covers race day only. Set-up data is ordinary editable data **[Call]**.

## 6. The life of an edition

```mermaid
stateDiagram-v2
  direction LR
  [*] --> DRAFT
  DRAFT --> READY: set-up complete
  READY --> ACTIVE: first stage starts, set-up locks
  ACTIVE --> COMPLETED: organiser archives
  COMPLETED --> [*]
```

```mermaid
stateDiagram-v2
  direction LR
  [*] --> SCHEDULED
  SCHEDULED --> LIVE: start
  SCHEDULED --> CANCELLED: cancel, with a reason
  LIVE --> PROVISIONAL: close the finish
  PROVISIONAL --> OFFICIAL: jury publishes
  OFFICIAL --> UNDER_REVIEW: correction
  UNDER_REVIEW --> OFFICIAL: jury publishes again
```

### 6.1 Set up (organiser)

Three steps, saved as you go:

1. **Race.** Pick one of the organisation's races, or create one (name, country, stage race or one-day: `POST /races`). Then the edition: year and rule set (`POST /races/{id}/editions`); the form shows the rule values and lets the organiser change them (§7.8). The next year of a race is a new edition of the same race.
2. **Stages.** Date, start and finish place, type (flat, hilly, mountain, individual time trial), distance, summit finish yes or no, and checkpoints: intermediate sprints and categorised climbs with their kilometre. A one-day race has exactly one stage; a stage race has at least two.
3. **Start list.** Paste rows of `bib, rider, nationality, birth date, team`. A preview marks each wrong row with its problem (duplicate bib, invalid date, missing field). Nothing is saved until every row is valid. Pasting again replaces the list.

**Ready** is a button that checks the whole set-up and lists what is missing. A DRAFT edition is private; from READY it is public. Set-up stays editable until the first stage starts, then locks. Riders and teams are matched by name (riders also by birth date) **within the same organisation only**, otherwise created.

### 6.2 Run the stage (timekeeper)

- A stage can start when every earlier stage has an official version or is CANCELLED **[Call]**: today's start list depends on yesterday's jury decisions. An earlier stage that is UNDER_REVIEW does not block the start, because a race cannot wait for it; its last official version counts until the jury publishes again.
- Starters are all riders not out of the race.
- **Record:** a passage at a checkpoint (place, optional time), a finish (place, time), an abandon (did not start, did not finish), an incident (riders, kilometre, crash or mechanical or puncture).
- In an individual time trial a finish is bib and time only; places follow from the times (§7.1).
- Passages and finishes can be entered one by one or pasted as a list (`place, bib, time`, or `bib, time` in a time trial). A list is accepted as a whole or rejected as a whole, with an error per row.
- A time is the elapsed race time, written `h:mm:ss` with up to three decimals.
- **Close the finish** moves the stage to PROVISIONAL. It is refused while a starter is unaccounted for. On a road stage it is also refused while a place is missing or used twice, or a later place has an earlier time.

### 6.3 Decide (jury)

The jury page opens on **what needs a decision**. Checks are calculated from the events, never stored:

| Check | Raised when | Jury answers |
|---|---|---|
| Time limit | A rider's stage time is over the limit | Confirm (rider is out) or reinstate |
| Final kilometres | An incident is recorded inside the protected zone, solo crashes included (§7.3) | Give the time of a named rider's group, or dismiss |
| Rider not accounted for | A later correction puts a rider back in the race with no finish or abandon here | Record what happened to the rider |
| Decision no longer matches | The facts behind an earlier decision have changed | Keep the decision or withdraw it |

**When the facts change [Call].** A decision stores the facts it was based on: the rider's time and the limit, or the incident and the named rider. If a correction changes them, the decision stays in effect but is raised as a check again. The system never withdraws it. A final-kilometres decision follows the named rider's group, so a new time for that group alone does not reopen it.

**Life of a check [Call].** `open → resolved`, and back to `open` if its facts change or its decision is withdrawn.

- Only the jury resolves a check, and always with one of the answers above and a reason.
- **There is no "publish anyway".** A false alarm is resolved like any other check: *reinstate* or *dismiss*, with a reason. That keeps one path, and every exception is in the record.
- A wrong answer is corrected like any entry: void it and answer again, with a reason. After publication this is a correction of an official stage (§6.4).
- Before publishing, the jury sees a summary: the checks with their answers and reasons, penalties, riders out, and what changes against the previous version.

The jury can also record a penalty (time, points or mountains points), a relegation, a fine or a disqualification. **Every jury action requires a reason.**

**Correcting an entry** replaces one or more entries in a single step: old entries are voided, new ones added, with one reason. This matters because swapping second and third place is one correction, not two broken states.

### 6.4 Publish (jury)

- Publishing is refused while a check is open, or while an earlier stage is not OFFICIAL or CANCELLED.
- It makes the stage OFFICIAL and creates a **bulletin** (the official communiqué): a frozen, numbered document with the stage result, all classifications, riders out, penalties, fines, decisions with reasons, the publishing jury member and the time. It is a web page with a print layout.
- **Correcting an official stage** moves it to UNDER_REVIEW. The public keeps seeing the last official version with a notice that a correction is under review, never the unfinished one **[Call]**. Standings after any later stage carry the same notice, because they are built on the stage under review.
- **A correction under review affects only its own stage [Call].** Later stages keep using the last official version of the corrected stage, so nothing unfinished reaches their standings.
- Publishing again creates version 2 of the bulletin, starting with what changed and why. Later stages are then recalculated in order:
  - an official stage with nothing to decide gets a reissued bulletin with the same explanation;
  - the first official stage that now has an open check moves to UNDER_REVIEW, and the process stops there. It continues when the jury publishes that stage;
  - a live or provisional stage is simply recalculated.
- Before publishing a correction, the jury sees which later stages will change and which will need a decision.

**Example: stage 1 is corrected after stage 2 became official**

| Moment | Stage 1 | Stage 2 and the GC after it | The public sees |
|---|---|---|---|
| Jury enters the correction | UNDER_REVIEW | OFFICIAL, version 1, unchanged | Version 1 of both, each with "stage 1 is under review" |
| Jury publishes stage 1 again; nothing to decide in stage 2 | OFFICIAL, version 2 | OFFICIAL, version 2, reissued at once | Version 2 of both, with what changed and why |
| Or: stage 2 now has an open check | OFFICIAL, version 2 | UNDER_REVIEW | Stage 1 version 2; stage 2 version 1 with a notice, until the jury publishes it |

One jury publication covers stage 1 and every later stage that needs no decision; the jury sees that list before confirming. Open pages get the notice and the new versions through the live stream (§8). People who are not on the page are not told: email and phone notifications are phase 2.

### 6.5 View (public, no sign-in)

- **Calendar:** editions with their status, stage races and one-day races together.
- **Edition:** stages with status and winner, current jersey holders.
- **Stage:** while LIVE, the checkpoints passed with order and gaps, abandons, and finishers as they arrive. **Standings are not shown while a stage is live** **[Call]**, because half a finish gives a wrong table. From PROVISIONAL on: the result, classifications after this stage, the changes list and the bulletin.
- **Standings after any stage** can be selected.
- Public pages show the role behind a change (timekeeper, jury), not the person's name, and never a full birth date. The bulletin names the jury member who published it.

### 6.6 Archive (organiser)

When every stage is OFFICIAL or CANCELLED, the organiser archives the edition. It becomes read-only and stays public. Archived editions are never recalculated, even if the calculator changes later.

## 7. Race rules

Times are whole milliseconds. All calculations are exact integers.

### 7.0 From the finish line to a result

What was recorded and what it means are kept apart. Only the first row is entered; the rest is calculated.

| Concept | Meaning | Changed by |
|---|---|---|
| **Raw finish** | Place and time as recorded: the `FINISH` event | A correction (void and re-enter) |
| **Group** | Riders with less than 1 s between neighbours | Only a change in raw times |
| **Official time** | The group's time, or the time given by a final-kilometres decision | Groups, jury decision |
| **Official place** | Raw place after removals and relegations | Removal, relegation |
| **Status** | Finished, did not start, did not finish, outside the time limit, disqualified | Abandon, jury decision |
| **Effect** | What the stage adds to each classification: time, bonus, points | All of the above, and penalties |

**Example,** the first five riders of a flat stage:

| Raw place | Bib | Raw time | Gap to rider ahead | Group | Official time | Bonus | Points |
|---|---|---|---|---|---|---|---|
| 1 | 11 | 4:12:07.310 | – | 1 | 4:12:07 | 10 s | 50 |
| 2 | 24 | 4:12:07.450 | 0.140 | 1 | 4:12:07 | 6 s | 30 |
| 3 | 3 | 4:12:07.470 | 0.020 | 1 | 4:12:07 | 4 s | 20 |
| 4 | 15 | 4:12:08.350 | 0.880 | 1 | 4:12:07 | – | 18 |
| 5 | 42 | 4:12:09.480 | 1.130 | 2 | 4:12:09 | – | 16 |

Bib 15 finishes 1.04 s after the winner but still gets the winner's time, because the gap to the rider directly ahead is under 1 s. **Groups come from the gaps, never from the places.**

**Photo finish.** The jury finds that bib 3 beat bib 24. One correction voids both `FINISH` events and records bib 3 in place 2 (4:12:07.450) and bib 24 in place 3 (4:12:07.470). Places, bonuses (6 s and 4 s) and points (30 and 20) swap. Group and official time stay the same, so in the GC bib 3 gains 2 s and bib 24 loses 2 s.

### 7.1 Stage time and groups

- **Road stages [Rule].** Riders are ordered by finishing place. A rider starts a new group when they finish **1 second or more** after the rider directly ahead. Everyone in a group gets the time of its first rider, cut to whole seconds. A long line with small gaps is one group.
- **Individual time trials [Rule].** Each rider keeps their own time. Place follows from time. Riders with identical times share the place and its points **[Call]**.

### 7.2 Relegation

A relegated rider is placed last in their group and keeps the group's time. Riders behind them in the group move up, and stage points and bonuses follow the new places. Several relegated riders keep their original order. *Not confirmed in the rules source.*

### 7.3 Final kilometres [Rule]

- The protected zone is 3 km, set **per stage**. It can be extended up to 5 km, as on [seven stages of the 2025 Tour de France](https://www.uci.org/pressrelease/the-uci-provides-update-on-safers-activities-in-safety-in-road-races/SmJSBe9k32iQpUwV0V7gu). There the UCI announced the stages; we did not find the approval procedure in a source. So the product does not treat an extension as a free choice: the form asks for an approval reference, which is printed in the bulletin **[Call]**.
- It does not apply to time trials or summit finishes.
- Punctures, mechanicals and crashes involving several riders are eligible.
- A rider who **crashes alone** is not, since 2025, according to press reports. **MVP assumption, to be verified against the official text.** Until then the system does not apply it by itself: a solo crash in the zone also raises a check, with "dismiss" suggested and the reason shown, and the jury answers **[Call]**.
- The rider gets the time of the group they were with. Their finishing place does not change.

### 7.4 Time limit [Rule]

The limit is the winner's time plus a percentage set per stage type. It is checked after groups and final-kilometre decisions. Only the jury can confirm or reinstate.

### 7.5 Out of the race

Did not start, did not finish, disqualified and outside the time limit all remove a rider from that stage's result and from every classification from that stage on. Later entries for that rider are ignored. Places below a removed finisher close up. Checkpoint places do not **[Call]**.

**Groups do not change when a rider is removed [Call].** They are formed from the finish as it happened, removed riders included, so nobody else's time moves. The time limit is taken from the best-placed rider still in the result.

### 7.6 Classifications

| Classification | Value | Ties, in order |
|---|---|---|
| **General (GC)** [Rule] | Stage times in whole seconds, minus bonuses, plus time penalties | Fractions of a second from time trials; sum of stage places; place on the last stage ridden |
| **Points** [Rule] | Points at finishes and sprints, minus points penalties | Stage wins; sprint wins; GC |
| **Mountains** [Rule] | Points at climbs, minus penalties | First places on the hardest category, then the next; GC |
| **Youth** | The GC, limited to riders born on or after a date the organiser sets | As GC |
| **Team, day** [Rule] | Sum of the team's three best stage times | Sum of those three places; best placed rider |
| **Team, general** [Rule] | Sum of the day totals | Day wins, then second places, and so on; best rider in GC |

- **Bonuses [Rule]:** 10, 6, 4 seconds at the finish and 3, 2, 1 at intermediate sprints. GC only. Never in a time trial. At most three bonus sprints per stage.
- Teams with fewer than three riders leave the team classification [Rule].
- Individual penalties do not change team times **[Call]**.
- A penalty counts from the stage it is recorded on.
- A climb at the finish line is scored from the stage result, not from a separate passage, so relegations and removals apply to it too **[Call]**.

### 7.7 Jerseys [Rule]

Priority is GC, points, mountains, youth. A rider leading several wears the highest; the next rider in the other classification wears that jersey. The leader is still shown as the leader.

### 7.8 Rule sets

Two are provided, *Stage race* and *One-day race*. They are copied into the edition, so later changes to a rule set never affect an existing race.

| Setting | Scope | Default | Who can change it |
|---|---|---|---|
| Finish and sprint bonuses | Edition | 10/6/4 and 3/2/1 s | Organiser |
| Points scales, climb points | Edition, by stage type or category | Below | Organiser |
| Time limit | Edition, by stage type | Below | Organiser; the jury may reinstate a rider |
| Youth date; which of points, mountains and youth are used | Edition | Below; all used | Organiser |
| Stage type, summit finish, sprints and climbs | Stage | None | Organiser |
| Protected zone | Stage | 3 km | Organiser, up to 5 km with an approval reference |
| Gap that starts a new group, bonuses off in time trials, tie-breaks, jersey priority | Product | §7 | Nobody: shown, not editable |

**Everything locks when the first stage starts.** After that, no setting can change, for any stage. The jury's decisions are the only way to treat a case differently. GC and team are always on for a stage race. A one-day race has a stage result only.

Default scales **[Call]**, all editable:

| | Values |
|---|---|
| Finish points, flat | 50, 30, 20, 18, 16, 14, 12, 10, 8, 7, 6, 5, 4, 3, 2 |
| Finish points, hilly | 30, 25, 22, 19, 17, 15, 13, 11, 9, 7, 6, 5, 4, 3, 2 |
| Finish points, mountain and time trial | 20, 17, 15, 13, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1 |
| Sprint points | 20, 17, 15, 13, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1 |
| Climbs | HC 20, 15, 12, 10, 8, 6, 4, 2 · Cat 1 10, 8, 6, 4, 2, 1 · Cat 2 5, 3, 2, 1 · Cat 3 2, 1 · Cat 4 1 |
| Time limit | Flat 8%, hilly 12%, mountain 15%, time trial 30% |
| Youth | Born on or after 1 January, 25 years before the edition |

### 7.9 How rules can change

Flexible rules are **[Decided]**; this shape is a **[Call]**, simplified after review.

- **A different number is a setting.** Bonuses, scales, percentages and the protected zone live in the edition or the stage (§7.8).
- **Different logic is a code change.** Each rule is one small function with its own tests, so a change touches one place.
- **Old results are safe without rule versions.** Bulletins are frozen, and archived editions are never recalculated. A change of logic does apply to a race that is still running when it is recalculated, so it is not released during a race.
- **No stored rule variants.** An earlier draft had them. Only one change of logic was found (solo crashes), and the jury decides that case. If two races ever need different logic at the same time, a second function and a setting to choose it are added then.
- **Known limit:** organisers cannot write their own rules. If that need is confirmed, a rule engine may be required in a later phase (ADR-005).

### 7.10 MVP race assumptions

These are **product decisions, not official rules**. They are accepted for the MVP when this document is approved. Each sits in one function, so a confirmed rule can replace it.

| Assumption | Can the organiser change it? |
|---|---|
| A solo crash near the finish gets no protected time (press reports only; the jury decides each case) | No |
| A gap of exactly 1.000 s starts a new group (sources differ) | No |
| A relegated rider goes to the back of their own group | No |
| Removing a rider never changes other riders' times | No |
| Riders with identical time-trial times share the place and its points | No |
| Individual penalties do not change team times | No |
| A climb at the finish line is scored from the stage result | No |
| Points scales, time-limit percentages and the youth date | Yes |

## 8. How it works inside

**Containers.** `db` (PostgreSQL), `api` (FastAPI; migrates and seeds on start, safe to restart), `web` (nginx serving the React app and passing `/api` on).

**Parts of the API**
- **Auth service:** a separate component that owns passwords, tokens and role checks. Sign-in returns a signed, short-lived JWT that identifies the user; it carries no role. Every staff request has its token verified and its role read from `membership` for the organisation that owns the race. Expired or invalid tokens get 401. No other component reads tokens.
- **Race set-up:** ordinary create and edit operations.
- **Recording:** the only way to write race-day events. In one transaction it locks the stage, validates the whole batch, adds the events, runs the calculator for this stage, and stores the results as a new version. Publishing also runs it for every later stage (§6.4).
- **Earlier stages as input:** a stage is calculated from its own events plus the events of earlier stages up to their last bulletin.
- **Results calculator:** pure functions from settings, start list and events to results, checks and classifications. No database, no clock.
- **Public reads:** stored versions only; never calculates.
- **Live updates:** a server-sent message goes out when a stage gets a new public version **or its public status changes** (live, provisional, under review, official). It carries no results and never mentions what is being corrected. The page then fetches the public version and status. Pages of later stages listen too, because they show the notice of an earlier one. If the stream is down, the page polls.
- **Simulator:** produces events and sends them through Recording.

**Stored data**
- `organisation`, `user`, `membership` (a user's role in one organisation; several are possible, but never organiser and jury together).
- `race`, `edition` (with its rule settings), `stage`, `checkpoint`, `team`, `rider`, `entry` (rider, team and bib in an edition). `race`, `team` and `rider` carry `organisation_id`.
- `race_event`: stage, sequence, kind, entry, payload, voided event, reason, author, time. Never updated or deleted.
- `stage_version`: stage, version, calculated results and checks.
- `bulletin`: stage, version, last event included, frozen content, changes, author, time.

**Who owns what.** Ownership from day one is **[Decided]**; the details below are a **[Call]**.
- A race, team or rider belongs to one organisation. Editions, stages, events and bulletins get their owner through the race.
- A role applies only inside its organisation. One access check, in the auth service and used by every staff endpoint and every read of a draft, compares the race's organisation with the user's membership. Another organisation's data answers "not found", so its existence is not revealed.
- Race addresses are unique per organisation.
- The public calendar shows published races from every organisation.
- A rider in two organisers' races is stored twice, because a birth date given to one organiser is not for another to see. Phase 2 rider pages need a link between such records.

**Event kinds:** `PASSAGE`, `FINISH`, `ABANDON`, `INCIDENT`, `TIME_LIMIT_DECISION`, `FINAL_KM_DECISION`, `PENALTY`, `RELEGATION`, `FINE`, `DISQUALIFICATION`, `VOID`. A `VOID` cannot itself be voided; the entry is recorded again.

**Which version the public sees.** The latest one until a stage first becomes OFFICIAL. After that, the version of the latest bulletin. Staff always see the latest.

**Two people at once [Call].** New entries need no version: the stage lock and validation are enough, so several people and the simulator can record together. A correction is refused if an entry it replaces was already voided, and a decision if its check has changed. Closing and publishing carry the version the person was looking at and are refused if the stage has moved on. Each refusal asks the person to reload.

**Roles** are held per organisation; §2.1 lists what each may do. One demo user per role in the main organisation, plus an organiser in a second one. Sign-in returns a JWT.

**API outline** (`/api/v1`, documented at `/docs`)

| Purpose | Endpoint |
|---|---|
| Sign in | `POST /auth/login` |
| Set up | `GET /races` (my races), `POST /races`, `POST /races/{id}/editions`, `PATCH /editions/{id}`, `PUT /editions/{id}/stages`, `POST /editions/{id}/start-list/preview`, `PUT /editions/{id}/start-list`, `POST /editions/{id}/ready`, `POST /editions/{id}/archive` |
| Run | `POST /stages/{id}/start`, `/cancel`, `/events`, `/corrections`, `/close`, `/publish` |
| Simulate | `POST` and `DELETE /stages/{id}/simulation` |
| Staff view | `GET /stages/{id}/console` |
| Public | `GET /editions`, `/editions/{id}` (stages, start list, jersey holders), `/stages/{id}`, `/stages/{id}/standings?version=`, `/stages/{id}/changes`, `/stages/{id}/bulletins/{version}`, `/stages/{id}/live` |

**Conventions [Call].** Every result carries `stage_id`, `version`, `status` and `official`. A read with `?version=` never changes and is sent with a long cache header. Errors: `401` no valid token, `403` a role in this organisation that may not do this, `404` for another organisation's data, `409` when the stage has moved on (§8, "Two people at once"), `422` with one error per pasted row.

## 9. Simulator and seed data

**Simulator.** Any staff member can start it on any LIVE or startable stage of their organisation, including a race they created. It plays the stage in about three minutes; *Finish now* completes it at once. It uses a fixed random seed per stage, so a run can be repeated. On a road stage it produces an early breakaway, passages, finishing groups and one abandon, plus one final-kilometres incident (where the rule applies) and one rider over the time limit, so the jury always has work. It never makes jury decisions or closes the finish. If it is stopped, or the API restarts, starting it again continues with the riders not yet recorded.

**Seed**, created through the same services as real use:

| Edition | State | Shows |
|---|---|---|
| Tour of the Taurus 2026, 7 stages, 48 riders (8 × 6) | Stages 1–4 official, 5 provisional with open checks, 6–7 scheduled | Jury work waiting; standings history |
| Stage 3 of that race | Bulletin version 2 | A correction that changed the result, explained |
| Bosphorus Classic 2026, one day | READY | Simulate at once |
| Bosphorus Classic 2025 | Archived | The end of the lifecycle |
| A race of a second organisation | DRAFT | Invisible to the first organisation and the public |

All names are fictional. After the first visit the reviewer can decide stage 5, publish it, and simulate stage 6, a summit finish.

### 9.1 The MVP is done when this works

On a clean machine, from `docker compose up`, with no other step, a reviewer can do all of this in one sitting:

1. Open the public calendar and the Tour of the Taurus without signing in.
2. As jury, try to publish stage 5: refused, with the open checks listed.
3. Answer each check with a reason, publish, and see the official bulletin and the new GC.
4. As timekeeper, simulate stage 6 while the public page updates by itself; close the finish.
5. As jury, decide and publish stage 6.
6. Correct a place in stage 4. The public still sees version 1 with a notice. Publish, and see version 2 of stages 4, 5 and 6, with the reason.
7. As organiser, create a small race, paste a start list with one wrong row, fix it and make the race public.
8. As the second organisation's organiser, fail to open the first one's draft or staff pages.

Steps 2 to 6 and 8 are also automated API tests. A feature that serves none of these steps is out of the MVP.

## 10. Screens

| Screen | Users |
|---|---|
| Calendar, edition, stage, bulletin | Public |
| Sign in (shows the demo accounts) | Staff |
| My races, with the next step for each | Organiser |
| Set-up, three steps | Organiser |
| Race desk: recording, entries and corrections | Timekeeper |
| Race desk: decisions and publishing, on the same page | Jury |

The visual direction (Barlow type, neutral colours, jersey colours reserved for jerseys) stays as in the mockups. The mockups predate this scope: their detailed live view, virtual GC and lead chart belong to phase 2.

## 11. Out of scope, and why

| Left out | Reason | When |
|---|---|---|
| Detailed live view, virtual GC, lead chart | Deliberately phase 2: it rests on trusted results | 2 |
| Rider and team pages, favourites, notifications | Fan features; standings already answer who leads | 2 |
| Media widgets | The read API covers early needs | 2 |
| Results export for the federation | The obligation is not verified yet; the bulletin can be sent by hand | 2 |
| Timing-system import | Needs a real vendor's format; pasted lists cover small races | 2 |
| Team time trials | A separate timing rule for a rare stage type | 2 |
| Three-second rule for bunch sprints | Its official text could not be read, and it treats breakaways differently; a half-right version would repeat the Tour of Britain error | 2 |
| Copying last year's edition | Has value only from an organiser's second year | 2 |
| Rider substitutions after the lock | Small races can correct the list until the first start | 2 |
| Corrections after archiving (for example doping cases) | Decided months later by other bodies, not on race day | 2 |
| Stopping or shortening a stage already under way | Rare, and each case needs its own jury ruling | 2 |
| PDF files and emailing bulletins | The browser prints the page to PDF, and a link can be shared; email needs an external service | 2 |
| User management | Demo accounts are enough to prove the roles | 2 |
| Rule engine for organiser-written rules | No evidence yet that organisers need it. It also needs safeguards, because a wrong custom rule produces a wrong official result | Later, if the need is confirmed |
| Identity provider: Auth0, Keycloak | Auth0 needs an external account, which the brief rules out. Keycloak can be self-hosted, but is a heavy extra service for a few demo users. The auth service is a separate component, so either can replace its sign-in | First production release |
| GPS tracking, team staff tools | Need hardware and a data feed; designed, not built | 3 |
| Organiser sign-up, switching organisations, billing, database-level isolation | No second customer yet. Data ownership itself is in the MVP, because splitting shared data later is costly | 3 |
| Registration, payments, ticketing | Established products exist; not part of trusted results | Not planned |
| Translations, native apps | Do not test the idea; a responsive English site does | Later |

## 12. Product lifecycle

| Phase | Goal | Move on when |
|---|---|---|
| **1. Run the race** | Results officials trust | An organiser completes a real edition without a parallel spreadsheet |
| **2. Follow the race** | Fans choose to follow here | Public traffic returns from stage to stage |
| **3. Feel the race** | The stage as it unfolds | |

A rule engine for organiser-written rules is not tied to a phase. It can be added after the MVP, once organisers confirm the need (§7.9).

**What we would measure in a pilot**, all available from event times: minutes from the last finisher to the official result; official results later corrected; jury actions per stage. From the organiser: whether a spreadsheet was still needed. The organiser's current method runs alongside, so its times on the same day are the baseline.

**Not a measure, but a condition that must always hold:** no stage is published with an open check. The system enforces it and a test proves it, so it says nothing about the product's value.

**First pilot (proposal).** One small stage race, with the product running next to the organiser's current method, so a failure cannot harm the race. Before it, 3–5 organiser interviews on three questions:
1. How did your last results get from the finish line to official, and where did it go wrong?
2. Who does that work today, with what tools, and what does it cost you?
3. What would have to be true for you to run your next race without your current tools?

**Continue** if results became official sooner than with the current method, and the organiser **signs a paid order** for the next edition, on the product alone. Saying they would pay is not enough. **Change direction** if wrong or late results are not a problem they would pay to solve: that would break the main assumption of this design.

**Business assumption, untested.** The organiser pays per edition. Small races are cost-sensitive: UK road races fell from 190 in 2022 to 160 in 2025, with entry fees around £30. The product must therefore need no hardware and almost no training.

## 13. Evidence and its limits

- The rules come from a [national federation's summary of the UCI regulations](https://cycling.org.tw/wp-content/uploads/2020/09/UCI-Road-Regulations-summary-25-0118.pdf), with changes marked up to 2025, and from press reports. The official text was not available.
- Sources differ on a gap of exactly one second. We start a new group at one second or more.
- Relegation, the youth date, points scales and time-limit percentages are set by race regulations or common practice, not confirmed in the source. All but relegation are editable.
- Incidents: [O Gran Camiño](https://www.domestiquecycling.com/en/news/leader-switch-drama-at-o-gran-camino-as-pinarello-handed-yellow-after-review/), [Tour of Britain](https://www.cyclingnews.com/news/ben-perry-takes-tour-of-britain-lead-as-commissaires-change-stage-3-result), [Tour de France](https://www.cyclingnews.com/news/tour-de-france-officials-make-late-revisions-to-stage-2-results), [Tour of Denmark](https://www.domestiquecycling.com/en/news/transponder-data-caused-confusion-at-tour-of-denmark-finish-we-acted-one-second-too-quickly/).
- Market: [RaceResult](https://www.raceresult.com/en/support/kb?id=22467), [StageRaceGC](https://www.sites.google.com/site/crossmgrsoftware/project-updates/stageracegcsupportforsprintpointsandkom), [UK race numbers](https://www.cyclingweekly.com/racing/if-you-dont-nurture-it-it-will-just-die-is-grassroots-racing-really-on-its-knees-in-the-uk).
- Final-kilometres change: [Cyclingnews](https://cyclingnews.com/news/the-3km-rule-will-no-longer-apply-to-riders-crashing-solo).

## 14. Testing

- **Results calculator:** a named test for every rule in §7, including a chain of small gaps, exactly one second, each tie-break in turn, relegation, a solo crash, a correction to an early stage, a disqualified rider with later entries, a removed group leader, a tied time trial, a summit finish, and a decision whose facts changed.
- **General properties:** the leader's gap is zero, gaps never shrink down the GC, and the order in which events were entered does not change the result.
- **API against a real database:** set-up to archive in one run; publishing refused with open checks; a two-place swap; a stale version refused; the public never sees an unfinished correction, on that stage or a later one; a correction that leaves a later official stage needing a decision; each role's limits; one user refused as both organiser and jury; missing, expired and tampered tokens refused; a removed role stops working at once; an open page is told when a correction starts and when it is published, without its content; one organisation can neither read another's drafts nor change its races, riders or results.
- **Interface:** one browser test of the main path.
- **Clean start:** fresh clone, `docker compose up`, all seeded pages load.

## 15. If time runs short

Cut in this order, and move each item to §11 with the reason "time": the change summary inside the bulletin (the changes list remains), the jersey-wearing rule, editing scales in the set-up form (the values remain visible), the browser test. Never cut: the race rules, provisional and official states, corrections with reasons, set-up, the simulator.

## 16. Left to the builder

Module layout, libraries, table details, exact wording, page layout within the visual direction, token storage, simulator internals, and the fictional names.
