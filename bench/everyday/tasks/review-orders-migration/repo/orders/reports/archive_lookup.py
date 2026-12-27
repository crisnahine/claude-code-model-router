"""Finds an order that was closed before 2022, for a customer or the tax office."""
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from orders import states
from orders.app import App
from orders.clock import from_wall


@dataclass(frozen=True)
class Archived:
    number: str
    currency: str
    total: Decimal
    refunded: Decimal
    state: str
    closed_at: datetime
    name: str
    country: str


def _archived(row) -> Archived:
    return Archived(row["number"], row["currency"], row["total"], row["refunded"], states.FROM_STATUS[row["status"]],
                    from_wall(row["closed_at"]), row["ship_name"], row["ship_country"])


def by_number(app: App, number: str) -> Optional[Archived]:
    with app.db.transaction() as cur:
        cur.execute("SELECT number, currency, total, refunded, status, closed_at, ship_name, ship_country "
                    "FROM orders_archive WHERE number = %(number)s", {"number": number})
        row = cur.fetchone()
    return _archived(row) if row else None


def by_name(app: App, name: str, country: str) -> List[Archived]:
    with app.db.transaction() as cur:
        cur.execute("SELECT number, currency, total, refunded, status, closed_at, ship_name, ship_country "
                    "FROM orders_archive WHERE LOWER(ship_name) = LOWER(%(name)s) AND ship_country = %(country)s "
                    "ORDER BY closed_at", {"name": name, "country": country})
        return [_archived(row) for row in cur.fetchall()]
