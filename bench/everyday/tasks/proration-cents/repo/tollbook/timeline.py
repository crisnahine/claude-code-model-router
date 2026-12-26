"""What stands on each day of an account: the plan, the seats, the coupon and the add-ons."""
import datetime as dt
from bisect import bisect_right
from dataclasses import dataclass, replace
from typing import FrozenSet, List, Optional, Tuple

from tollbook.catalog import Catalog
from tollbook.journal import Account, Entry
from tollbook.periods import ONE_DAY, Period


@dataclass(frozen=True)
class Standing:
    """What an account has at the end of a day. `plan` is None before the start and after a cancellation."""
    plan: Optional[str] = None
    seats: int = 0
    percent: int = 0
    addons: FrozenSet[str] = frozenset()

    @property
    def active(self) -> bool:
        return self.plan is not None

    def sold(self) -> Tuple[Optional[str], int]:
        """What a change changes. A coupon or an add-on is never adjusted within a period."""
        return self.plan, self.seats


@dataclass(frozen=True)
class Change:
    """From the start of `day`, `after` counts instead of `before`."""
    day: dt.date
    before: Standing
    after: Standing


def _after(standing: Standing, entry: Entry, catalog: Catalog) -> Standing:
    data = entry.data
    if entry.type in ("start", "change"):
        return replace(standing, plan=data["plan"], seats=catalog.billed_seats(data["plan"], data["seats"]))
    if entry.type == "coupon":
        return replace(standing, percent=data["percent"])
    if entry.type == "coupon_end":
        return replace(standing, percent=0)
    if entry.type == "addon":
        return replace(standing, addons=standing.addons | {data["addon"]})
    if entry.type == "addon_end":
        return replace(standing, addons=standing.addons - {data["addon"]})
    return Standing()


class Timeline:
    def __init__(self, account: Account, catalog: Catalog) -> None:
        by_day, standing = {}, Standing()
        for entry in account.entries:
            standing = _after(standing, entry, catalog)
            # The day of a cancellation is still the customer's (rule 3.3).
            by_day[entry.day + ONE_DAY if entry.type == "cancel" else entry.day] = standing
        self._days = sorted(by_day)
        self._standings = [by_day[d] for d in self._days]

    def on(self, day: dt.date) -> Standing:
        """What stands at the end of `day`."""
        at = bisect_right(self._days, day)
        return self._standings[at - 1] if at else Standing()

    def changes(self, period: Period) -> List[Change]:
        """The changes to adjust for in `period`: those that count from a later day than its first (rule 4.2)."""
        found = []
        for day in self._days:
            if day in period and day != period.first:
                change = Change(day, self.on(day - ONE_DAY), self.on(day))
                if change.before.sold() != change.after.sold():
                    found.append(change)
        return found
