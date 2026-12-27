"""Keeps answers of GET routes for a while (docs/decisions/0009-one-cache.md)."""
from causeway import clock

SWEEP_AT = 5000


class Cache:
    def __init__(self):
        self.entries = {}

    def get(self, request, now):
        """The response that is kept for this request, or None. Don't change it: it is the one that is kept."""
        if request.method != "GET":
            return None
        response, until = self.entries.get(self.name(request), (None, 0))
        return response if now < until else None

    def put(self, request, route, response, now):
        if route.cache_seconds and response.status == 200:
            if len(self.entries) >= SWEEP_AT:
                self.sweep(now)
            self.entries[self.name(request)] = (response, now + route.cache_seconds * clock.SECOND)

    def sweep(self, now):
        self.entries = {name: entry for name, entry in self.entries.items() if now < entry[1]}

    @staticmethod
    def name(request):
        """The path with the query, without the key that <img> tags put there."""
        query = {name: value for name, value in request.query.items() if name != "key"}
        return type(request)("GET", request.path, query).target()
