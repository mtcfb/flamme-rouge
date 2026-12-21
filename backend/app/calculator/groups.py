"""Groups on road stages (spec §7.1): a gap of 1 s or more to the rider ahead starts a group."""

from collections.abc import Sequence

NEW_GROUP_GAP_MS = 1000  # MVP assumption: exactly 1.000 s starts a new group (spec §7.10)


def form_groups(finish_times_ms: Sequence[int]) -> list[int]:
    """Group number (from 1) for each rider, given times in finishing-place order."""
    groups: list[int] = []
    for i, time in enumerate(finish_times_ms):
        if i == 0:
            groups.append(1)
        elif time - finish_times_ms[i - 1] >= NEW_GROUP_GAP_MS:
            groups.append(groups[-1] + 1)
        else:
            groups.append(groups[-1])
    return groups


def group_times_ms(finish_times_ms: Sequence[int], groups: Sequence[int]) -> list[int]:
    """Each rider gets the time of the first rider of their group, cut to whole seconds."""
    first: dict[int, int] = {}
    for time, group in zip(finish_times_ms, groups, strict=True):
        first.setdefault(group, time - time % 1000)
    return [first[group] for group in groups]
