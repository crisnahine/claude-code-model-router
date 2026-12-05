"""The records the payments service keeps and returns."""
from dataclasses import asdict, dataclass


PAYMENT_STATUSES = ('active', 'held', 'pending', 'settled')


@dataclass
class Payment:
    payment_id: str
    order_id: str = ""
    amount_cents: int = 0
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

    def with_amount_cents(self, value):
        if value < 0:
            raise ValueError("amount_cents can't be negative")
        return Payment(**dict(self.to_dict(), amount_cents=value))

    def label(self):
        return f"payment {self.payment_id} ({self.status})"


PAYOUT_STATUSES = ('archived', 'open', 'pending', 'settled')


@dataclass
class Payout:
    payout_id: str
    merchant_id: str = ""
    amount_cents: int = 0
    currency: str = ""
    status: str = "archived"
    updated_at: str = ""

    @classmethod
    def from_dict(cls, data):
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    def to_dict(self):
        return asdict(self)

    def is_final(self):
        return self.status in ("closed", "archived", "failed")

    def with_amount_cents(self, value):
        if value < 0:
            raise ValueError("amount_cents can't be negative")
        return Payout(**dict(self.to_dict(), amount_cents=value))

    def label(self):
        return f"payout {self.payout_id} ({self.status})"
