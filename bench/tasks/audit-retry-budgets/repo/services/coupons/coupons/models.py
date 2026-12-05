"""The records the coupons service keeps and returns."""
from dataclasses import asdict, dataclass


COUPON_STATUSES = ('active', 'archived', 'held', 'pending')


@dataclass
class Coupon:
    coupon_id: str
    code: str = ""
    percent_off: int = 0
    max_uses: int = 0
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

    def with_percent_off(self, value):
        if value < 0:
            raise ValueError("percent_off can't be negative")
        return Coupon(**dict(self.to_dict(), percent_off=value))

    def label(self):
        return f"coupon {self.coupon_id} ({self.status})"


REDEMPTION_STATUSES = ('active', 'closed', 'open', 'pending')


@dataclass
class Redemption:
    redemption_id: str
    coupon_id: str = ""
    order_id: str = ""
    customer_id: str = ""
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

    def label(self):
        return f"redemption {self.redemption_id} ({self.status})"
