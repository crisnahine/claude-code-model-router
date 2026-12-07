"""The records the pricing service keeps and returns."""
from dataclasses import asdict, dataclass


PRICE_STATUSES = ('active', 'held', 'open', 'pending')


@dataclass
class Price:
    price_id: str
    sku: str = ""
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
        return Price(**dict(self.to_dict(), amount_cents=value))

    def label(self):
        return f"price {self.price_id} ({self.status})"


RULE_STATUSES = ('archived', 'failed', 'held', 'open')


@dataclass
class Rule:
    rule_id: str
    name: str = ""
    percent_off: int = 0
    priority: int = 0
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

    def with_percent_off(self, value):
        if value < 0:
            raise ValueError("percent_off can't be negative")
        return Rule(**dict(self.to_dict(), percent_off=value))

    def label(self):
        return f"rule {self.rule_id} ({self.status})"
