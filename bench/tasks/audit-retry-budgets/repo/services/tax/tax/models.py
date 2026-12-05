"""The records the tax service keeps and returns."""
from dataclasses import asdict, dataclass


RATE_STATUSES = ('held', 'open', 'pending', 'settled')


@dataclass
class Rate:
    rate_id: str
    country: str = ""
    region: str = ""
    percent: int = 0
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

    def with_percent(self, value):
        if value < 0:
            raise ValueError("percent can't be negative")
        return Rate(**dict(self.to_dict(), percent=value))

    def label(self):
        return f"rate {self.rate_id} ({self.status})"


FILING_STATUSES = ('closed', 'held', 'pending', 'settled')


@dataclass
class Filing:
    filing_id: str
    country: str = ""
    period: str = ""
    total_cents: int = 0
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

    def with_total_cents(self, value):
        if value < 0:
            raise ValueError("total_cents can't be negative")
        return Filing(**dict(self.to_dict(), total_cents=value))

    def label(self):
        return f"filing {self.filing_id} ({self.status})"
