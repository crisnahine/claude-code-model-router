"""How many requests somebody may send in a minute."""
from alderwick import clock, config
from alderwick.errors import TooMany


class RateLimit:
    """Counts for each minute of the clock, in the memory of this process."""

    def __init__(self, per_minute=None):
        self.per_minute = per_minute or config.REQUESTS_PER_MINUTE
        self._minute, self._counts = None, {}

    def check(self, request):
        """Counts a request for its member, or for its address when nobody is signed in."""
        minute = clock.now().replace(second=0)
        if minute != self._minute:
            self._minute, self._counts = minute, {}
        key = ("member", request.member.id) if request.member else ("address", request.address)
        self._counts[key] = self._counts.get(key, 0) + 1
        if self._counts[key] > self.per_minute:
            raise TooMany("too many requests, wait a minute")
