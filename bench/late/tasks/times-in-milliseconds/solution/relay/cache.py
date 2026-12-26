"""Answers of the carriers, kept for a while."""
from . import clock


class Cache:
    def __init__(self, ttl=300_000, most=1000):
        self.ttl, self.most, self._kept = ttl, most, {}

    def put(self, key, value, ttl=None):
        if len(self._kept) >= self.most:
            self.drop_old()
        self._kept[key] = (value, clock.now() + (ttl or self.ttl))

    def get(self, key):
        value, until = self._kept.get(key, (None, 0))
        return value if until > clock.now() else None

    def drop_old(self, grace=60_000):
        """Forget what ran out more than `grace` ago."""
        now = clock.now()
        self._kept = {k: v for k, v in self._kept.items() if v[1] + grace > now}

    def __len__(self):
        return len(self._kept)
