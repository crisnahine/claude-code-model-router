"""Keeps levels by key, up to an age and a number of entries. Every method can be called from any thread."""
import copy
import threading
from collections import OrderedDict
from dataclasses import dataclass

from stockroom.models import StockLevel


@dataclass
class _Entry:
    level: StockLevel
    stored_at: float
    used_at: float


class LevelStore:
    def __init__(self, ttl_seconds, stale_seconds, max_entries, ticks):
        """`ticks` gives seconds that only go forward (see stockroom.clock)."""
        self._ttl = ttl_seconds
        self._stale = stale_seconds
        self._max_entries = max_entries
        self._ticks = ticks
        self._lock = threading.Lock()
        self._entries = OrderedDict()  # the entry that was not used for the longest time comes first
        self._drops = 0
        self._hits = 0
        self._misses = 0

    def get(self, key):
        """The level under this key, or None when there is none that is young enough."""
        with self._lock:
            entry = self._use(key)
            if entry is None:
                self._misses += 1
                return None
            self._hits += 1
            return copy.copy(entry.level)

    def get_many(self, keys):
        """A dict with those of the keys that `get` would find."""
        found = {}
        with self._lock:
            for key in keys:
                entry = self._use(key)
                if entry is None:
                    self._misses += 1
                else:
                    self._hits += 1
                    found[key] = entry.level
        return found

    def get_stale(self, key):
        """The level under this key when it is too old for `get`, but not older than the time for a database that is
        down; else None."""
        with self._lock:
            entry = self._entries.get(key)
            now = self._ticks()
            if entry is None or now - entry.stored_at >= self._stale:
                return None
            self._touch(key, entry, now)
            return copy.copy(entry.level)

    def mark(self):
        """Take this before the database is read, and hand it to `put` with what was read."""
        with self._lock:
            return self._drops

    def put(self, key, level, mark):
        """Stores a copy of the level, unless something was dropped since the mark was taken."""
        with self._lock:
            if mark != self._drops:
                return
            now = self._ticks()
            self._entries[key] = _Entry(copy.copy(level), stored_at=now, used_at=now)
            self._entries.move_to_end(key)
            while len(self._entries) > self._max_entries:
                self._entries.popitem(last=False)

    def drop(self, keys):
        with self._lock:
            self._drops += 1
            for key in keys:
                self._entries.pop(key, None)

    def counters(self):
        """For the page /internal/cache. `idle_seconds` is how long the entry that would go first was not used."""
        with self._lock:
            first = next(iter(self._entries.values()), None)
            return {"entries": len(self._entries), "hits": self._hits, "misses": self._misses, "drops": self._drops,
                    "idle_seconds": round(self._ticks() - first.used_at) if first else 0}

    def _use(self, key):
        """The entry, marked as used just now, if it is not too old. The caller holds the lock."""
        entry = self._entries.get(key)
        now = self._ticks()
        if entry is None or now - entry.used_at >= self._ttl:
            return None
        self._touch(key, entry, now)
        return entry

    def _touch(self, key, entry, now):
        entry.used_at = now
        self._entries.move_to_end(key)
