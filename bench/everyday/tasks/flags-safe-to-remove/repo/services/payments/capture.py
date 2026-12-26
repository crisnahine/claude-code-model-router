"""Takes the money for a booking that was authorised."""
import datetime as dt
import logging
from dataclasses import dataclass
from typing import Callable, List

from flagkit import flags

from services.common import flag_keys
from services.common.context import RequestContext

log = logging.getLogger("payments.capture")

STEP_UP_FROM_PENCE = 3_000
CAPTURE_WITHIN = dt.timedelta(days=6)


@dataclass
class Authorisation:
    id: str
    booking_ref: str
    amount_pence: int
    currency: str
    authorised_at: dt.datetime
    captured: bool = False


def needs_step_up(ctx: RequestContext, amount_pence: int, card_country: str, trusted: bool) -> bool:
    """Whether the bank should ask its customer for a second proof. The bank carries the loss when it did."""
    if card_country not in ("GB", "IE", "NL", "DE", "BE"):
        return False
    if flags.is_on("payments.3ds-step-up", fallback=True, **ctx.flag_args()):
        return amount_pence >= STEP_UP_FROM_PENCE and not trusted
    return True


def capture_due(region: str, waiting: List[Authorisation], send: Callable[[Authorisation], bool],
                now: dt.datetime) -> List[str]:
    """Capture everything that waits, the oldest first, and give the ids that went through."""
    if flags.is_on(flag_keys.STOP_CARD_CAPTURE, fallback=False, region=region):
        log.warning("card capture is stopped in %s, %d waiting", region, len(waiting))
        return []
    done = []
    for auth in sorted(waiting, key=lambda a: a.authorised_at):
        if auth.captured:
            continue
        if now - auth.authorised_at > CAPTURE_WITHIN:
            log.error("authorisation %s is too old to capture", auth.id)
            continue
        if send(auth):
            auth.captured = True
            done.append(auth.id)
    return done
