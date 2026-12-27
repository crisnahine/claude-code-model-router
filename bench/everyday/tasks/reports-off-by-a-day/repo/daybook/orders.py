"""An order, and the figures that each report has of a number of them."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Order:
    number: str
    source: str  # "web" or "till"
    placed_at: datetime
    kind: str  # "sale" or "refund"
    total: int

    @property
    def signed(self) -> int:
        return self.total if self.kind == "sale" else -self.total


def count(orders) -> dict:
    return {"sales": sum(o.kind == "sale" for o in orders), "refunds": sum(o.kind == "refund" for o in orders),
            "gross": sum(o.signed for o in orders)}
