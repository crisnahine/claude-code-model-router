"""How patient we are with a provider: when we ask it again, and for how long."""
import logging
from dataclasses import dataclass

from lido.errors import ConnectTimeout, ProviderFault, ReadTimeout

log = logging.getLogger("lido.payments")


@dataclass(frozen=True)
class Policy:
    retries: int            # tries after the first one
    pause: float            # seconds before the first of them
    factor: float           # each later pause is so many times the one before
    longest_pause: float
    budget: float           # seconds after which no new try starts
    fallback: bool          # whether the second provider may take over


class Policies:
    """The policy for each purpose, from the table `payments.policies` of the settings."""

    def __init__(self, table: dict):
        self._table = table

    def get(self, purpose: str) -> Policy:
        return Policy(**{**self._table["default"], **self._table.get(purpose, {})})


def run(call, policy: Policy, clock, repeatable: bool):
    """The result of `call`, tried as often as the policy allows.

    `repeatable` says that the provider takes a second request with the same key for the same work. Without that, a call
    goes out again only while the provider hasn't got the first one. When all is in vain, the error of a request that may
    have arrived comes before one that surely has not."""
    started = clock.now()
    pause = policy.pause
    unanswered = None
    tries = 0
    while True:
        tries += 1
        try:
            return call()
        except ConnectTimeout as exc:
            last, again = exc, True
        except ReadTimeout as exc:
            last, again = exc, repeatable
            unanswered = exc
        except ProviderFault as exc:
            last, again = exc, repeatable
        spent = clock.now() - started
        if not again or tries > policy.retries or spent + pause > policy.budget:
            log.warning("gave up after %d tries and %.1f s: %s", tries, spent, last)
            raise unanswered or last
        clock.sleep(pause)
        pause = min(pause * policy.factor, policy.longest_pause)
