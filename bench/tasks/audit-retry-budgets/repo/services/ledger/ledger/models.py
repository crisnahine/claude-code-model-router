"""The records the ledger service keeps and returns."""
from dataclasses import asdict, dataclass


ENTRY_STATUSES = ('active', 'closed', 'failed', 'pending')


@dataclass
class Entry:
    entry_id: str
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
        return Entry(**dict(self.to_dict(), amount_cents=value))

    def label(self):
        return f"entry {self.entry_id} ({self.status})"


PERIOD_STATUSES = ('archived', 'failed', 'held', 'pending')


@dataclass
class Period:
    period_id: str
    month: str = ""
    closed_by: str = ""
    entries: int = 0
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

    def with_entries(self, value):
        if value < 0:
            raise ValueError("entries can't be negative")
        return Period(**dict(self.to_dict(), entries=value))

    def label(self):
        return f"period {self.period_id} ({self.status})"
