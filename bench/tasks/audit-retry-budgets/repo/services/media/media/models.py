"""The records the media service keeps and returns."""
from dataclasses import asdict, dataclass


ASSET_STATUSES = ('active', 'failed', 'held', 'pending')


@dataclass
class Asset:
    asset_id: str
    owner_id: str = ""
    mime_type: str = ""
    size_bytes: int = 0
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

    def with_size_bytes(self, value):
        if value < 0:
            raise ValueError("size_bytes can't be negative")
        return Asset(**dict(self.to_dict(), size_bytes=value))

    def label(self):
        return f"asset {self.asset_id} ({self.status})"


ALBUM_STATUSES = ('active', 'open', 'pending', 'settled')


@dataclass
class Album:
    album_id: str
    owner_id: str = ""
    title: str = ""
    assets: int = 0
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

    def with_assets(self, value):
        if value < 0:
            raise ValueError("assets can't be negative")
        return Album(**dict(self.to_dict(), assets=value))

    def label(self):
        return f"album {self.album_id} ({self.status})"
