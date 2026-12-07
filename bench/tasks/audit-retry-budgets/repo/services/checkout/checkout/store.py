"""Reads and writes the checkout tables."""
from contextlib import closing

from .models import Cart, Session


class CartStore:
    table = "carts"
    columns = ('cart_id', 'customer_id', 'currency', 'total_cents', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, cart_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT cart_id, customer_id, currency, total_cents, status, updated_at FROM carts WHERE cart_id = %s", (cart_id,))
            row = cur.fetchone()
        return Cart(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT cart_id, customer_id, currency, total_cents, status, updated_at FROM carts WHERE status = %s ORDER BY cart_id LIMIT %s",
                        (status, limit))
            return [Cart(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, cart):
        values = tuple(getattr(cart, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO carts (cart_id, customer_id, currency, total_cents, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (cart_id) DO UPDATE SET customer_id = EXCLUDED.customer_id, currency = EXCLUDED.currency, total_cents = EXCLUDED.total_cents, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return cart

    def delete(self, cart_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM carts WHERE cart_id = %s", (cart_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM carts GROUP BY status")
            return dict(cur.fetchall())


class SessionStore:
    table = "sessions"
    columns = ('session_id', 'cart_id', 'customer_id', 'step', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, session_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT session_id, cart_id, customer_id, step, status, updated_at FROM sessions WHERE session_id = %s", (session_id,))
            row = cur.fetchone()
        return Session(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT session_id, cart_id, customer_id, step, status, updated_at FROM sessions WHERE status = %s ORDER BY session_id LIMIT %s",
                        (status, limit))
            return [Session(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, session):
        values = tuple(getattr(session, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO sessions (session_id, cart_id, customer_id, step, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (session_id) DO UPDATE SET cart_id = EXCLUDED.cart_id, customer_id = EXCLUDED.customer_id, step = EXCLUDED.step, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return session

    def delete(self, session_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM sessions WHERE session_id = %s", (session_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM sessions GROUP BY status")
            return dict(cur.fetchall())
