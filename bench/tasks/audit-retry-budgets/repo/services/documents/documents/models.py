"""The records the documents service keeps and returns."""
from dataclasses import asdict, dataclass


DOCUMENT_STATUSES = ('archived', 'failed', 'held', 'pending')


@dataclass
class Document:
    document_id: str
    account_id: str = ""
    kind: str = ""
    size_bytes: int = 0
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

    def with_size_bytes(self, value):
        if value < 0:
            raise ValueError("size_bytes can't be negative")
        return Document(**dict(self.to_dict(), size_bytes=value))

    def label(self):
        return f"document {self.document_id} ({self.status})"


TEMPLATE_STATUSES = ('archived', 'closed', 'failed', 'settled')


@dataclass
class Template:
    template_id: str
    name: str = ""
    locale: str = ""
    version: int = 0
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

    def with_version(self, value):
        if value < 0:
            raise ValueError("version can't be negative")
        return Template(**dict(self.to_dict(), version=value))

    def label(self):
        return f"template {self.template_id} ({self.status})"
