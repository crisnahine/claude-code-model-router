"""How long to wait after the archive was busy."""

LONGEST = 8.0


def pause(times):
    """1, 2, 4, 8 seconds after the archive was busy so many times in a row, and 8 from then on."""
    return LONGEST if times > 3 else 2.0 ** (times - 1)
