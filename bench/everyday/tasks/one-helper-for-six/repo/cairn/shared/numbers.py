"""Lengths, times and counts as people read them."""


def kilometres(value):
    """12.4 km, and 12 km for a whole number."""
    return f"{value:.1f}".replace(".0", "") + " km"


def duration(minutes):
    """3 h 20 min. Leaves out the part that is nothing."""
    hours, rest = divmod(minutes, 60)
    parts = ([f"{hours} h"] if hours else []) + ([f"{rest} min"] if rest or not hours else [])
    return " ".join(parts)


def plural(count, word):
    """1 walk, 2 walks"""
    return f"{count} {word}" if count == 1 else f"{count} {word}s"
