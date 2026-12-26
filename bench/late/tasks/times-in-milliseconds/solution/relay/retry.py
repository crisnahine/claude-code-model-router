"""How long to wait before a request is sent again."""
from email.utils import parsedate_to_datetime

from . import clock


def delay(settings, attempt, header=None):
    """The wait before attempt 2, 3 and so on. `header` is the carrier's Retry-After (RFC 9110): seconds, or a date."""
    if header:
        if header.strip().isdigit():
            wait = int(header) * 1000
        else:
            wait = clock.from_seconds(parsedate_to_datetime(header).timestamp()) - clock.now()
        return min(max(wait, 0), settings.retry_most)
    return min(settings.retry_first * 2 ** (attempt - 2), settings.retry_most)


def run(settings, call, attempts=4):
    """Call until it gives something else than None. It gets the time it may take."""
    end = clock.now() + settings.retry_most
    for attempt in range(1, attempts + 1):
        if attempt > 1:
            clock.sleep(delay(settings, attempt))
        left = end - clock.now()
        if left <= 0:
            break
        answer = call(min(left, settings.timeout))
        if answer is not None:
            return answer
    return None
