import functools
import os

import config


@functools.lru_cache(maxsize=None)
def _retries(path):
    return config.load(path)["retries"]


def fetch(url, send):
    """Call send(url) until it returns a response, `retries` attempts at most."""
    for _ in range(_retries(os.environ.get("APP_CONFIG"))):
        response = send(url)
        if response is not None:
            return response
    return None
