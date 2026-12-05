"""The records the notifications service keeps and returns."""
from dataclasses import asdict, dataclass


MESSAGE_STATUSES = ('active', 'archived', 'closed', 'failed')


@dataclass
class Message:
    message_id: str
    recipient: str = ""
    channel: str = ""
    template: str = ""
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
        return f"message {self.message_id} ({self.status})"


PREFERENCE_STATUSES = ('archived', 'failed', 'open', 'pending')


@dataclass
class Preference:
    preference_id: str
    customer_id: str = ""
    channel: str = ""
    opted_in: bool = False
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

    def label(self):
        return f"preference {self.preference_id} ({self.status})"
