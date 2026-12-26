"""What was ordered on one day in the shop, by channel and currency. Cancelled orders don't count."""
from dataclasses import dataclass
from datetime import date
from typing import List

from orders import money
from orders.app import App
from orders.clock import shop_day

OLD = """
SELECT channel, currency, COUNT(*) AS orders, SUM(total) AS total, SUM(refunded) AS refunded
  FROM orders
 WHERE created_at >= %(start)s AND created_at < %(end)s AND status <> 'void'
 GROUP BY channel, currency
 ORDER BY channel, currency
"""
NEW = """
SELECT channel, currency, COUNT(*) AS orders, SUM(total_minor) AS total, SUM(refunded_minor) AS refunded
  FROM orders
 WHERE created_at >= %(start)s AND created_at < %(end)s AND state <> 'cancelled'
 GROUP BY channel, currency
 ORDER BY channel, currency
"""


@dataclass(frozen=True)
class Sales:
    channel: str
    currency: str
    orders: int
    total_minor: int
    refunded_minor: int


def daily_sales(app: App, day: date) -> List[Sales]:
    start, end = shop_day(day)
    with app.db.transaction() as cur:
        cur.execute(NEW if app.stage.reads_new else OLD, {"start": start, "end": end})
        rows = cur.fetchall()

    def minor(amount, currency: str) -> int:
        return int(amount) if app.stage.reads_new else money.to_minor(amount, currency)

    return [Sales(r["channel"], r["currency"], r["orders"], minor(r["total"], r["currency"]),
                  minor(r["refunded"], r["currency"])) for r in rows]
