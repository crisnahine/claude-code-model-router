"""Reads and writes the tax tables."""
from contextlib import closing

from .models import Rate, Filing


class RateStore:
    table = "rates"
    columns = ('rate_id', 'country', 'region', 'percent', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, rate_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT rate_id, country, region, percent, status, updated_at FROM rates WHERE rate_id = %s", (rate_id,))
            row = cur.fetchone()
        return Rate(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT rate_id, country, region, percent, status, updated_at FROM rates WHERE status = %s ORDER BY rate_id LIMIT %s",
                        (status, limit))
            return [Rate(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, rate):
        values = tuple(getattr(rate, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO rates (rate_id, country, region, percent, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (rate_id) DO UPDATE SET country = EXCLUDED.country, region = EXCLUDED.region, percent = EXCLUDED.percent, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return rate

    def delete(self, rate_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM rates WHERE rate_id = %s", (rate_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM rates GROUP BY status")
            return dict(cur.fetchall())


class FilingStore:
    table = "filings"
    columns = ('filing_id', 'country', 'period', 'total_cents', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, filing_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT filing_id, country, period, total_cents, status, updated_at FROM filings WHERE filing_id = %s", (filing_id,))
            row = cur.fetchone()
        return Filing(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=500):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT filing_id, country, period, total_cents, status, updated_at FROM filings WHERE status = %s ORDER BY filing_id LIMIT %s",
                        (status, limit))
            return [Filing(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, filing):
        values = tuple(getattr(filing, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO filings (filing_id, country, period, total_cents, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (filing_id) DO UPDATE SET country = EXCLUDED.country, period = EXCLUDED.period, total_cents = EXCLUDED.total_cents, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return filing

    def delete(self, filing_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM filings WHERE filing_id = %s", (filing_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM filings GROUP BY status")
            return dict(cur.fetchall())
