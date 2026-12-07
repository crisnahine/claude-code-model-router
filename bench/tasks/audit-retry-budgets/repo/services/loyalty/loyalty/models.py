"""The records the loyalty service keeps and returns."""
from dataclasses import asdict, dataclass


MEMBER_STATUSES = ('active', 'closed', 'open', 'pending')


@dataclass
class Member:
    member_id: str
    customer_id: str = ""
    tier: str = ""
    points: int = 0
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

    def with_points(self, value):
        if value < 0:
            raise ValueError("points can't be negative")
        return Member(**dict(self.to_dict(), points=value))

    def label(self):
        return f"member {self.member_id} ({self.status})"


REWARD_STATUSES = ('failed', 'held', 'pending', 'settled')


@dataclass
class Reward:
    reward_id: str
    member_id: str = ""
    points: int = 0
    kind: str = ""
    status: str = "failed"
    updated_at: str = ""

    @classmethod
    def from_dict(cls, data):
        known = {k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        return cls(**known)

    def to_dict(self):
        return asdict(self)

    def is_final(self):
        return self.status in ("closed", "archived", "failed")

    def with_points(self, value):
        if value < 0:
            raise ValueError("points can't be negative")
        return Reward(**dict(self.to_dict(), points=value))

    def label(self):
        return f"reward {self.reward_id} ({self.status})"
