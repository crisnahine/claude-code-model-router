"""Copies every order from the old columns to those of orders v2. Run it once all processes are in the stage dual
(docs/rollout-orders-v2.md, "The backfill")."""
import argparse
import sys
from datetime import timezone
from typing import Any, Dict, Optional

from orders import config, states
from orders.app import App, start
from orders.config import Stage
from orders.money import to_minor
from orders.repository import OLD_COLUMNS, old_address
from orders.writer import ADDRESS_FIELDS

BATCH = 500

READ = f"""
SELECT id, currency, carrier_cost, {OLD_COLUMNS}
  FROM orders
 WHERE id > %(after)s
 ORDER BY id
 LIMIT %(size)s
   FOR UPDATE
"""
WRITE_ORDER = """
UPDATE orders
   SET total_minor = %(total_minor)s,
       discount_minor = %(discount_minor)s,
       refunded_minor = %(refunded_minor)s,
       carrier_cost_cents = %(carrier_cost_cents)s,
       state = %(state)s,
       state_changed_at = %(state_changed_at)s
 WHERE id = %(id)s
"""
WRITE_ADDRESS = f"""
INSERT INTO order_addresses (order_id, kind, {", ".join(ADDRESS_FIELDS)})
VALUES (%(order_id)s, %(kind)s, {", ".join(f"%({field})s" for field in ADDRESS_FIELDS)})
    ON CONFLICT (order_id, kind) DO UPDATE
   SET {", ".join(f"{field} = excluded.{field}" for field in ADDRESS_FIELDS)}
"""
# There are far more lines than orders, so the lines of a batch go in one statement.
WRITE_LINES = """
UPDATE order_lines
   SET unit_price_minor = round(unit_price * 100)
 WHERE order_id BETWEEN %(first)s AND %(last)s
"""


def new_values(row: Dict[str, Any]) -> Dict[str, Any]:
    """The new columns of an order, from its old ones."""
    currency = row["currency"]
    cost = row["carrier_cost"]
    return {
        "id": row["id"],
        "carrier_cost_cents": None if cost is None else to_minor(cost, "EUR"),
        "total_minor": to_minor(row["total"], currency),
        "discount_minor": to_minor(row["discount"], currency),
        "refunded_minor": to_minor(row["refunded"], currency),
        "state": states.FROM_STATUS[row["status"]],
        "state_changed_at": row["status_at"].replace(tzinfo=timezone.utc),
    }


def copy_batch(app: App, after: int, size: int = BATCH) -> Optional[int]:
    """Copies the next orders after this id and gives the last id it did, or None when there were none left."""
    with app.db.transaction() as cur:
        cur.execute(READ, {"after": after, "size": size})
        rows = cur.fetchall()
        if not rows:
            return None
        for row in rows:
            cur.execute(WRITE_ORDER, new_values(row))
            for kind, prefix in (("shipping", "ship_"), ("billing", "bill_")):
                if row[prefix + "name"]:
                    address = old_address(row, prefix)
                    cur.execute(WRITE_ADDRESS, {"order_id": row["id"], "kind": kind,
                                                **{field: getattr(address, field) for field in ADDRESS_FIELDS}})
        cur.execute(WRITE_LINES, {"first": rows[0]["id"], "last": rows[-1]["id"]})
        return rows[-1]["id"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Copy the old columns of all orders to the new ones.")
    parser.add_argument("--after", type=int, default=0, metavar="ID", help="go on after this order id")
    args = parser.parse_args()
    settings = config.load()
    if settings.stage is not Stage.DUAL:
        parser.error("the backfill belongs to the stage dual")
    app = start(settings)
    last = args.after
    while True:
        reached = copy_batch(app, last)
        if reached is None:
            break
        last = reached
        print(f"copied up to id {last}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
