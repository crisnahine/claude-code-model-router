"""Runs a call again when it raises a TimeoutError."""
import time


def with_retries(fn, attempts=3):
    for attempt in range(attempts):
        try:
            return fn()
        except TimeoutError:
            if attempt == attempts - 1:
                raise
            time.sleep(1)
