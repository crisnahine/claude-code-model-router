"""The orders of the day before as CSV, for the bookkeeping. Its importer knows the old words for a state and amounts
with a decimal point, so the file keeps both."""
import csv
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import List

from orders import config, money, states
from orders.app import App, start
from orders.clock import SHOP_ZONE, shop_day

HEADER = ["number", "ordered_at", "channel", "currency", "total", "discount", "refunded", "status"]
OLD = """
SELECT number, created_at, channel, currency, total, discount, refunded, status
  FROM orders
 WHERE created_at >= %(start)s AND created_at < %(end)s
 ORDER BY number
"""
NEW = """
SELECT number, created_at, channel, currency, total_minor, discount_minor, refunded_minor, state
  FROM orders
 WHERE created_at >= %(start)s AND created_at < %(end)s
 ORDER BY number
"""


def rows_of(app: App, day: date) -> List[List[str]]:
    start_of_day, end_of_day = shop_day(day)
    with app.db.transaction() as cur:
        cur.execute(NEW if app.stage.reads_new else OLD, {"start": start_of_day, "end": end_of_day})
        found = cur.fetchall()
    rows = []
    for r in found:
        currency = r["currency"]
        if app.stage.reads_new:
            amounts = [r["total_minor"], r["discount_minor"], r["refunded_minor"]]
            status = states.TO_STATUS[r["state"]]
        else:
            amounts = [money.to_minor(r[name], currency) for name in ("total", "discount", "refunded")]
            status = r["status"]
        ordered_at = r["created_at"].astimezone(SHOP_ZONE).strftime("%Y-%m-%d %H:%M:%S")
        rows.append([r["number"], ordered_at, r["channel"], currency,
                     *(money.show(amount, currency) for amount in amounts), status])
    return rows


def main() -> int:
    settings = config.load()
    app = start(settings)
    day = app.clock.now().astimezone(SHOP_ZONE).date() - timedelta(days=1)
    with (Path(settings.export_folder) / f"orders-{day}.csv").open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows([HEADER, *rows_of(app, day)])
    return 0


if __name__ == "__main__":
    sys.exit(main())
