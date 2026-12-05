"""The records the catalog service keeps and returns."""
from dataclasses import asdict, dataclass


PRODUCT_STATUSES = ('active', 'closed', 'held', 'settled')


@dataclass
class Product:
    product_id: str
    sku: str = ""
    title: str = ""
    category: str = ""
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
        return f"product {self.product_id} ({self.status})"


VARIANT_STATUSES = ('closed', 'failed', 'open', 'settled')


@dataclass
class Variant:
    variant_id: str
    product_id: str = ""
    sku: str = ""
    color: str = ""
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
        return f"variant {self.variant_id} ({self.status})"
