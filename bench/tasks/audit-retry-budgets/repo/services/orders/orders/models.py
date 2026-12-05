"""The records the orders service keeps and returns."""
from dataclasses import asdict, dataclass


ORDER_STATUSES = ('active', 'archived', 'held', 'settled')


@dataclass
class Order:
    order_id: str
    customer_id: str = ""
    total_cents: int = 0
    currency: str = ""
    status: str = "active"
    updated_at: str = ""

    @classmethod
    def from_dict(cls, data):
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    def to_dict(self):
        return asdict(self)

    def is_final(self):
        return self.status in ("closed", "archived", "failed")

    def with_total_cents(self, value):
        if value < 0:
            raise ValueError("total_cents can't be negative")
        return Order(**dict(self.to_dict(), total_cents=value))

    def label(self):
        return f"order {self.order_id} ({self.status})"


RMA_STATUSES = ('closed', 'open', 'pending', 'settled')


@dataclass
class Rma:
    rma_id: str
    order_id: str = ""
    reason: str = ""
    items: int = 0
    status: str = "closed"
    updated_at: str = ""

    @classmethod
    def from_dict(cls, data):
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    def to_dict(self):
        return asdict(self)

    def is_final(self):
        return self.status in ("closed", "archived", "failed")

    def with_items(self, value):
        if value < 0:
            raise ValueError("items can't be negative")
        return Rma(**dict(self.to_dict(), items=value))

    def label(self):
        return f"rma {self.rma_id} ({self.status})"
