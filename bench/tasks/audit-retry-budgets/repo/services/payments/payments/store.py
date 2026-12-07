"""Reads and writes the payments tables."""
from contextlib import closing

from .models import Payment, Payout


class PaymentStore:
    table = "payments"
    columns = ('payment_id', 'order_id', 'amount_cents', 'currency', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, payment_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT payment_id, order_id, amount_cents, currency, status, updated_at FROM payments WHERE payment_id = %s", (payment_id,))
            row = cur.fetchone()
        return Payment(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT payment_id, order_id, amount_cents, currency, status, updated_at FROM payments WHERE status = %s ORDER BY payment_id LIMIT %s",
                        (status, limit))
            return [Payment(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, payment):
        values = tuple(getattr(payment, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO payments (payment_id, order_id, amount_cents, currency, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (payment_id) DO UPDATE SET order_id = EXCLUDED.order_id, amount_cents = EXCLUDED.amount_cents, currency = EXCLUDED.currency, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return payment

    def delete(self, payment_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM payments WHERE payment_id = %s", (payment_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM payments GROUP BY status")
            return dict(cur.fetchall())


class PayoutStore:
    table = "payouts"
    columns = ('payout_id', 'merchant_id', 'amount_cents', 'currency', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, payout_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT payout_id, merchant_id, amount_cents, currency, status, updated_at FROM payouts WHERE payout_id = %s", (payout_id,))
            row = cur.fetchone()
        return Payout(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT payout_id, merchant_id, amount_cents, currency, status, updated_at FROM payouts WHERE status = %s ORDER BY payout_id LIMIT %s",
                        (status, limit))
            return [Payout(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, payout):
        values = tuple(getattr(payout, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO payouts (payout_id, merchant_id, amount_cents, currency, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (payout_id) DO UPDATE SET merchant_id = EXCLUDED.merchant_id, amount_cents = EXCLUDED.amount_cents, currency = EXCLUDED.currency, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return payout

    def delete(self, payout_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM payouts WHERE payout_id = %s", (payout_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM payouts GROUP BY status")
            return dict(cur.fetchall())
