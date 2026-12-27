"""Cancels the orders that weren't paid within 14 days."""
import sys
from datetime import timedelta
from typing import List

from orders import config
from orders.app import App, start
from orders.clock import to_wall

DAYS_TO_PAY = 14

EXPIRE = """
UPDATE orders
   SET status = 'void', status_at = %(wall)s
 WHERE status = 'new' AND created_at < %(before)s
RETURNING number
"""


def expire(app: App) -> List[str]:
    now = app.clock.now()
    with app.db.transaction() as cur:
        cur.execute(EXPIRE, {"wall": to_wall(now), "before": now - timedelta(days=DAYS_TO_PAY)})
        return sorted(row["number"] for row in cur.fetchall())


def main() -> int:
    for number in expire(start(config.load())):
        print(f"{number} cancelled, not paid within {DAYS_TO_PAY} days")
    return 0


if __name__ == "__main__":
    sys.exit(main())
