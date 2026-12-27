"""How much is going on, for the monitoring (Prometheus: base units, so seconds, in names, labels and values)."""
from collections import deque

from . import clock

BOUNDS = (50, 250, 1000, 2500, 10_000)


def _seconds(bound):
    return bound if isinstance(bound, str) else bound // 1000 if bound % 1000 == 0 else bound / 1000


class Rate:
    """Calls a second over the last `span`."""

    def __init__(self, span=60_000):
        self.span, self._hits = span, deque()

    def hit(self):
        self._hits.append(clock.now())

    def per_second(self):
        while self._hits and self._hits[0] <= clock.now() - self.span:
            self._hits.popleft()
        return len(self._hits) * 1000 / self.span


class Histogram:
    """How long requests took."""

    def __init__(self, bounds=BOUNDS):
        self.bounds, self.counts, self.sum = bounds, [0] * (len(bounds) + 1), 0

    def observe(self, took):
        self.sum += took
        self.counts[next((n for n, bound in enumerate(self.bounds) if took <= bound), len(self.bounds))] += 1

    def text(self, name):
        """The lines the monitoring collects."""
        out, total = [], 0
        for bound, count in zip([*self.bounds, "+Inf"], self.counts):
            total += count
            out.append(f'{name}_seconds_bucket{{le="{_seconds(bound)}"}} {total}')
        return "\n".join([*out, f"{name}_seconds_sum {self.sum / 1000:.3f}", f"{name}_seconds_count {total}"])
