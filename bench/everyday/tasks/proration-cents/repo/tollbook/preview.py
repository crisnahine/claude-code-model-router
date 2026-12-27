"""What a change would cost, for the "Change plan" page. The amounts are those of the invoice that will follow."""
from typing import Any, Dict, Optional

from tollbook.catalog import Catalog
from tollbook.errors import JournalError
from tollbook.journal import parse
from tollbook.periods import period_on
from tollbook.proration import adjustments
from tollbook.timeline import Timeline


def change(raw: Dict[str, Any], at: str, plan: str, seats: int, catalog: Optional[Catalog] = None) -> Dict[str, Any]:
    """The adjustment that moving to `plan` with `seats` at the moment `at` would bring (docs/invoice-format.md)."""
    catalog = catalog or Catalog.load()
    entry = {"at": at, "type": "change", "plan": plan, "seats": seats}
    account = parse({**raw, "journal": list(raw.get("journal", [])) + [entry]}, catalog)
    if len(account.entries) < 2:
        raise JournalError("a change needs an account that has started")
    day = account.entries[-1].day
    current = period_on(account.anchor, account.interval, day)
    lines = [line for line in adjustments(Timeline(account, catalog), current, account, catalog)
             if line["from"] == day.isoformat()]
    amounts = {line["kind"]: line["amount"] for line in lines}
    return {
        "from": day.isoformat(),
        "period_ends": current.last.isoformat(),
        "days": lines[0]["days"] if lines else 0,
        "credit": amounts.get("credit", 0),
        "charge": amounts.get("charge", 0),
        "before_tax": sum(amounts.values()),
    }
