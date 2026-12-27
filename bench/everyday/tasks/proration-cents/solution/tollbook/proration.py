"""The lines that settle a change within a period: a credit for what was paid, a charge for what came instead."""
import datetime as dt
from typing import Any, Dict, List

from tollbook.catalog import Catalog
from tollbook.journal import Account
from tollbook.money import divide
from tollbook.periods import Period
from tollbook.timeline import Change, Standing, Timeline


def _line(kind: str, standing: Standing, percent: int, day: dt.date, period: Period, account: Account,
          catalog: Catalog) -> Dict[str, Any]:
    price = catalog.price(standing.plan, account.currency, account.interval)
    if kind == "credit":
        price = -price
    days = period.days_from(day)
    amount = divide(price * standing.seats * (100 - percent) * days, 100 * period.length)
    return {
        "kind": kind,
        "item": standing.plan,
        "quantity": standing.seats,
        "from": day.isoformat(),
        "to": period.last.isoformat(),
        "days": days,
        "amount": amount,
        "tax_class": catalog.tax_class(standing.plan),
    }


def settle(change: Change, percent: int, period: Period, account: Account, catalog: Catalog) -> List[Dict[str, Any]]:
    """The one or two lines for `change`, with the coupon that `period` was billed at."""
    lines = []
    for kind, standing in (("credit", change.before), ("charge", change.after)):
        if standing.active:
            lines.append(_line(kind, standing, percent, change.day, period, account, catalog))
    return lines


def adjustments(timeline: Timeline, period: Period, account: Account, catalog: Catalog) -> List[Dict[str, Any]]:
    """All lines that settle what changed during `period`, in order of days."""
    percent = timeline.on(period.first).percent
    lines = []
    for change in timeline.changes(period):
        lines += settle(change, percent, period, account, catalog)
    return lines
