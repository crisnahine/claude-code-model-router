"""Both books in memory. DeskFile and RoundsFile add a file on disk. Tests use these as they are."""
import datetime
import hashlib

from .. import fields as entry_fields
from .. import times
from .errors import Locked, Stale, TokenExpired


NOTES_ON_A_PHONE = 160  # characters
PHONES_ON_A_PHONE = 3


def on_a_phone(fields):
    """What the phones' book keeps of these fields."""
    found = dict(fields)
    if "notes" in found:
        found["notes"] = found["notes"][:NOTES_ON_A_PHONE]
    if "phones" in found:
        found["phones"] = found["phones"][:PHONES_ON_A_PHONE]
    return found


class MemoryBook:
    """docs/books.md in code. The first part is for the sync, the second for people."""

    remembers = 90  # days that a deletion is remembered

    def __init__(self, clock=times.now):
        self.clock = clock
        self.counter = 0
        self.forgotten = 0  # the newest deletion that isn't remembered any more
        self.entries = {}
        self.deleted = []  # {"id", "rev", "at"}, oldest first
        self.open = set()  # IDs that somebody has open

    # For the sync

    def changes(self, token=None):
        self._forget()
        if token is None:
            return {"entries": [self._copy(entry) for entry in self._by_rev()], "deleted": [], "token": str(self.counter)}
        if int(token) < self.forgotten:
            raise TokenExpired(f"{type(self).__name__} doesn't go back to {token}")
        return {"entries": [self._copy(entry) for entry in self._by_rev() if entry["rev"] > int(token)],
                "deleted": [gone["id"] for gone in self.deleted if gone["rev"] > int(token)], "token": str(self.counter)}

    def get(self, entry_id):
        entry = self.entries.get(entry_id)
        return self._copy(entry) if entry else None

    def kept(self, fields):
        """These fields as this book would keep them."""
        return {field: list(value) if field in entry_fields.LISTS else value for field, value in fields.items()}

    def create(self, fields, changed=None):
        self.counter += 1
        entry_id = self._new_id()
        stamps = changed or {}
        self.entries[entry_id] = {
            "id": entry_id, "rev": self.counter, "fields": {**entry_fields.empty(), **self.kept(fields)},
            "changed": {field: stamps.get(field) or self._stamp() for field in entry_fields.ALL}}
        return self.get(entry_id)

    def update(self, entry_id, rev, fields, changed=None):
        entry = self._writable(entry_id, rev)
        self.counter += 1
        stamps = changed or {}
        for field, value in self.kept(fields).items():
            entry["fields"][field] = value
            entry["changed"][field] = stamps.get(field) or self._stamp()
        entry["rev"] = self.counter
        return self.get(entry_id)

    def delete(self, entry_id, rev):
        self._writable(entry_id, rev)
        self._drop(entry_id)

    # For people

    def add(self, **fields):
        return self.create(entry_fields.clean(fields))

    def edit(self, entry_id, **fields):
        """What somebody typed and saved."""
        return self.update(entry_id, self.entries[entry_id]["rev"], entry_fields.clean(fields))

    def remove(self, entry_id):
        self._drop(entry_id)

    # Inside

    def _writable(self, entry_id, rev):
        if entry_id in self.open:
            raise Locked(f"{entry_id} is open")
        entry = self.entries.get(entry_id)
        if entry is None or entry["rev"] != rev:
            raise Stale(f"{entry_id} isn't at {rev} any more")
        return entry

    def _drop(self, entry_id):
        self.counter += 1
        del self.entries[entry_id]
        self.deleted.append({"id": entry_id, "rev": self.counter, "at": times.utc_text(self.clock())})

    def _forget(self):
        oldest = times.utc_text(self.clock() - datetime.timedelta(days=self.remembers))
        while self.deleted and self.deleted[0]["at"] < oldest:
            self.forgotten = self.deleted.pop(0)["rev"]

    def _by_rev(self):
        return sorted(self.entries.values(), key=lambda entry: entry["rev"])

    @staticmethod
    def _copy(entry):
        return {**entry, "changed": dict(entry["changed"]),
                "fields": {field: list(value) if isinstance(value, list) else value for field, value in entry["fields"].items()}}

    def _new_id(self):
        raise NotImplementedError

    def _stamp(self):
        raise NotImplementedError


class DeskBook(MemoryBook):
    """The book on the front desk's computer."""

    def _new_id(self):
        return f"D{self.counter:05}"

    def _stamp(self):
        return times.utc_text(self.clock())


class RoundsBook(MemoryBook):
    """The book on the vets' phones. It keeps less than the desk does and forgets sooner."""

    remembers = 30

    def __init__(self, clock=times.now, offset=60):
        super().__init__(clock)
        self.offset = offset  # minutes that the phone's clock is ahead of UTC

    def kept(self, fields):
        return on_a_phone(super().kept(fields))

    def _new_id(self):
        return "r" + hashlib.sha256(f"rounds {self.counter}".encode()).hexdigest()[:8]

    def _stamp(self):
        return times.local_text(self.clock(), self.offset)
