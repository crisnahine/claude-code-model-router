"""The VAT in a price (docs/vat.md)."""
import json
from datetime import date

from .errors import BadData, DaybookError


class Rates:
    """The rates of one country, from data/vat.json."""

    def __init__(self, country: str, steps):
        self.country, self.steps = country, steps

    def on(self, day: date) -> int:
        """The rate for a trading day, in basis points."""
        held = [bps for since, bps in self.steps if since <= day]
        if not held:
            raise DaybookError(f"no VAT rate for {self.country} on {day}")
        return held[-1]


def load(data, country: str) -> Rates:
    path = data / "vat.json"
    try:
        table = json.loads(path.read_text(encoding="utf-8"))
        steps = [(date.fromisoformat(s["from"]), int(s["bps"])) for s in table[country]]
    except FileNotFoundError:
        raise DaybookError(f"{data} has no vat.json") from None
    except (KeyError, ValueError) as error:
        raise BadData(path, None, f"{country}: {error!r}") from None
    if steps != sorted(steps):
        raise BadData(path, None, f"{country}: the rates must be oldest first")
    return Rates(country, steps)


def included(total: int, bps: int) -> int:
    """The VAT in a total, a half rounded up."""
    return (2 * total * bps + 10000 + bps) // (2 * (10000 + bps))


def of(order, bps: int) -> int:
    vat = included(order.total, bps)
    return vat if order.kind == "sale" else -vat
