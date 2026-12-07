"""Reads and writes the orders tables."""
from contextlib import closing

from .models import Order, Rma


class OrderStore:
    table = "orders"
    columns = ('order_id', 'customer_id', 'total_cents', 'currency', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, order_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT order_id, customer_id, total_cents, currency, status, updated_at FROM orders WHERE order_id = %s", (order_id,))
            row = cur.fetchone()
        return Order(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT order_id, customer_id, total_cents, currency, status, updated_at FROM orders WHERE status = %s ORDER BY order_id LIMIT %s",
                        (status, limit))
            return [Order(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, order):
        values = tuple(getattr(order, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO orders (order_id, customer_id, total_cents, currency, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (order_id) DO UPDATE SET customer_id = EXCLUDED.customer_id, total_cents = EXCLUDED.total_cents, currency = EXCLUDED.currency, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return order

    def delete(self, order_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM orders WHERE order_id = %s", (order_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM orders GROUP BY status")
            return dict(cur.fetchall())


class RmaStore:
    table = "rmas"
    columns = ('rma_id', 'order_id', 'reason', 'items', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, rma_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT rma_id, order_id, reason, items, status, updated_at FROM rmas WHERE rma_id = %s", (rma_id,))
            row = cur.fetchone()
        return Rma(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT rma_id, order_id, reason, items, status, updated_at FROM rmas WHERE status = %s ORDER BY rma_id LIMIT %s",
                        (status, limit))
            return [Rma(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, rma):
        values = tuple(getattr(rma, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO rmas (rma_id, order_id, reason, items, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (rma_id) DO UPDATE SET order_id = EXCLUDED.order_id, reason = EXCLUDED.reason, items = EXCLUDED.items, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return rma

    def delete(self, rma_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM rmas WHERE rma_id = %s", (rma_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM rmas GROUP BY status")
            return dict(cur.fetchall())
