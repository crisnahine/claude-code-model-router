"""Points for regular travellers. Each operator that takes part shares one scheme, the Harbour Card."""
from typing import Optional

from flagkit import flags

from services.common import flag_keys
from services.common.context import RequestContext

TIERS = ((0, "blue"), (400, "silver"), (1200, "gold"))


def check_digit(number: str) -> int:
    """Luhn's, over the first eleven digits of a card number."""
    total = 0
    for i, digit in enumerate(reversed(number)):
        n = int(digit) * (2 if i % 2 == 0 else 1)
        total += n - 9 if n > 9 else n
    return -total % 10


def valid_card(number: str) -> bool:
    return len(number) == 12 and number.isdigit() and check_digit(number[:-1]) == int(number[-1])


def card_of(ctx: RequestContext, form: dict) -> Optional[str]:
    """The card number on a booking form. Before the cards had numbers of their own we went by the e-mail address."""
    if flags.is_on(flag_keys.LOYALTY_IDS, fallback=True, **ctx.flag_args()):
        number = form.get("harbour_card", "").replace(" ", "")
        return number if valid_card(number) else None
    return form.get("email", "").strip().lower() or None


def points(ctx: RequestContext, fare_pence: int, points_so_far: int) -> int:
    """One point for each whole pound, and half as many again for gold where tiers are on."""
    earned = fare_pence // 100
    if flags.is_on(flag_keys.LOYALTY_TIERS, fallback=False, **ctx.flag_args()) and tier(points_so_far) == "gold":
        earned += earned // 2
    return earned


def tier(points_so_far: int) -> str:
    return [name for least, name in TIERS if points_so_far >= least][-1]
