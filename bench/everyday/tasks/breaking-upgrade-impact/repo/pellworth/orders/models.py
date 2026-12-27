"""Orders and the prices they were made at."""
import datetime as dt
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import List, Optional

STATES = ("placed", "picked", "loaded", "on its way", "delivered")


@dataclass(frozen=True)
class Quote:
    """The price of one product for one kind of customer, with what is on offer today."""
    sku: str
    price: Decimal
    offer: Optional[str] = None
    was: Optional[Decimal] = None


@dataclass
class OrderLine:
    sku: str
    quantity: int
    price: Decimal

    def total(self) -> Decimal:
        return self.quantity * self.price


@dataclass
class Order:
    id: uuid.UUID
    number: str
    customer_id: int
    placed: dt.datetime
    lines: List[OrderLine] = field(default_factory=list)
    state: str = "placed"

    def total(self) -> Decimal:
        return sum((line.total() for line in self.lines), Decimal("0"))

    def is_open(self) -> bool:
        return self.state != STATES[-1]
