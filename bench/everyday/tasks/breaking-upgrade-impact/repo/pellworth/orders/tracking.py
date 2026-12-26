"""Where an order is, for the page behind the link in the confirmation mail."""
import datetime as dt
from typing import Any, Dict, Optional

from pellworth.infra import db
from pellworth.infra.caches import TRACKING
from pellworth.infra.settings import DAY, MINUTE
from pellworth.orders.models import STATES, Order


def moved(order: Order, state: str, when: dt.datetime) -> None:
    """The warehouse or the driver tells us that an order has come a step further."""
    if STATES.index(state) < STATES.index(order.state):
        raise ValueError(f"{order.number} is {order.state} already")
    order.state = state
    db.execute("UPDATE orders SET state = %s, state_since = %s WHERE id = %s", state, when, order.id)
    TRACKING.set(f"state:{order.id}", {"state": state, "since": when, "open": order.is_open()}, ttl=2 * DAY)


def where_is(order_id: str) -> Optional[Dict[str, Any]]:
    known = TRACKING.get(f"state:{order_id}")
    if known is None:
        row = db.one("SELECT state, state_since FROM orders WHERE id = %s", order_id)
        if row is None:
            return None
        known = {"state": row["state"], "since": row["state_since"], "open": row["state"] != STATES[-1]}
    return known


def expect_at(order: Order, arrival: dt.datetime) -> None:
    """The driver's own estimate. It is worth nothing after half an hour."""
    TRACKING.set(f"eta:{order.id}", arrival.isoformat(timespec="minutes"), ttl=30 * MINUTE)


def follow(order: Order) -> None:
    """The customer has the page open and wants to see the van move."""
    TRACKING.set(str(order.id), True, ttl=5 * MINUTE)


def is_followed(order: Order) -> bool:
    """Whether the van should send its position every ten seconds instead of every two minutes."""
    return order.is_open() and TRACKING.exists(order.id)
