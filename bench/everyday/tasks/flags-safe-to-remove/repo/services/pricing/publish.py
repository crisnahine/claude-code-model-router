"""Sends new prices to the shop, the app and the ticket desks."""
import datetime as dt
import logging
from typing import Dict, Iterable, List

from flagkit import flags

from services.common import flag_keys

log = logging.getLogger("pricing.publish")

BIGGEST_JUMP = 0.5


def suspicious(old_pence: int, new_pence: int) -> bool:
    """A price that moves by more than half is a typing error more often than a decision."""
    return old_pence > 0 and abs(new_pence - old_pence) / old_pence > BIGGEST_JUMP


def publish(changes: Iterable[Dict], current: Dict[str, int], region: str, now: dt.datetime) -> List[Dict]:
    """The changes that went out. While price updates are frozen nothing does, and the changes wait for the next run."""
    if flags.is_on(flag_keys.FREEZE_PRICE_UPDATES, region=region):
        log.warning("price updates are frozen in %s", region)
        return []
    sent = []
    for change in changes:
        old = current.get(change["fare_id"], 0)
        if suspicious(old, change["pence"]) and not change.get("approved_by"):
            log.error("fare %s: %d to %d needs a second pair of eyes", change["fare_id"], old, change["pence"])
            continue
        current[change["fare_id"]] = change["pence"]
        sent.append(dict(change, sent_at=now.isoformat(timespec="seconds")))
    return sent
