from app.calculator.groups import form_groups, group_times_ms
from app.calculator.timefmt import parse_time


def test_groups_from_gaps_not_places() -> None:
    # spec §7.0: bib 15 is 1.04 s behind the winner but 0.88 s behind the rider ahead
    times = [
        parse_time(t)
        for t in ["4:12:07.310", "4:12:07.450", "4:12:07.470", "4:12:08.350", "4:12:09.480"]
    ]
    groups = form_groups(times)
    assert groups == [1, 1, 1, 1, 2]
    assert group_times_ms(times, groups) == [15_127_000] * 4 + [15_129_000]


def test_chain_of_small_gaps_is_one_group() -> None:
    times = [0, 900, 1800, 2700, 3600]
    assert form_groups(times) == [1, 1, 1, 1, 1]


def test_exactly_one_second_starts_a_new_group() -> None:
    assert form_groups([0, 1000]) == [1, 2]
    assert form_groups([0, 999]) == [1, 1]


def test_group_time_is_first_riders_time_cut_to_whole_seconds() -> None:
    times = [5_999, 6_500]
    assert group_times_ms(times, form_groups(times)) == [5_000, 5_000]


def test_empty_finish() -> None:
    assert form_groups([]) == []
    assert group_times_ms([], []) == []
