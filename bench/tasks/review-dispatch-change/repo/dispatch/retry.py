"""Runs a call again when it fails in a way that may pass."""
import time

from . import config
from .errors import Permanent, Transient


def with_retries(fn, attempts=config.MAX_ATTEMPTS, sleep=time.sleep):
    for attempt in range(attempts):
        try:
            return fn()
        except Transient as exc:
            if isinstance(exc, Permanent) or attempt == attempts - 1:
                raise
            sleep(config.RETRY_BASE_MS * (2 ** attempt) / 1000)
