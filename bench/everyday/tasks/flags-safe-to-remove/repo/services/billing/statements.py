"""What we pay each operator at the end of a month."""
import datetime as dt
from collections import defaultdict
from decimal import Decimal
from typing import Dict, Iterable, List

from flagkit import flags

COMMISSION = Decimal("0.035")


def month_of(day: dt.date) -> str:
    return f"{day:%Y-%m}"


def monthly(tenant: str, payments: Iterable[dict]) -> Dict[str, Dict[str, Decimal]]:
    """Sums per month: what came in, what went back, what we keep and what the operator gets."""
    sums: Dict[str, Dict[str, Decimal]] = defaultdict(lambda: defaultdict(Decimal))
    for payment in payments:
        month = sums[month_of(payment["day"])]
        month["refunds" if payment["amount"] < 0 else "sales"] += payment["amount"]
    for month in sums.values():
        net = month["sales"] + month["refunds"]
        month["commission"] = (net * COMMISSION).quantize(Decimal("0.01"))
        month["payout"] = net - month["commission"]
    return {name: dict(month) for name, month in sorted(sums.items())}


def partner_rows(tenant: str, payments: Iterable[dict]) -> List[List[str]]:
    """The statement per travel agent, for operators whose plan has it."""
    if not flags.is_on("billing.partner-statements", fallback=True, tenant=tenant):
        return []
    by_agent: Dict[str, Decimal] = defaultdict(Decimal)
    for payment in payments:
        if payment.get("agent"):
            by_agent[payment["agent"]] += payment["amount"]
    return [[agent, f"{amount:.2f}"] for agent, amount in sorted(by_agent.items())]
