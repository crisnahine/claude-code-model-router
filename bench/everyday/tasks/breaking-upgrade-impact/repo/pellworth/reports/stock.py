"""Stock figures: what we counted, what we sold since, and what is about to run out."""
import datetime as dt
from typing import Dict, List, Optional

from pellworth.infra import db
from pellworth.infra.cache_helpers import drop, remember
from pellworth.infra.caches import REPORTS
from pellworth.infra.settings import HOUR, NEVER_ENDS


def counted() -> Dict[str, int]:
    rows = db.query("SELECT sku, pieces FROM stock_count WHERE count_id = (SELECT max(count_id) FROM stock_count)")
    return {row["sku"]: row["pieces"] for row in rows}


def baseline() -> Dict[str, int]:
    """The last full count of the warehouse. It is right until the next one, which calls `new_count`."""
    return remember(REPORTS, "stock:baseline", counted, ttl=NEVER_ENDS)


def new_count() -> None:
    drop(REPORTS, ["stock:baseline", "stock:moves"])


def moves(until: Optional[dt.datetime] = None) -> Dict[str, int]:
    """What came in and went out since the last count, up to a moment or up to now."""
    until = until or dt.datetime.now(dt.timezone.utc)
    rows = db.query("SELECT sku, sum(change) AS change FROM stock_moves WHERE at <= %s GROUP BY sku", until)
    return {row["sku"]: row["change"] for row in rows}


def today() -> Dict[str, int]:
    """Pieces that should be on the shelf. The moves are at most an hour old."""
    left = dict(baseline())
    for sku, change in REPORTS.get_or_set("stock:moves", moves, ttl=HOUR).items():
        left[sku] = left.get(sku, 0) + change
    return left


def running_out(per_day: Dict[str, float], days: int = 2) -> List[str]:
    """Products that won't last so many days at the pace they sell, the worst first."""
    left = today()
    lasts = {sku: left.get(sku, 0) / pace for sku, pace in per_day.items() if pace > 0}
    return sorted((sku for sku, n in lasts.items() if n < days), key=lambda sku: (lasts[sku], sku))
