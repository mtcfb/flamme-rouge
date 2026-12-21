import pytest

from app.calculator.timefmt import format_time, parse_time


def test_parse_time_accepts_hours_and_three_decimals() -> None:
    assert parse_time("4:12:07.310") == 15_127_310
    assert parse_time("4:12:07.31") == 15_127_310
    assert parse_time(" 0:00:01 ") == 1_000


def test_parse_time_tolerates_surrounding_whitespace_and_crlf() -> None:
    assert parse_time("\t4:12:07\r\n") == 15_127_000


@pytest.mark.parametrize(
    "bad", ["4:12:07,31", "12:07", "4:60:00", "4:12:60", "", "a:bc:de", "4:12:07.1234", "-0:00:01"]
)
def test_parse_time_rejects(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_time(bad)


def test_format_time_cuts_to_seconds() -> None:
    assert format_time(15_127_999) == "4:12:07"


def test_format_time_with_decimals() -> None:
    assert format_time(15_127_310, decimals=True) == "4:12:07.310"
    assert format_time(15_127_000, decimals=True) == "4:12:07"
