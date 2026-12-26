"""Orders that are paid and don't move: the list that the warehouse goes through each morning."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List

from orders import states
from orders.app import App
from orders.clock import from_wall, to_wall

OLD = """
SELECT number, channel, status, status_at
  FROM orders
 WHERE status IN ('paid', 'hold', 'picking') AND status_at < %(limit)s
 ORDER BY status_at, number
"""
NEW = """
SELECT number, channel, state, state_changed_at
  FROM orders
 WHERE state IN ('paid', 'on_hold', 'packing') AND state_changed_at < %(limit)s
 ORDER BY state_changed_at, number
"""


@dataclass(frozen=True)
class Waiting:
    number: str
    channel: str
    state: str
    since: datetime


def open_orders(app: App, hours: int = 24) -> List[Waiting]:
    """The orders whose last step was more than this many hours ago, the oldest first."""
    limit = app.clock.now() - timedelta(hours=hours)
    with app.db.transaction() as cur:
        if app.stage.reads_new:
            cur.execute(NEW, {"limit": limit})
            return [Waiting(r["number"], r["channel"], r["state"], r["state_changed_at"]) for r in cur.fetchall()]
        cur.execute(OLD, {"limit": to_wall(limit)})
        return [Waiting(r["number"], r["channel"], states.FROM_STATUS[r["status"]], from_wall(r["status_at"]))
                for r in cur.fetchall()]
