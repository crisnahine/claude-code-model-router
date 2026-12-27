"""How long to wait after the archive was busy."""

LONGEST = 8.0


def pauses():
    """1, 2, 4, 8 seconds, and 8 from then on."""
    pause = 1.0
    while True:
        yield pause
        pause = min(pause * 2, LONGEST)
