"""Monthly recurring revenue: what all accounts together pay for a month, as of a day. A figure for the board, which
no customer sees: it leaves out taxes, add-ons and whatever was adjusted."""
import datetime as dt
from typing import Any, Dict, Iterable

from tollbook.catalog import Catalog
from tollbook.journal import parse
from tollbook.money import divide
from tollbook.timeline import Timeline

MONTHS = {"month": 1, "year": 12}


def monthly(raw: Dict[str, Any], day: dt.date, catalog: Catalog) -> Dict[str, Any]:
    """The plan of one account on `day` and what it brings per month, in the account's currency."""
    account = parse(raw, catalog)
    standing = Timeline(account, catalog).on(day)
    if not standing.active:
        return {"plan": None, "currency": account.currency, "cents": 0}
    price = catalog.price(standing.plan, account.currency, account.interval)
    cents = divide(price * standing.seats * (100 - standing.percent), 100 * MONTHS[account.interval])
    return {"plan": standing.plan, "currency": account.currency, "cents": cents}


def by_plan(raws: Iterable[Dict[str, Any]], day: dt.date, catalog: Catalog) -> Dict[str, Dict[str, int]]:
    """{currency: {plan: cents per month}} over all accounts that are active on `day`."""
    found: Dict[str, Dict[str, int]] = {}
    for raw in raws:
        one = monthly(raw, day, catalog)
        if one["plan"]:
            plans = found.setdefault(one["currency"], {})
            plans[one["plan"]] = plans.get(one["plan"], 0) + one["cents"]
    return {currency: dict(sorted(plans.items())) for currency, plans in sorted(found.items())}
