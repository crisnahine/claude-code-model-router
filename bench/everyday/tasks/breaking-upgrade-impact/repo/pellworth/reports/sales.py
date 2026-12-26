"""Sales figures for the office."""
import datetime as dt
from collections import defaultdict
from decimal import Decimal
from typing import Dict, List, Tuple

from quillcache import cached

from pellworth.infra import db
from pellworth.infra.caches import REPORTS
from pellworth.infra.money import text
from pellworth.infra.settings import DAY, HOUR


@cached(REPORTS, HOUR)
def by_category(first: dt.date, last: dt.date) -> Dict[str, Decimal]:
    rows = db.query(
        "SELECT category, sum(quantity * price) AS total FROM sold WHERE day BETWEEN %s AND %s GROUP BY category",
        first, last,
    )
    return {row["category"]: row["total"] for row in rows}


@cached(REPORTS, seconds=DAY)
def best_sellers(week_start: dt.date, most: int = 20) -> List[Tuple[str, int]]:
    """Article number and pieces sold, the best first."""
    rows = db.query("SELECT sku, quantity FROM sold WHERE day >= %s AND day < %s", week_start, week_start + dt.timedelta(7))
    pieces: Dict[str, int] = defaultdict(int)
    for row in rows:
        pieces[row["sku"]] += row["quantity"]
    return sorted(pieces.items(), key=lambda item: (-item[1], item[0]))[:most]


def close_week(week_start: dt.date) -> Decimal:
    """Monday's job: keep the total of the week for the chart, which goes back a quarter."""
    total = sum(by_category(week_start, week_start + dt.timedelta(days=6)).values(), Decimal("0"))
    REPORTS.set(f"week:{week_start}", total, ttl=90 * DAY)
    return total


def chart(weeks: List[dt.date]) -> List[Tuple[str, str]]:
    """Label and total for each week. A week that nobody has closed is left out."""
    totals = REPORTS.get_many(f"week:{week}" for week in weeks)
    return [(f"{week:%d %b}", text(totals[f"week:{week}"])) for week in weeks if totals.get(f"week:{week}") is not None]
