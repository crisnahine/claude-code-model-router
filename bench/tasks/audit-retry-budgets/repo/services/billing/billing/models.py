"""The records the billing service keeps and returns."""
from dataclasses import asdict, dataclass


CHARGE_STATUSES = ('active', 'archived', 'held', 'settled')


@dataclass
class Charge:
    charge_id: str
    account_id: str = ""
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
        return Charge(**dict(self.to_dict(), amount_cents=value))

    def label(self):
        return f"charge {self.charge_id} ({self.status})"


CREDIT_STATUSES = ('active', 'archived', 'failed', 'held')


@dataclass
class Credit:
    credit_id: str
    account_id: str = ""
    amount_cents: int = 0
    reason: str = ""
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
        return Credit(**dict(self.to_dict(), amount_cents=value))

    def label(self):
        return f"credit {self.credit_id} ({self.status})"
