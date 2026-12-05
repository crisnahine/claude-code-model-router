"""Reads and writes the ledger tables."""
from contextlib import closing

from .models import Entry, Period


class EntryStore:
    table = "entries"
    columns = ('entry_id', 'account_id', 'amount_cents', 'currency', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, entry_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT entry_id, account_id, amount_cents, currency, status, updated_at FROM entries WHERE entry_id = %s", (entry_id,))
            row = cur.fetchone()
        return Entry(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=500):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT entry_id, account_id, amount_cents, currency, status, updated_at FROM entries WHERE status = %s ORDER BY entry_id LIMIT %s",
                        (status, limit))
            return [Entry(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, entry):
        values = tuple(getattr(entry, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO entries (entry_id, account_id, amount_cents, currency, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (entry_id) DO UPDATE SET account_id = EXCLUDED.account_id, amount_cents = EXCLUDED.amount_cents, currency = EXCLUDED.currency, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return entry

    def delete(self, entry_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM entries WHERE entry_id = %s", (entry_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM entries GROUP BY status")
            return dict(cur.fetchall())


class PeriodStore:
    table = "periods"
    columns = ('period_id', 'month', 'closed_by', 'entries', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, period_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT period_id, month, closed_by, entries, status, updated_at FROM periods WHERE period_id = %s", (period_id,))
            row = cur.fetchone()
        return Period(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=500):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT period_id, month, closed_by, entries, status, updated_at FROM periods WHERE status = %s ORDER BY period_id LIMIT %s",
                        (status, limit))
            return [Period(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, period):
        values = tuple(getattr(period, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO periods (period_id, month, closed_by, entries, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (period_id) DO UPDATE SET month = EXCLUDED.month, closed_by = EXCLUDED.closed_by, entries = EXCLUDED.entries, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return period

    def delete(self, period_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM periods WHERE period_id = %s", (period_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM periods GROUP BY status")
            return dict(cur.fetchall())
