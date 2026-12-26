"""Draws up the invoice of a period. docs/billing-rules.md has the rules, docs/invoice-format.md the result."""
from typing import Any, Dict, List, Optional

from tollbook.catalog import Catalog
from tollbook.journal import Account, parse
from tollbook.money import divide
from tollbook.periods import Period, period
from tollbook.proration import adjustments
from tollbook.tax import taxes
from tollbook.timeline import Standing, Timeline


def _whole_period(standing: Standing, current: Period, account: Account, catalog: Catalog) -> List[Dict[str, Any]]:
    """The plan and the add-ons, billed ahead for all of `current`."""
    def line(kind: str, item: str, quantity: int, amount: int) -> Dict[str, Any]:
        return {"kind": kind, "item": item, "quantity": quantity, "from": current.first.isoformat(),
                "to": current.last.isoformat(), "days": current.days_from(current.first), "amount": amount,
                "tax_class": catalog.tax_class(item)}

    price = catalog.price(standing.plan, account.currency, account.interval)
    amount = divide(price * standing.seats * (100 - standing.percent), 100)
    lines = [line("plan", standing.plan, standing.seats, amount)]
    for addon in sorted(standing.addons):
        lines.append(line("addon", addon, 1, catalog.price(addon, account.currency, account.interval)))
    return lines


def build(raw: Dict[str, Any], number: int, catalog: Optional[Catalog] = None) -> Optional[Dict[str, Any]]:
    """The invoice for period `number` of the account in `raw`, or None where the rules leave nothing to bill."""
    catalog = catalog or Catalog.load()
    account = parse(raw, catalog)
    timeline = Timeline(account, catalog)
    current = period(account.anchor, account.interval, number)
    lines: List[Dict[str, Any]] = []
    if number > 1:
        lines += adjustments(timeline, period(account.anchor, account.interval, number - 1), account, catalog)
    standing = timeline.on(current.first)
    if standing.active:
        lines += _whole_period(standing, current, account, catalog)
    if not lines:
        return None
    subtotal = sum(line["amount"] for line in lines)
    due = taxes(lines, account.region, catalog)
    return {
        "account": account.id,
        "number": number,
        "period": {"from": current.first.isoformat(), "to": current.last.isoformat()},
        "currency": account.currency,
        "lines": lines,
        "subtotal": subtotal,
        "taxes": due,
        "total": subtotal + sum(tax["amount"] for tax in due),
    }


def build_all(raw: Dict[str, Any], up_to: int, catalog: Optional[Catalog] = None) -> List[Dict[str, Any]]:
    """The invoices for periods 1 to `up_to`, without the periods that have none."""
    catalog = catalog or Catalog.load()
    made = (build(raw, number, catalog) for number in range(1, up_to + 1))
    return [invoice for invoice in made if invoice]
