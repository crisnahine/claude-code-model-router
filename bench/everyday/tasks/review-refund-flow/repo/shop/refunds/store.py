"""Refunds in the database."""
import dataclasses
import datetime as dt
from typing import Optional

from shop import clock
from shop.errors import NotFound
from shop.refunds.amounts import Part

AWAITING_APPROVAL, REJECTED = "awaiting_approval", "rejected"
PROCESSING, SUCCEEDED, FAILED = "processing", "succeeded", "failed"

# A refund in one of these has its units and its shipping charge.
_TAKING = "('processing', 'succeeded')"


@dataclasses.dataclass(frozen=True)
class Refund:
    id: int
    order_id: int
    status: str
    amount: int
    shipping: int
    currency: str
    reason: str
    requested_by: str
    decided_by: Optional[str]
    created_at: dt.datetime
    settled_at: Optional[dt.datetime]
    parts: tuple


def create(conn, order, quote, status, requested_by, reason):
    """Writes down a new refund and returns its id. The caller is inside a transaction."""
    refund_id = conn.execute(
        "INSERT INTO refunds (order_id, status, amount, shipping, currency, reason, requested_by, created_at)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (order.id, status, quote.total, quote.shipping, order.currency, reason, requested_by,
         clock.to_text(clock.now())),
    ).lastrowid
    conn.executemany(
        "INSERT INTO refund_lines (refund_id, line_id, quantity, amount) VALUES (?, ?, ?, ?)",
        [(refund_id, part.line_id, part.quantity, part.amount) for part in quote.parts],
    )
    return refund_id


def load(conn, refund_id):
    row = conn.execute("SELECT * FROM refunds WHERE id = ?", (refund_id,)).fetchone()
    if row is None:
        raise NotFound(f"no refund {refund_id}")
    parts = conn.execute(
        "SELECT line_id, quantity, amount FROM refund_lines WHERE refund_id = ? ORDER BY line_id", (refund_id,)
    )
    return Refund(
        id=row["id"],
        order_id=row["order_id"],
        status=row["status"],
        amount=row["amount"],
        shipping=row["shipping"],
        currency=row["currency"],
        reason=row["reason"],
        requested_by=row["requested_by"],
        decided_by=row["decided_by"],
        created_at=clock.from_text(row["created_at"]),
        settled_at=clock.from_text(row["settled_at"]),
        parts=tuple(Part(*part) for part in parts),
    )


def of_order(conn, order_id):
    """The order's refunds, oldest first."""
    rows = conn.execute("SELECT id FROM refunds WHERE order_id = ? ORDER BY id", (order_id,)).fetchall()
    return [load(conn, row["id"]) for row in rows]


def taken(conn, order_id):
    """What the order's refunds have taken so far: ({line id: units}, shipping)."""
    units = conn.execute(
        "SELECT rl.line_id, SUM(rl.quantity) FROM refund_lines rl JOIN refunds r ON r.id = rl.refund_id"
        f" WHERE r.order_id = ? AND r.status IN {_TAKING} GROUP BY rl.line_id",
        (order_id,),
    )
    shipping = conn.execute(
        f"SELECT COALESCE(SUM(shipping), 0) FROM refunds WHERE order_id = ? AND status IN {_TAKING}", (order_id,)
    )
    return dict(tuple(row) for row in units), shipping.fetchone()[0]


def units_given_back(conn, order_id):
    """How many units of the order are in refunds that succeeded."""
    row = conn.execute(
        "SELECT COALESCE(SUM(rl.quantity), 0) FROM refund_lines rl JOIN refunds r ON r.id = rl.refund_id"
        " WHERE r.order_id = ? AND r.status = 'succeeded'",
        (order_id,),
    ).fetchone()
    return row[0]


def set_status(conn, refund_id, status):
    settled_at = clock.to_text(clock.now()) if status == SUCCEEDED else None
    conn.execute("UPDATE refunds SET status = ?, settled_at = ? WHERE id = ?", (status, settled_at, refund_id))


def decide(conn, refund_id, status, decided_by):
    """Takes a refund out of awaiting_approval. False when it isn't in there."""
    done = conn.execute(
        "UPDATE refunds SET status = ?, decided_by = ?, decided_at = ? WHERE id = ? AND status = 'awaiting_approval'",
        (status, decided_by, clock.to_text(clock.now()), refund_id),
    )
    return done.rowcount == 1
