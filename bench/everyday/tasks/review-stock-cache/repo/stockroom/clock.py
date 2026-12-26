"""The two clocks of the process, in one object so that a test can bring its own."""
import datetime
import time


class Clock:
    def now(self):
        """The wall clock, in UTC, for what people read. It can step back."""
        return datetime.datetime.now(datetime.timezone.utc)

    def ticks(self):
        """Seconds that only go forward, for ages and durations. The number itself means nothing."""
        return time.monotonic()
