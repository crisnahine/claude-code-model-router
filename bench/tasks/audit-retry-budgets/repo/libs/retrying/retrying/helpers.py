"""Retrying a whole call from the caller's side."""
import time

from .errors import TransientError, UpstreamUnavailable

DEFAULT_ATTEMPTS = 2


def retry_call(fn, *args, attempts=DEFAULT_ATTEMPTS, pause_seconds=0.5, **kwargs):
    """Call fn up to `attempts` times, sleeping `pause_seconds` between tries, while it fails with a transient error
    or runs out of its own attempts."""
    for attempt in range(1, attempts + 1):
        try:
            return fn(*args, **kwargs)
        except (TransientError, UpstreamUnavailable):
            if attempt == attempts:
                raise
            time.sleep(pause_seconds)
