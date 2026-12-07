"""Reads and writes the invoicing tables."""
from contextlib import closing

from .models import Invoice, Reminder


class InvoiceStore:
    table = "invoices"
    columns = ('invoice_id', 'account_id', 'total_cents', 'currency', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, invoice_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT invoice_id, account_id, total_cents, currency, status, updated_at FROM invoices WHERE invoice_id = %s", (invoice_id,))
            row = cur.fetchone()
        return Invoice(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT invoice_id, account_id, total_cents, currency, status, updated_at FROM invoices WHERE status = %s ORDER BY invoice_id LIMIT %s",
                        (status, limit))
            return [Invoice(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, invoice):
        values = tuple(getattr(invoice, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO invoices (invoice_id, account_id, total_cents, currency, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (invoice_id) DO UPDATE SET account_id = EXCLUDED.account_id, total_cents = EXCLUDED.total_cents, currency = EXCLUDED.currency, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return invoice

    def delete(self, invoice_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM invoices WHERE invoice_id = %s", (invoice_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM invoices GROUP BY status")
            return dict(cur.fetchall())


class ReminderStore:
    table = "reminders"
    columns = ('reminder_id', 'invoice_id', 'channel', 'attempt', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, reminder_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT reminder_id, invoice_id, channel, attempt, status, updated_at FROM reminders WHERE reminder_id = %s", (reminder_id,))
            row = cur.fetchone()
        return Reminder(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT reminder_id, invoice_id, channel, attempt, status, updated_at FROM reminders WHERE status = %s ORDER BY reminder_id LIMIT %s",
                        (status, limit))
            return [Reminder(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, reminder):
        values = tuple(getattr(reminder, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO reminders (reminder_id, invoice_id, channel, attempt, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (reminder_id) DO UPDATE SET invoice_id = EXCLUDED.invoice_id, channel = EXCLUDED.channel, attempt = EXCLUDED.attempt, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return reminder

    def delete(self, reminder_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM reminders WHERE reminder_id = %s", (reminder_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM reminders GROUP BY status")
            return dict(cur.fetchall())
