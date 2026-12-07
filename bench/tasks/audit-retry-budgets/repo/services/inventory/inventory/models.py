"""The records the inventory service keeps and returns."""
from dataclasses import asdict, dataclass


STOCK_STATUSES = ('held', 'open', 'pending', 'settled')


@dataclass
class Stock:
    stock_id: str
    sku: str = ""
    warehouse: str = ""
    quantity: int = 0
    status: str = "held"
    updated_at: str = ""

    @classmethod
    def from_dict(cls, data):
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    def to_dict(self):
        return asdict(self)

    def is_final(self):
        return self.status in ("closed", "archived", "failed")

    def with_quantity(self, value):
        if value < 0:
            raise ValueError("quantity can't be negative")
        return Stock(**dict(self.to_dict(), quantity=value))

    def label(self):
        return f"stock {self.stock_id} ({self.status})"


TRANSFER_STATUSES = ('active', 'closed', 'failed', 'held')


@dataclass
class Transfer:
    transfer_id: str
    sku: str = ""
    source: str = ""
    quantity: int = 0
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

    def with_quantity(self, value):
        if value < 0:
            raise ValueError("quantity can't be negative")
        return Transfer(**dict(self.to_dict(), quantity=value))

    def label(self):
        return f"transfer {self.transfer_id} ({self.status})"
