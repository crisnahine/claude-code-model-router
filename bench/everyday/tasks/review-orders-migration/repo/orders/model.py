"""An order as the rest of the code sees it: minor units, states and moments of orders v2, wherever they are stored."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import List, Optional


@dataclass(frozen=True)
class Address:
    name: str
    street: str
    postcode: str
    city: str
    country: str
    company: Optional[str] = None


@dataclass(frozen=True)
class Line:
    sku: str
    quantity: int
    unit_price_minor: int
    vat_rate: Decimal


@dataclass(frozen=True)
class NewOrder:
    currency: str
    lines: List[Line]
    shipping: Address
    billing: Optional[Address] = None
    discount_minor: int = 0
    customer_id: Optional[int] = None
    channel: str = "web"
    external_ref: Optional[str] = None
    state: str = "placed"
    note: Optional[str] = None

    @property
    def total_minor(self) -> int:
        return sum(line.quantity * line.unit_price_minor for line in self.lines) - self.discount_minor


@dataclass(frozen=True)
class Order:
    id: int
    number: str
    channel: str
    currency: str
    total_minor: int
    discount_minor: int
    refunded_minor: int
    state: str
    state_changed_at: datetime
    shipping: Address
    billing: Optional[Address]
    lines: List[Line]
    note: Optional[str]
    created_at: datetime

    @property
    def refundable_minor(self) -> int:
        return self.total_minor - self.refunded_minor
