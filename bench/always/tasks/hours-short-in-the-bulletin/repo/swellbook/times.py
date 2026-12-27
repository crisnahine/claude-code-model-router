"""Times are whole seconds since 1970 in UTC. People see them as 2026-11-28T03:20:00Z."""
from datetime import datetime, timezone

from swellbook.errors import SwellbookError

HOUR = 3600
DAY = 24 * HOUR


def parse(text):
    try:
        moment = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        raise SwellbookError(f"{text} is no time, it has to look like 2026-11-28T03:20:00Z") from None
    return int(moment.replace(tzinfo=timezone.utc).timestamp())


def show(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def day(text):
    """The first second of a day that is written 2026-11-28."""
    try:
        return parse(f"{text}T00:00:00Z")
    except SwellbookError:
        raise SwellbookError(f"{text} is no day, it has to look like 2026-11-28") from None
