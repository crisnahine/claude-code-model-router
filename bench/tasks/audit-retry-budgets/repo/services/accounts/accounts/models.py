"""The records the accounts service keeps and returns."""
from dataclasses import asdict, dataclass


ACCOUNT_STATUSES = ('active', 'archived', 'closed', 'held')


@dataclass
class Account:
    account_id: str
    email: str = ""
    plan: str = ""
    seats: int = 0
    country: str = ""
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

    def with_seats(self, value):
        if value < 0:
            raise ValueError("seats can't be negative")
        return Account(**dict(self.to_dict(), seats=value))

    def label(self):
        return f"account {self.account_id} ({self.status})"


MEMBER_STATUSES = ('closed', 'open', 'pending', 'settled')


@dataclass
class Member:
    member_id: str
    account_id: str = ""
    email: str = ""
    role: str = ""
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

    def label(self):
        return f"member {self.member_id} ({self.status})"
