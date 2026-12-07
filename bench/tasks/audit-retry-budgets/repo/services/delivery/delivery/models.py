"""The records the delivery service keeps and returns."""
from dataclasses import asdict, dataclass


SLOT_STATUSES = ('active', 'failed', 'open', 'settled')


@dataclass
class Slot:
    slot_id: str
    depot_id: str = ""
    starts_at: str = ""
    capacity: int = 0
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

    def with_capacity(self, value):
        if value < 0:
            raise ValueError("capacity can't be negative")
        return Slot(**dict(self.to_dict(), capacity=value))

    def label(self):
        return f"slot {self.slot_id} ({self.status})"


ROUTE_STATUSES = ('active', 'archived', 'failed', 'pending')


@dataclass
class Route:
    route_id: str
    depot_id: str = ""
    driver_id: str = ""
    stops: int = 0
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

    def with_stops(self, value):
        if value < 0:
            raise ValueError("stops can't be negative")
        return Route(**dict(self.to_dict(), stops=value))

    def label(self):
        return f"route {self.route_id} ({self.status})"
