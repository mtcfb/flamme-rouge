"""Pasting a start list: one rider per line, ``bib, rider, nationality, birth date, team``.

Fields are separated by tabs (pasted from a spreadsheet) or commas. Windows line ends, blank
lines, surrounding spaces and a header line are tolerated. Every wrong line is reported with
its line number, and nothing is saved while any line is wrong.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

_NATIONALITY = re.compile(r"^[A-Za-z]{3}$")


@dataclass(frozen=True)
class ParsedRow:
    row: int
    bib: int | None
    name: str
    nationality: str
    birth_date: date | None
    team: str
    error: str | None = None


def key(text: str) -> str:
    """How names are matched: case and surrounding spaces do not matter."""
    return " ".join(text.split()).casefold()


def _fields(line: str) -> list[str]:
    parts = line.split("\t") if "\t" in line else line.split(",")
    return [p.strip() for p in parts]


def _row(number: int, line: str) -> ParsedRow:
    fields = _fields(line)
    if len(fields) != 5 or not all(fields):
        return ParsedRow(
            number,
            None,
            line.strip(),
            "",
            None,
            "",
            "expected 5 fields: bib, rider, nationality, birth date (YYYY-MM-DD), team",
        )
    bib_text, name, nationality, born_text, team = fields
    errors = []
    bib = int(bib_text) if bib_text.isdigit() and int(bib_text) > 0 else None
    if bib is None:
        errors.append(f"bib must be a positive whole number, not {bib_text!r}")
    if not _NATIONALITY.match(nationality):
        errors.append(f"nationality must be a 3-letter code, not {nationality!r}")
    try:
        born: date | None = date.fromisoformat(born_text)
    except ValueError:
        born = None
        errors.append(f"birth date must be YYYY-MM-DD, not {born_text!r}")
    return ParsedRow(
        number,
        bib,
        " ".join(name.split()),
        nationality.upper(),
        born,
        " ".join(team.split()),
        "; ".join(errors) or None,
    )


def parse(text: str) -> list[ParsedRow]:
    rows: list[ParsedRow] = []
    seen_bibs: dict[int, int] = {}
    seen_riders: dict[tuple[str, date], int] = {}
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        if not rows and _fields(line)[0].casefold() == "bib":
            continue  # a header line
        row = _row(number, line)
        bib, born = row.bib, row.birth_date
        if row.error is None and bib is not None and born is not None:
            rider = (key(row.name), born)
            if bib in seen_bibs:
                row = _with_error(row, f"bib {bib} is already used on line {seen_bibs[bib]}")
            elif rider in seen_riders:
                row = _with_error(row, f"this rider is already on line {seen_riders[rider]}")
            else:
                seen_bibs[bib] = number
                seen_riders[rider] = number
        rows.append(row)
    return rows


def _with_error(row: ParsedRow, error: str) -> ParsedRow:
    return ParsedRow(row.row, row.bib, row.name, row.nationality, row.birth_date, row.team, error)
