"""The records the geo service keeps and returns."""
from dataclasses import asdict, dataclass


PLACE_STATUSES = ('active', 'archived', 'failed', 'open')


@dataclass
class Place:
    place_id: str
    name: str = ""
    country: str = ""
    postcode: str = ""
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
        return f"place {self.place_id} ({self.status})"


ZONE_STATUSES = ('active', 'failed', 'open', 'settled')


@dataclass
class Zone:
    zone_id: str
    name: str = ""
    country: str = ""
    radius_m: int = 0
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

    def with_radius_m(self, value):
        if value < 0:
            raise ValueError("radius_m can't be negative")
        return Zone(**dict(self.to_dict(), radius_m=value))

    def label(self):
        return f"zone {self.zone_id} ({self.status})"
