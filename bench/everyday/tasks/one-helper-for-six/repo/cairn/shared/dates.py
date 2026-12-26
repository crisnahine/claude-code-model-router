"""Days as people and programs read them."""


def long_date(day):
    """7 March 2026"""
    return f"{day.day} {day:%B %Y}"


def stamp(day):
    """The first second of a day, 2026-03-07T00:00:00Z, as the feed and the sitemap want it."""
    return f"{day:%Y-%m-%d}T00:00:00Z"
