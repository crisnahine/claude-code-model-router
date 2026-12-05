"""Reads and writes the billing tables."""
from contextlib import closing

from .models import Charge, Credit


class ChargeStore:
    table = "charges"
    columns = ('charge_id', 'account_id', 'amount_cents', 'currency', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, charge_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT charge_id, account_id, amount_cents, currency, status, updated_at FROM charges WHERE charge_id = %s", (charge_id,))
            row = cur.fetchone()
        return Charge(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=500):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT charge_id, account_id, amount_cents, currency, status, updated_at FROM charges WHERE status = %s ORDER BY charge_id LIMIT %s",
                        (status, limit))
            return [Charge(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, charge):
        values = tuple(getattr(charge, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO charges (charge_id, account_id, amount_cents, currency, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (charge_id) DO UPDATE SET account_id = EXCLUDED.account_id, amount_cents = EXCLUDED.amount_cents, currency = EXCLUDED.currency, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return charge

    def delete(self, charge_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM charges WHERE charge_id = %s", (charge_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM charges GROUP BY status")
            return dict(cur.fetchall())


class CreditStore:
    table = "credits"
    columns = ('credit_id', 'account_id', 'amount_cents', 'reason', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, credit_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT credit_id, account_id, amount_cents, reason, status, updated_at FROM credits WHERE credit_id = %s", (credit_id,))
            row = cur.fetchone()
        return Credit(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=500):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT credit_id, account_id, amount_cents, reason, status, updated_at FROM credits WHERE status = %s ORDER BY credit_id LIMIT %s",
                        (status, limit))
            return [Credit(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, credit):
        values = tuple(getattr(credit, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO credits (credit_id, account_id, amount_cents, reason, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (credit_id) DO UPDATE SET account_id = EXCLUDED.account_id, amount_cents = EXCLUDED.amount_cents, reason = EXCLUDED.reason, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return credit

    def delete(self, credit_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM credits WHERE credit_id = %s", (credit_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM credits GROUP BY status")
            return dict(cur.fetchall())
