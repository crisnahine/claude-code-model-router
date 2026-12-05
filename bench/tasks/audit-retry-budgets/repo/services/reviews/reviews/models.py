"""The records the reviews service keeps and returns."""
from dataclasses import asdict, dataclass


REVIEW_STATUSES = ('active', 'closed', 'open', 'pending')


@dataclass
class Review:
    review_id: str
    product_id: str = ""
    customer_id: str = ""
    rating: int = 0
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

    def with_rating(self, value):
        if value < 0:
            raise ValueError("rating can't be negative")
        return Review(**dict(self.to_dict(), rating=value))

    def label(self):
        return f"review {self.review_id} ({self.status})"


REPORT_STATUSES = ('active', 'closed', 'failed', 'pending')


@dataclass
class Report:
    report_id: str
    review_id: str = ""
    reporter_id: str = ""
    reason: str = ""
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
        return f"report {self.report_id} ({self.status})"
