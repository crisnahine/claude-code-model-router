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
    """For the pages that only ask for closed days. `announced` means nothing any more in a joined closure."""
    reasons = earlier.reason.split(" / ")
    if later.reason not in reasons:
        reasons.append(later.reason)
    return earlier._replace(last=max(earlier.last, later.last), reason=" / ".join(reasons))


class Closures:
    """The closures of one building, those of the whole school included."""

    def __init__(self, rows, building):
        own = [row for row in rows if row.building in (building, BOTH)]
        self._by_announcement = sorted(own, key=lambda row: row.announced)
        self._runs = ranges.joined(own, _join)

    def on(self, day):
        """The closure that counts on this day, which is the first that was announced of those that cover it, or None. A
        run can't say it: it is made of closures that were announced on different days."""
        return next((row for row in self._by_announcement if row.first <= day <= row.last), None)

    def runs(self, since):
        """The runs of closed days that aren't over before `since`."""
        return [run for run in self._runs if run.last >= since]

    def open_days(self, first, last):
        """The runs of open days from `first` to `last`, as pairs of days."""
        return ranges.between(self._runs, first, last)
