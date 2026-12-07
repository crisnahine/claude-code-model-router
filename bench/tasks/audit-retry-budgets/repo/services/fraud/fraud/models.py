"""The records the fraud service keeps and returns."""
from dataclasses import asdict, dataclass


ASSESSMENT_STATUSES = ('active', 'archived', 'failed', 'pending')


@dataclass
class Assessment:
    assessment_id: str
    order_id: str = ""
    score: int = 0
    decision: str = ""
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

    def with_score(self, value):
        if value < 0:
            raise ValueError("score can't be negative")
        return Assessment(**dict(self.to_dict(), score=value))

    def label(self):
        return f"assessment {self.assessment_id} ({self.status})"


CASE_STATUSES = ('closed', 'held', 'open', 'pending')


@dataclass
class Case:
    case_id: str
    order_id: str = ""
    analyst: str = ""
    priority: int = 0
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

    def with_priority(self, value):
        if value < 0:
            raise ValueError("priority can't be negative")
        return Case(**dict(self.to_dict(), priority=value))

    def label(self):
        return f"case {self.case_id} ({self.status})"
