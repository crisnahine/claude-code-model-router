"""The store on disk: one file for the body of each object and one beside it for what is known of it."""
import hashlib
import json
import os
import sys
import threading
import traceback
from pathlib import Path

DIGESTS = {"sha256": hashlib.sha256, "sha512": hashlib.sha512, "blake2b": hashlib.blake2b}


def check(settings):
    """The faults of settings that don't go together."""
    faults = []
    if settings["cache.max_object"] > settings["cache.max_size"]:
        faults.append("cache.max_object is more than cache.max_size, so the largest objects could never be kept")
    if settings["cache.negative_ttl"] > settings["cache.ttl"]:
        faults.append("cache.negative_ttl is more than cache.ttl, so a miss would outlive a hit")
    return faults


class Entry:
    """What the store knows of one object."""

    __slots__ = ("key", "size", "digest", "stored", "used", "status")

    def __init__(self, key, size, digest, stored, used=None, status=200):
        self.key, self.size, self.digest = key, size, digest
        self.stored, self.used, self.status = stored, stored if used is None else used, status

    def to_json(self):
        return json.dumps({name: getattr(self, name) for name in self.__slots__}, sort_keys=True)

    @classmethod
    def from_json(cls, text):
        return cls(**json.loads(text))


class TracedLock:
    """A lock that says on standard error who takes it."""

    def __init__(self):
        self.lock = threading.Lock()

    def __enter__(self):
        caller = traceback.extract_stack(limit=2)[0]
        print(f"lock: {threading.current_thread().name} in {caller.name}", file=sys.stderr)
        self.lock.acquire()

    def __exit__(self, *error):
        self.lock.release()


class Store:
    def __init__(self, settings):
        self.settings = settings
        self.root = Path(settings["cache.path"])
        self.digest = DIGESTS[settings["cache.checksum"]]
        self.lock = TracedLock() if settings["cache.trace_locks"] else threading.Lock()
        self.entries = {}

    def open(self):
        """Find what an earlier run left on disk. An object without its note is left for the sweep to delete."""
        self.root.mkdir(parents=True, exist_ok=True)
        for note in self.root.glob("*/*.json"):
            try:
                entry = Entry.from_json(note.read_text(encoding="utf-8"))
            except (OSError, ValueError, TypeError):
                continue
            self.entries[entry.key] = entry

    def file_of(self, key):
        name = hashlib.sha256(key.encode()).hexdigest()
        return self.root / name[:2] / name

    def fresh(self, key, now):
        """The entry of a key when it is still good, else None. A miss is kept for a shorter time than an object."""
        entry = self.entries.get(key)
        if entry is None:
            return None
        if self.settings["cache.offline"]:
            return entry
        life = self.settings["cache.ttl" if entry.status == 200 else "cache.negative_ttl"]
        return entry if now - entry.stored < life else None

    def keep(self, key, body, now, status=200):
        """Store a body. False when it is too large to keep."""
        if len(body) > self.settings["cache.max_object"]:
            return False
        path = self.file_of(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        entry = Entry(key, len(body), self.digest(body).hexdigest(), now, status=status)
        part = path.with_suffix(".part")
        part.write_bytes(body)
        with self.lock:
            os.replace(part, path)
            path.with_suffix(".json").write_text(entry.to_json(), encoding="utf-8")
            self.entries[key] = entry
        return True

    def body(self, key, now):
        """The bytes of a stored object, or None when the file is gone or damaged. A damaged one is dropped."""
        entry = self.entries.get(key)
        if entry is None:
            return None
        try:
            data = self.file_of(key).read_bytes()
        except OSError:
            data = None
        if data is None or self.digest(data).hexdigest() != entry.digest:
            self.drop(key)
            return None
        entry.used = now
        return data

    def drop(self, key):
        path = self.file_of(key)
        with self.lock:
            self.entries.pop(key, None)
            for name in (path, path.with_suffix(".json")):
                try:
                    name.unlink()
                except FileNotFoundError:
                    pass

    def size(self):
        return sum(entry.size for entry in self.entries.values())
