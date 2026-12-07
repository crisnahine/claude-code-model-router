"""The records the search service keeps and returns."""
from dataclasses import asdict, dataclass


QUERY_STATUSES = ('active', 'archived', 'held', 'pending')


@dataclass
class Query:
    query_id: str
    text: str = ""
    locale: str = ""
    page: int = 0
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

    def with_page(self, value):
        if value < 0:
            raise ValueError("page can't be negative")
        return Query(**dict(self.to_dict(), page=value))

    def label(self):
        return f"query {self.query_id} ({self.status})"


SYNONYM_STATUSES = ('archived', 'held', 'open', 'settled')


@dataclass
class Synonym:
    synonym_id: str
    term: str = ""
    locale: str = ""
    weight: int = 0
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

    def with_weight(self, value):
        if value < 0:
            raise ValueError("weight can't be negative")
        return Synonym(**dict(self.to_dict(), weight=value))

    def label(self):
        return f"synonym {self.synonym_id} ({self.status})"
