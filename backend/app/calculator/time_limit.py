"""Time limit (spec §7.3): the winner's time plus a percentage set per stage type."""


def limit_ms(winner_time_ms: int, pct: int) -> int:
    """The limit in ms. Integer arithmetic so the same input always gives the same limit."""
    return winner_time_ms * (100 + pct) // 100
