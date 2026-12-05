"""The records the checkout service keeps and returns."""
from dataclasses import asdict, dataclass


CART_STATUSES = ('archived', 'closed', 'pending', 'settled')


@dataclass
class Cart:
    cart_id: str
    customer_id: str = ""
    currency: str = ""
    total_cents: int = 0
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

    def with_total_cents(self, value):
        if value < 0:
            raise ValueError("total_cents can't be negative")
        return Cart(**dict(self.to_dict(), total_cents=value))

    def label(self):
        return f"cart {self.cart_id} ({self.status})"


SESSION_STATUSES = ('closed', 'failed', 'pending', 'settled')


@dataclass
class Session:
    session_id: str
    cart_id: str = ""
    customer_id: str = ""
    step: int = 0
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

    def with_step(self, value):
        if value < 0:
            raise ValueError("step can't be negative")
        return Session(**dict(self.to_dict(), step=value))

    def label(self):
        return f"session {self.session_id} ({self.status})"
