"""What a shipment costs with a carrier, and what all carriers offer for it. docs/quotes.md describes both."""
from dataclasses import dataclass
from typing import Tuple

from packroom import carriers, money
from packroom.carriers.base import Line


class Refused(Exception):
    """The carrier doesn't take the shipment. `reason` is one of docs/quotes.md."""

    def __init__(self, carrier, reason):
        super().__init__(f"{carrier} doesn't take it: {reason}")
        self.carrier, self.reason = carrier, reason


@dataclass(frozen=True)
class Quote:
    carrier: str
    lines: Tuple[Line, ...]

    @property
    def total_cents(self):
        return sum(line.cents for line in self.lines)

    def as_dict(self):
        return {"carrier": self.carrier, "total": money.euros(self.total_cents),
                "lines": {line.code: money.euros(line.cents) for line in self.lines}}


def quote(code, shipment):
    """The quote of one carrier. Raises Refused when it doesn't take the shipment."""
    carrier = carriers.get(code)
    reason = carrier.refusal(shipment)
    if reason is not None:
        raise Refused(code, reason)
    return Quote(code, tuple(line for line in carrier.lines(shipment) if line.cents))


def offers(shipment):
    """The quotes of all carriers that take the shipment, the cheapest first. At the same price the alphabet decides."""
    found = []
    for code in carriers.CARRIERS:
        try:
            found.append(quote(code, shipment))
        except Refused:
            continue
    return sorted(found, key=lambda q: (q.total_cents, q.carrier))


def refusals(shipment):
    """Why the others don't take it: the reason by carrier."""
    reasons = {code: carrier.refusal(shipment) for code, carrier in sorted(carriers.CARRIERS.items())}
    return {code: reason for code, reason in reasons.items() if reason is not None}
