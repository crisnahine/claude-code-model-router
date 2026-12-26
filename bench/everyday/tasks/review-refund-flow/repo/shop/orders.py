"""Orders, from the basket to the doorstep. docs/orders.md has the states."""
import dataclasses
import datetime as dt
from typing import Optional

from shop import catalog, clock, ledger, pricing, stock
from shop.db import transaction
from shop.errors import BadRequest, Conflict, NotFound


@dataclasses.dataclass(frozen=True)
class Line:
    id: int
    sku: str
    title: str
    quantity: int
    paid: int


@dataclasses.dataclass(frozen=True)
class Order:
    id: int
    customer_id: int
    status: str
    currency: str
    shipping_paid: int
    charge_ref: Optional[str]
    placed_at: dt.datetime
    dispatched_at: Optional[dt.datetime]
    delivered_at: Optional[dt.datetime]
    lines: tuple

    @property
    def goods(self):
        return sum(line.paid for line in self.lines)

    @property
    def total(self):
        return self.goods + self.shipping_paid


def place(conn, customer_id, basket, currency, service="standard", discount=None):
    """Places an order for a basket of (sku, quantity) and returns its id. Opens a transaction."""
    if not basket:
        raise BadRequest("the basket is empty")
    if any(quantity < 1 for _, quantity in basket) or len({sku for sku, _ in basket}) != len(basket):
        raise BadRequest("each product once, with one unit or more")
    products = [catalog.find(conn, sku) for sku, _ in basket]
    if any(product.currency != currency for product in products):
        raise BadRequest("one order has one currency")
    prices = [product.price * quantity for product, (_, quantity) in zip(products, basket)]
    paid = pricing.lines_after(discount, prices)
    charge = pricing.shipping(sum(paid), currency, service)
    with transaction(conn):
        order_id = conn.execute(
            "INSERT INTO orders (customer_id, status, currency, shipping_paid, placed_at) VALUES (?, 'new', ?, ?, ?)",
            (customer_id, currency, charge, clock.to_text(clock.now())),
        ).lastrowid
        conn.executemany(
            "INSERT INTO order_lines (order_id, sku, title, quantity, paid) VALUES (?, ?, ?, ?, ?)",
            [(order_id, p.sku, p.title, quantity, amount) for p, (_, quantity), amount in zip(products, basket, paid)],
        )
    return order_id


def load(conn, order_id):
    row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if row is None:
        raise NotFound(f"no order {order_id}")
    lines = conn.execute(
        "SELECT id, sku, title, quantity, paid FROM order_lines WHERE order_id = ? ORDER BY id", (order_id,)
    )
    return Order(
        id=row["id"],
        customer_id=row["customer_id"],
        status=row["status"],
        currency=row["currency"],
        shipping_paid=row["shipping_paid"],
        charge_ref=row["charge_ref"],
        placed_at=clock.from_text(row["placed_at"]),
        dispatched_at=clock.from_text(row["dispatched_at"]),
        delivered_at=clock.from_text(row["delivered_at"]),
        lines=tuple(Line(*line) for line in lines),
    )


def _advance(conn, order_id, before, after, **times):
    """Moves an order from one state to the next. Refuses when it isn't in the first."""
    sets = "".join(f", {name} = ?" for name in times)
    done = conn.execute(
        f"UPDATE orders SET status = ?{sets} WHERE id = ? AND status = ?",
        (after, *(clock.to_text(moment) for moment in times.values()), order_id, before),
    )
    if done.rowcount == 0:
        raise Conflict(f"order {order_id} is {load(conn, order_id).status}, not {before}")


def mark_paid(conn, order_id, charge_ref):
    """Books a payment and takes the goods off the shelf. Opens a transaction."""
    with transaction(conn):
        _advance(conn, order_id, "new", "paid")
        conn.execute("UPDATE orders SET charge_ref = ? WHERE id = ?", (charge_ref, order_id))
        order = load(conn, order_id)
        for line in order.lines:
            stock.take(conn, line.sku, line.quantity, f"order-{order_id}")
        ledger.post(
            conn,
            f"order-{order_id}",
            order.currency,
            {"bank:paywick": order.total, "sales:goods": -order.goods, "sales:shipping": -order.shipping_paid},
        )


def request_cancel(conn, order_id):
    _advance(conn, order_id, "paid", "cancel_requested")


def mark_cancelled(conn, order_id):
    _advance(conn, order_id, "cancel_requested", "cancelled")


def mark_dispatched(conn, order_id):
    _advance(conn, order_id, "paid", "dispatched", dispatched_at=clock.now())


def mark_delivered(conn, order_id):
    _advance(conn, order_id, "dispatched", "delivered", delivered_at=clock.now())


def mark_refunded(conn, order_id):
    conn.execute("UPDATE orders SET status = 'refunded' WHERE id = ?", (order_id,))


def in_status(conn, status):
    """Ids of the orders in a state, oldest first."""
    return [row["id"] for row in conn.execute("SELECT id FROM orders WHERE status = ? ORDER BY placed_at, id", (status,))]


def of_customer(conn, customer_id):
    rows = conn.execute("SELECT id FROM orders WHERE customer_id = ? ORDER BY placed_at DESC, id DESC", (customer_id,))
    return [load(conn, row["id"]) for row in rows.fetchall()]
