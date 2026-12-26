"""Waits until a new version is ready, so that the load balancer can be turned over to it."""
import json
import urllib.error
import urllib.request

PAUSE_S = 2
TRIES = 30


class NotReady(Exception):
    """The new version wasn't ready in time."""


def ask(base):
    """The HTTP status and the JSON body of GET /health. Raises OSError while nothing listens."""
    try:
        with urllib.request.urlopen(f"{base}/health", timeout=5) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def wait_until_ready(ask, sleep, tries=TRIES):
    """Asks until the new version is ready, with a pause between two tries. Returns how many tries it took."""
    seen = "no answer"
    for attempt in range(1, tries + 1):
        try:
            code, body = ask()
        except OSError as error:
            seen = f"no answer ({type(error).__name__})"
        else:
            if code == 200:  # degraded is good enough, see docs/health.md
                return attempt
            seen = f"{code} {body.get('status', '')}".strip()
        if attempt < tries:
            sleep(PAUSE_S)
    raise NotReady(f"not ready after {tries} tries, the last one gave: {seen}")
