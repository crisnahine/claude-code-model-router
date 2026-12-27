"""Client of the flag service. `flags` is the one instance a process needs."""
import hashlib
import json
import logging
import threading
import time
import urllib.request
from typing import Dict, Optional

log = logging.getLogger("flagkit")

REFRESH_SECONDS = 20
SERVICE_URL = "http://flag-service.internal/v2/state"


class FlagClient:
    """Holds the state of all flags in memory and refreshes it in the background."""

    def __init__(self, url: str = SERVICE_URL, refresh: float = REFRESH_SECONDS):
        self._url = url
        self._refresh = refresh
        self._state: Optional[Dict[str, dict]] = None
        self._former: Dict[str, str] = {}
        self._next = 0.0
        self._guard = threading.Lock()

    def is_on(self, key: str, fallback: bool = False, *, tenant: Optional[str] = None, region: Optional[str] = None,
              visitor: Optional[str] = None) -> bool:
        """Whether the flag is on for this tenant, region and visitor. `fallback` is the answer while the client has
        never had an answer from the flag service."""
        self._maybe_refresh()
        if self._state is None:
            return fallback
        entry = self._state.get(self._former.get(key, key))
        if entry is None:
            log.warning("no such flag: %s", key)
            return False
        if tenant is not None and tenant in entry["overrides"]:
            return entry["overrides"][tenant] == 100
        percent = entry["regions"].get(region) if region else min(entry["regions"].values())
        if not percent:
            return False
        return percent == 100 or self._bucket(key, visitor or tenant or "") < percent

    def set_for_test(self, key: str, on: bool) -> None:
        """Pin a flag in a unit test. The flag service isn't asked again after that."""
        if self._state is None:
            self._state = {}
        self._next = float("inf")
        self._state[key] = {"regions": dict.fromkeys(("north", "west", "isles"), 100 if on else 0), "overrides": {}}

    @staticmethod
    def _bucket(key: str, who: str) -> int:
        """The same visitor always falls in the same bucket of a flag, 0 to 99."""
        return int(hashlib.sha1(f"{key}/{who}".encode()).hexdigest()[:8], 16) % 100

    def _maybe_refresh(self) -> None:
        now = time.monotonic()
        if now < self._next or not self._guard.acquire(blocking=False):
            return
        try:
            self._next = now + self._refresh
            with urllib.request.urlopen(self._url, timeout=2) as reply:
                body = json.load(reply)
            self._state = {flag["key"]: flag for flag in body["flags"]}
            self._former = {flag["formerly"]: flag["key"] for flag in body["flags"] if flag.get("formerly")}
        except (OSError, ValueError, KeyError) as error:
            log.warning("flag service not reached, keeping what we have: %s", error)
        finally:
            self._guard.release()


flags = FlagClient()
