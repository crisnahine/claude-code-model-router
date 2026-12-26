"""The books as JSON files: the desk's own, and a copy of the phones' book to try things on."""
import json
import os
from pathlib import Path

from .. import times
from .memory import DeskBook, RoundsBook


class _File:
    def __init__(self, path, clock=times.now, **more):
        super().__init__(clock, **more)
        self.path = Path(path)
        if self.path.is_file():
            kept = json.loads(self.path.read_text(encoding="utf-8"))
            self.counter, self.forgotten, self.deleted = kept["counter"], kept["forgotten"], kept["deleted"]
            self.entries = {entry["id"]: entry for entry in kept["entries"]}
            self.open = set(kept.get("open", ()))

    def save(self):
        kept = {"counter": self.counter, "forgotten": self.forgotten, "open": sorted(self.open), "deleted": self.deleted,
                "entries": [self.entries[entry_id] for entry_id in sorted(self.entries)]}
        write_json(self.path, kept)

    def create(self, fields, changed=None):
        entry = super().create(fields, changed)
        self.save()
        return entry

    def update(self, entry_id, rev, fields, changed=None):
        entry = super().update(entry_id, rev, fields, changed)
        self.save()
        return entry

    def _drop(self, entry_id):
        super()._drop(entry_id)
        self.save()


class DeskFile(_File, DeskBook):
    pass


class RoundsFile(_File, RoundsBook):
    pass


def write_json(path, data):
    """Written beside the file first, so that a power cut leaves the old one or the new one."""
    beside = Path(f"{path}.new")
    beside.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(beside, path)
