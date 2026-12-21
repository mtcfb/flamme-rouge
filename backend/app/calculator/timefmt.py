"""Race times: entered as ``h:mm:ss`` with up to three decimals, stored as integer ms."""

import re

_TIME = re.compile(r"^(\d+):([0-5]\d):([0-5]\d)(?:\.(\d{1,3}))?$")


def parse_time(text: str) -> int:
    """Parse an elapsed race time such as ``4:12:07.310`` into milliseconds."""
    match = _TIME.match(text.strip())
    if not match:
        raise ValueError(f"not a race time (h:mm:ss with up to three decimals): {text!r}")
    hours, minutes, seconds, fraction = match.groups()
    ms = int((fraction or "0").ljust(3, "0"))
    return ((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + ms


def format_time(ms: int, decimals: bool = False) -> str:
    """Format milliseconds as ``h:mm:ss``; with ``decimals`` add ``.fff`` when not whole."""
    seconds, rest = divmod(ms, 1000)
    hours, seconds = divmod(seconds, 3600)
    minutes, seconds = divmod(seconds, 60)
    text = f"{hours}:{minutes:02d}:{seconds:02d}"
    if decimals and rest:
        text += f".{rest:03d}"
    return text
