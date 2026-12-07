"""The records the recommendations service keeps and returns."""
from dataclasses import asdict, dataclass


FEED_STATUSES = ('active', 'archived', 'open', 'pending')


@dataclass
class Feed:
    feed_id: str
    customer_id: str = ""
    slot: int = 0
    size: int = 0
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

    def with_slot(self, value):
        if value < 0:
            raise ValueError("slot can't be negative")
        return Feed(**dict(self.to_dict(), slot=value))

    def label(self):
        return f"feed {self.feed_id} ({self.status})"


EXPERIMENT_STATUSES = ('closed', 'open', 'pending', 'settled')


@dataclass
class Experiment:
    experiment_id: str
    name: str = ""
    variant: str = ""
    traffic: int = 0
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

    def with_traffic(self, value):
        if value < 0:
            raise ValueError("traffic can't be negative")
        return Experiment(**dict(self.to_dict(), traffic=value))

    def label(self):
        return f"experiment {self.experiment_id} ({self.status})"
