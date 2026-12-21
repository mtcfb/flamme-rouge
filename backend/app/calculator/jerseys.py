"""Jerseys (spec §7.7): one jersey per rider, in the order GC, points, mountains, youth."""

from collections.abc import Mapping, Sequence

from app.calculator.types import Standing

PRIORITY = ("GC", "POINTS", "MOUNTAINS", "YOUTH")


def assign(classifications: Mapping[str, Sequence[Standing]]) -> dict[str, int]:
    """Each jersey goes to the highest-ranked rider in its classification who is not
    already wearing a higher one. Classifications not in use are simply left out."""
    worn: set[int] = set()
    jerseys: dict[str, int] = {}
    for name in PRIORITY:
        for standing in classifications.get(name, ()):
            if standing.subject_id not in worn:
                jerseys[name] = standing.subject_id
                worn.add(standing.subject_id)
                break
    return jerseys
