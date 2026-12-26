"""The JSON API. Each answer is `(status, headers, body)`."""
import math

from . import clock


class Api:
    def __init__(self, store, pause=5_000, stale=6 * 3_600_000):
        self.store, self.pause, self.stale, self._last = store, pause, stale, {}

    def parcel(self, client, name):
        """A client may ask once in each `pause`."""
        now = clock.now()
        wait = self._last.get(client, -math.inf) + self.pause - now
        if wait > 0:
            # HTTP: Retry-After is in whole seconds, and never too short
            return 429, {"Retry-After": str(math.ceil(wait / 1000))}, {"error": "too many requests", "wait": wait}
        self._last[client] = now
        found = self.store.get(name)
        if not found:
            return 404, {}, {"error": "no such parcel"}
        age = now - found["seen"]
        body = {"id": name, "seen": found["seen"], "age": age, "due": found["due"], "lay": self.store.lay(name), "stale": age > self.stale}
        return 200, {"Cache-Control": f"max-age={int(self.pause) // 1000}"}, body
