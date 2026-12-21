"""Demo data, built through the same services the API uses (spec §9).

``python -m app.seed.seed`` fills an empty database and does nothing when the demo organisation is
already there. Every account's password is ``demo1234``: demo only, and shown on the sign-in page.

- Taurus Cycling runs the Tour of the Taurus 2026, in the middle of the race:
  - stages 1–4 are official, stage 3 with a second bulletin after a correction;
  - stage 5 is closed and waits for the jury, with open checks;
  - stages 6–7 are scheduled.
- Taurus Cycling also runs the Bosphorus Classic: the 2025 edition is complete and archived, and
  the 2026 edition is ready.
- Anatolia Racing, a second organisation, has a race in draft that Taurus staff cannot see.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.memberships import add_membership, create_user
from app.db.models import Edition, Organisation, Race, Stage, User
from app.seed.names import start_list
from app.services import publishing, recording, setup, versions
from app.services.recording import NewEvent
from app.services.setup import CheckpointSpec, StageSpec
from app.simulator import runner
from app.simulator.generator import clock

log = logging.getLogger(__name__)

PASSWORD = "demo1234"
DEMO_ORG = "taurus-cycling"
ACCOUNTS = {
    "taurus-cycling": (
        ("organiser@taurus.test", "Defne Aydın", "ORGANISER"),
        ("timekeeper@taurus.test", "Mert Kaya", "TIMEKEEPER"),
        ("jury@taurus.test", "Elif Demir", "JURY"),
    ),
    "anatolia-racing": (("organiser@anatolia.test", "Can Yıldız", "ORGANISER"),),
}
ORGANISATIONS = {"taurus-cycling": "Taurus Cycling", "anatolia-racing": "Anatolia Racing"}


def _cp(kind: str, name: str, km: float, category: str | None = None) -> CheckpointSpec:
    return CheckpointSpec(kind, name, Decimal(str(km)), category, bonus=kind == "SPRINT")


def taurus_stages(first_day: date) -> list[StageSpec]:
    rows: list[tuple[str, str, str, float, bool, list[CheckpointSpec]]] = [
        ("Antalya", "Alanya", "FLAT", 168.4, False, [_cp("SPRINT", "Manavgat", 82)]),
        (
            "Alanya",
            "Anamur",
            "HILLY",
            142.0,
            False,
            [_cp("CLIMB", "Gazipaşa Pass", 58, "3"), _cp("SPRINT", "Bozyazı", 118)],
        ),
        ("Anamur", "Silifke", "FLAT", 151.5, False, [_cp("SPRINT", "Aydıncık", 74)]),
        ("Mersin", "Mersin", "ITT", 24.6, False, []),
        (
            "Tarsus",
            "Pozantı",
            "MOUNTAIN",
            136.2,
            False,
            [_cp("CLIMB", "Gülek Pass", 61, "2"), _cp("CLIMB", "Çamlıyayla", 104, "1")],
        ),
        (
            "Niğde",
            "Demirkazık",
            "MOUNTAIN",
            118.7,
            True,
            [_cp("SPRINT", "Çamardı", 70), _cp("CLIMB", "Demirkazık", 118.7, "HC")],
        ),
        ("Adana", "Adana", "FLAT", 128.0, False, [_cp("SPRINT", "Ceyhan", 64)]),
    ]
    return [
        StageSpec(
            number=i,
            date=first_day + timedelta(days=i - 1),
            start_place=start,
            finish_place=finish,
            stage_type=kind,
            distance_km=Decimal(str(km)),
            summit_finish=summit,
            checkpoints=tuple(checkpoints),
        )
        for i, (start, finish, kind, km, summit, checkpoints) in enumerate(rows, start=1)
    ]


def classic_stage(day: date) -> list[StageSpec]:
    return [
        StageSpec(
            number=1,
            date=day,
            start_place="Kadıköy",
            finish_place="Sarıyer",
            stage_type="HILLY",
            distance_km=Decimal("182.5"),
            protected_km=Decimal(5),
            protected_approval_ref="UCI-2025-0412",
            checkpoints=(
                _cp("CLIMB", "Çamlıca Hill", 28, "3"),
                _cp("SPRINT", "Beykoz", 96),
                _cp("CLIMB", "Kilyos Wall", 161, "2"),
            ),
        )
    ]


def _people(session: Session) -> dict[str, User]:
    users: dict[str, User] = {}
    for slug, accounts in ACCOUNTS.items():
        organisation = Organisation(name=ORGANISATIONS[slug], slug=slug)
        session.add(organisation)
        session.flush()
        for email, name, role in accounts:
            user = create_user(session, email, PASSWORD, name)
            add_membership(session, user.id, organisation.id, role)
            users[email] = user
    session.commit()
    return users


def _edition(
    session: Session, race: Race, year: int, stages: list[StageSpec], text: str | None
) -> Edition:
    edition = setup.create_edition(session, race, year)
    setup.replace_stages(session, edition, stages)
    if text is not None:
        setup.replace_start_list(session, edition, text)
        setup.mark_ready(session, edition)
    session.commit()
    return edition


def answer_checks(session: Session, stage_id: int, jury: User, confirm_all: bool = False) -> None:
    """The jury answers every open check, each with a reason."""
    version = versions.latest_version(session, stage_id)
    assert version is not None
    stage = session.get_one(Stage, stage_id)
    bib_of = {e: b for b, e in recording.bib_map(session, stage).items()}
    rows = {r["entry_id"]: r for r in version.content["rows"]}
    decisions: list[tuple[NewEvent, str]] = []
    for i, check in enumerate(versions.open_checks(version)):
        bibs = [bib_of[e] for e in check["entry_ids"]]
        if check["kind"] == "TIME_LIMIT":
            confirm = confirm_all or i % 2 == 0
            answer = "CONFIRM" if confirm else "REINSTATE"
            why = (
                "Outside the time limit; no exceptional circumstances reported."
                if confirm
                else "Reinstated: held up by a level crossing closed for a train (km 96)."
            )
            data: dict[str, Any] = {"check_key": check["key"], "answer": answer}
            decisions.append((NewEvent("TIME_LIMIT_DECISION", (bibs[0],), data), why))
        elif check["kind"] == "FINAL_KM":
            places = [rows[e]["raw_place"] for e in check["entry_ids"] if rows.get(e)]
            ahead = min(places) - 1 if places else 1
            leader = next((r for r in rows.values() if r["raw_place"] == ahead), None)
            data = {"check_key": check["key"], "answer": "DISMISS"}
            why = "Crash in the final kilometres, caused by the rider's own error: no protection."
            if leader is not None and len(check["entry_ids"]) > 1:
                data = {
                    "check_key": check["key"],
                    "answer": "GROUP_TIME",
                    "group_of_bib": bib_of[leader["entry_id"]],
                }
                why = "Mass crash inside the protected zone: the riders get their group's time."
            decisions.append((NewEvent("FINAL_KM_DECISION", tuple(bibs), data), why))
    for event, why in decisions:
        recording.record(session, stage_id, jury, [event], reason=why)


def close_and_publish(session: Session, stage_id: int, desk: User, jury: User) -> None:
    latest = versions.latest_version(session, stage_id)
    assert latest is not None
    recording.close(session, stage_id, desk, latest.version)
    answer_checks(session, stage_id, jury)
    latest = versions.latest_version(session, stage_id)
    assert latest is not None
    publishing.publish(session, stage_id, jury, latest.version)


def swap_places_2_and_3(session: Session, stage_id: int, jury: User) -> None:
    """The photo finish, read again: places 2 and 3 were the wrong way round."""
    stage = session.get_one(Stage, stage_id)
    bib_of = {e: b for b, e in recording.bib_map(session, stage).items()}
    rows = versions.effective(versions.event_rows(session, stage_id))
    finishes = {r.payload["place"]: r for r in rows if r.kind == "FINISH"}
    second, third = finishes[2], finishes[3]
    recording.correct(
        session,
        stage_id,
        jury,
        [second.seq, third.seq],
        [
            NewEvent(
                "FINISH",
                (bib_of[third.entry_ids[0]],),
                {"place": 2, "time": clock(second.payload["time_ms"])},
            ),
            NewEvent(
                "FINISH",
                (bib_of[second.entry_ids[0]],),
                {"place": 3, "time": clock(third.payload["time_ms"])},
            ),
        ],
        reason="Photo finish read again: places 2 and 3 were swapped.",
    )


def _run_stage(session: Session, stage_id: int, desk: User, jury: User) -> None:
    runner.finish_now(session, stage_id, desk)
    close_and_publish(session, stage_id, desk, jury)


def seed(session: Session, today: date | None = None) -> bool:
    """Fills the database once. False when the demo is already there."""
    if session.scalar(select(Organisation.id).where(Organisation.slug == DEMO_ORG)):
        return False
    today = today or date.today()
    users = _people(session)
    taurus = session.scalar(select(Organisation).where(Organisation.slug == DEMO_ORG))
    anatolia = session.scalar(select(Organisation).where(Organisation.slug == "anatolia-racing"))
    assert taurus is not None and anatolia is not None
    desk, jury = users["timekeeper@taurus.test"], users["jury@taurus.test"]

    # Tour of the Taurus: stage 6 is today.
    tour = setup.create_race(session, taurus.id, "Tour of the Taurus", "TUR", "STAGE_RACE")
    edition = _edition(
        session, tour, today.year, taurus_stages(today - timedelta(days=5)), start_list()
    )
    stages = versions.stages_of(session, edition.id)
    for stage in stages[:4]:
        _run_stage(session, stage.id, desk, jury)
        if stage.number == 3:
            swap_places_2_and_3(session, stage.id, jury)
            latest = versions.latest_version(session, stage.id)
            assert latest is not None
            publishing.publish(session, stage.id, jury, latest.version)
    fifth = stages[4]
    runner.finish_now(session, fifth.id, desk)
    latest = versions.latest_version(session, fifth.id)
    assert latest is not None
    recording.close(session, fifth.id, desk, latest.version)

    # Bosphorus Classic: last year complete and archived, this year ready.
    classic = setup.create_race(session, taurus.id, "Bosphorus Classic", "TUR", "ONE_DAY")
    last_year = _edition(
        session,
        classic,
        today.year - 1,
        classic_stage(date(today.year - 1, 10, 12)),
        start_list(first_bib=101),
    )
    [stage] = versions.stages_of(session, last_year.id)
    _run_stage(session, stage.id, desk, jury)
    setup.archive(session, last_year)
    session.commit()
    _edition(
        session,
        classic,
        today.year,
        classic_stage(today + timedelta(days=6)),
        start_list(first_bib=101),
    )

    # A second organisation: its draft is invisible to Taurus staff and to the public.
    cappadocia = setup.create_race(session, anatolia.id, "Cappadocia Grand Prix", "TUR", "ONE_DAY")
    _edition(
        session,
        cappadocia,
        today.year + 1,
        [
            StageSpec(
                number=1,
                date=date(today.year + 1, 5, 3),
                start_place="Nevşehir",
                finish_place="Ürgüp",
                stage_type="HILLY",
                distance_km=Decimal("158.0"),
            )
        ],
        None,
    )
    session.commit()
    return True


def main() -> None:
    from app.db.session import session_factory

    logging.basicConfig(level=logging.INFO)
    with session_factory()() as session:
        if seed(session):
            log.info("demo data created; every demo password is %s", PASSWORD)
        else:
            log.info("demo data already there; nothing to do")


if __name__ == "__main__":
    main()
