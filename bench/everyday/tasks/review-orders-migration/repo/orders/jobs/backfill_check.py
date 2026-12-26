"""Counts what still lacks a new value. Every line must say 0 before migration 0045 runs."""
import sys
from typing import Dict

from orders import config
from orders.app import App, start

GAPS = {
    "orders without a new amount or state": """
        SELECT COUNT(*) AS n FROM orders
         WHERE total_minor IS NULL OR discount_minor IS NULL OR refunded_minor IS NULL
            OR state IS NULL OR state_changed_at IS NULL""",
    "orders without the new carrier cost": """
        SELECT COUNT(*) AS n FROM orders
         WHERE carrier_cost IS NOT NULL AND carrier_cost_cents IS NULL""",
    "orders without a shipping row": """
        SELECT COUNT(*) AS n FROM orders o
         WHERE NOT EXISTS (SELECT 1 FROM order_addresses a WHERE a.order_id = o.id AND a.kind = 'shipping')""",
    "orders without a billing row they need": """
        SELECT COUNT(*) AS n FROM orders o
         WHERE o.bill_name IS NOT NULL
           AND NOT EXISTS (SELECT 1 FROM order_addresses a WHERE a.order_id = o.id AND a.kind = 'billing')""",
    "lines without a new price": """
        SELECT COUNT(*) AS n FROM order_lines WHERE unit_price_minor IS NULL""",
}


def gaps(app: App) -> Dict[str, int]:
    found = {}
    with app.db.transaction() as cur:
        for what, query in GAPS.items():
            cur.execute(query)
            found[what] = cur.fetchone()["n"]
    return found


def main() -> int:
    found = gaps(start(config.load()))
    for what, count in found.items():
        print(f"{count:>9} {what}")
    return 1 if any(found.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
