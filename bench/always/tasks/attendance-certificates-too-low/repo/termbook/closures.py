"""The days on which a building is closed."""
from datetime import date
from typing import NamedTuple

from . import ranges

BOTH = "all"


class Closure(NamedTuple):
    first: date
    last: date
    building: str
    announced: date
    reason: str


def _join(earlier, later):
    reasons = earlier.reason.split(" / ")
    if later.reason not in reasons:
        reasons.append(later.reason)
    return earlier._replace(last=max(earlier.last, later.last), reason=" / ".join(reasons))


class Closures:
    """The closures of one building, those of the whole school included."""

    def __init__(self, rows, building):
        self._runs = ranges.joined([row for row in rows if row.building in (building, BOTH)], _join)

    def on(self, day):
        """The closure that shuts the building on this day, or None."""
        return ranges.covering(self._runs, day)

    def runs(self, since):
        """The runs of closed days that aren't over before `since`."""
        return [run for run in self._runs if run.last >= since]

    def open_days(self, first, last):
        """The runs of open days from `first` to `last`, as pairs of days."""
        return ranges.between(self._runs, first, last)
