"""Money back: how much, and in which order it goes out."""
import datetime as dt
from dataclasses import dataclass
from typing import Iterable, List

FEE_PENCE = 500


@dataclass
class Refund:
    booking_ref: str
    amount_pence: int
    asked: dt.datetime
    cancelled_by_us: bool = False


def refundable(family: str, paid_pence: int, hours_before: float, cancelled_by_us: bool) -> int:
    """What a cancelled booking gets back. When we cancel, everything; otherwise it is up to the fare family."""
    if cancelled_by_us:
        return paid_pence
    if family == "flexible" and hours_before >= 1:
        return paid_pence
    if family == "standard" and hours_before >= 24:
        return max(0, paid_pence - FEE_PENCE)
    return 0


def in_order(refunds: Iterable[Refund]) -> List[Refund]:
    """People whose crossing we cancelled come first, then whoever asked first."""
    return sorted(refunds, key=lambda r: (not r.cancelled_by_us, r.asked, r.booking_ref))


def batches(refunds: List[Refund], most: int = 100) -> List[List[Refund]]:
    """The provider takes a hundred at a time."""
    ordered = in_order(refunds)
    return [ordered[i:i + most] for i in range(0, len(ordered), most)]
