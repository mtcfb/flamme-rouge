from app.calculator.stage_result import order_itt, order_road
from tests.calculator.helpers import fin, road_finishes


def _flat_example() -> list:  # spec §7.0, bibs as entry ids
    return road_finishes(
        (11, "4:12:07.310"),
        (24, "4:12:07.450"),
        (3, "4:12:07.470"),
        (15, "4:12:08.350"),
        (42, "4:12:09.480"),
    )


def test_road_result_places_and_group_times() -> None:
    rows = order_road(_flat_example(), relegated=set(), removed=set())
    assert [r.entry_id for r in rows] == [11, 24, 3, 15, 42]
    assert [r.official_place for r in rows] == [1, 2, 3, 4, 5]
    assert [r.official_time_ms for r in rows] == [15_127_000] * 4 + [15_129_000]
    assert [r.group for r in rows] == [1, 1, 1, 1, 2]


def test_photo_finish_correction_swaps_places_not_times() -> None:
    swapped = road_finishes(
        (11, "4:12:07.310"),
        (3, "4:12:07.450"),
        (24, "4:12:07.470"),
        (15, "4:12:08.350"),
        (42, "4:12:09.480"),
    )
    rows = {r.entry_id: r for r in order_road(swapped, set(), set())}
    assert rows[3].official_place == 2 and rows[24].official_place == 3
    assert rows[3].official_time_ms == rows[24].official_time_ms == 15_127_000


def test_relegated_rider_goes_last_in_own_group_and_keeps_group_time() -> None:
    rows = order_road(_flat_example(), relegated={24}, removed=set())
    assert [r.entry_id for r in rows] == [11, 3, 15, 24, 42]
    assert [r.official_place for r in rows] == [1, 2, 3, 4, 5]
    assert next(r for r in rows if r.entry_id == 24).official_time_ms == 15_127_000


def test_two_relegated_riders_keep_their_original_order() -> None:
    rows = order_road(_flat_example(), relegated={11, 24}, removed=set())
    assert [r.entry_id for r in rows] == [3, 15, 11, 24, 42]


def test_removed_rider_keeps_others_times_and_places_close_up() -> None:
    # the winner is disqualified: the group still exists, nobody else's time moves
    rows = order_road(_flat_example(), relegated=set(), removed={11})
    by_id = {r.entry_id: r for r in rows}
    assert by_id[11].official_place is None
    assert [by_id[e].official_place for e in (24, 3, 15, 42)] == [1, 2, 3, 4]
    assert by_id[24].official_time_ms == 15_127_000


def test_removing_a_group_leader_does_not_move_the_group() -> None:
    rows = order_road(_flat_example(), relegated=set(), removed={42})
    assert [r.group for r in rows] == [1, 1, 1, 1, 2]


def test_itt_keeps_own_time_and_shares_place_on_tie() -> None:
    rows = order_itt([fin(1, 600_123), fin(2, 600_123), fin(3, 601_000)], removed=set())
    assert [r.official_place for r in rows] == [1, 1, 3]
    assert rows[0].official_time_ms == 600_123
    assert all(r.group is None for r in rows)


def test_itt_orders_by_time_whatever_the_entry_order() -> None:
    rows = order_itt([fin(1, 700_000), fin(2, 650_500), fin(3, 690_000)], removed=set())
    assert [r.entry_id for r in rows] == [2, 3, 1]


def test_itt_removed_rider_closes_up() -> None:
    rows = order_itt([fin(1, 600_000), fin(2, 610_000), fin(3, 620_000)], removed={1})
    assert [r.official_place for r in rows] == [None, 1, 2]
