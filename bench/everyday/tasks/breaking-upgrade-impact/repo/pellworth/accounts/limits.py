"""Slows down whoever tries too often."""
from typing import Optional

from pellworth.infra.caches import COUNTERS
from pellworth.infra.settings import COUPON_ATTEMPTS, HOUR, LOGIN_ATTEMPTS, LOGIN_WINDOW


class TooMany(Exception):
    def __init__(self, seconds: int):
        super().__init__(f"try again in {seconds} seconds")
        self.seconds = seconds


def hit(what: str, who: str, most: int, window: int) -> int:
    """Count one attempt. Raises TooMany after `most` of them in `window` seconds."""
    key = f"limit:{what}:{who}"
    count = COUNTERS.incr(key)
    if count == 1:
        COUNTERS.touch(key, window)
    if count > most:
        raise TooMany(COUNTERS.ttl(key) or window)
    return count


def login_attempt(email: str, address: str) -> None:
    """Per account and per address: the one stops somebody who guesses a password, the other somebody who tries one
    password on many accounts."""
    hit("login", email.strip().lower(), LOGIN_ATTEMPTS, LOGIN_WINDOW)
    hit("login-from", address, 5 * LOGIN_ATTEMPTS, LOGIN_WINDOW)


def login_worked(email: str) -> None:
    COUNTERS.delete(f"limit:login:{email.strip().lower()}")


def coupon_attempt(basket_id: str) -> None:
    hit("coupon", basket_id, COUPON_ATTEMPTS, HOUR)


def attempts_left(email: str) -> Optional[int]:
    used = COUNTERS.get(f"limit:login:{email.strip().lower()}", 0)
    return max(0, LOGIN_ATTEMPTS - used)
