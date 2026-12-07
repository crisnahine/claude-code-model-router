"""The records the invoicing service keeps and returns."""
from dataclasses import asdict, dataclass


INVOICE_STATUSES = ('active', 'archived', 'open', 'pending')


@dataclass
class Invoice:
    invoice_id: str
    account_id: str = ""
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
        return Invoice(**dict(self.to_dict(), total_cents=value))

    def label(self):
        return f"invoice {self.invoice_id} ({self.status})"


REMINDER_STATUSES = ('active', 'archived', 'pending', 'settled')


@dataclass
class Reminder:
    reminder_id: str
    invoice_id: str = ""
    channel: str = ""
    attempt: int = 0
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

    def with_attempt(self, value):
        if value < 0:
            raise ValueError("attempt can't be negative")
        return Reminder(**dict(self.to_dict(), attempt=value))

    def label(self):
        return f"reminder {self.reminder_id} ({self.status})"
