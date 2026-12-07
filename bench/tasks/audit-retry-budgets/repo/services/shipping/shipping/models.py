"""The records the shipping service keeps and returns."""
from dataclasses import asdict, dataclass


SHIPMENT_STATUSES = ('archived', 'open', 'pending', 'settled')


@dataclass
class Shipment:
    shipment_id: str
    order_id: str = ""
    carrier: str = ""
    weight_g: int = 0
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

    def with_weight_g(self, value):
        if value < 0:
            raise ValueError("weight_g can't be negative")
        return Shipment(**dict(self.to_dict(), weight_g=value))

    def label(self):
        return f"shipment {self.shipment_id} ({self.status})"


LABEL_STATUSES = ('archived', 'closed', 'failed', 'open')


@dataclass
class Label:
    label_id: str
    shipment_id: str = ""
    carrier: str = ""
    format: str = ""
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
        return f"label {self.label_id} ({self.status})"
