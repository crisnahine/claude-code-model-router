"""Reads and writes the reviews tables."""
from contextlib import closing

from .models import Review, Report


class ReviewStore:
    table = "reviews"
    columns = ('review_id', 'product_id', 'customer_id', 'rating', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, review_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT review_id, product_id, customer_id, rating, status, updated_at FROM reviews WHERE review_id = %s", (review_id,))
            row = cur.fetchone()
        return Review(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT review_id, product_id, customer_id, rating, status, updated_at FROM reviews WHERE status = %s ORDER BY review_id LIMIT %s",
                        (status, limit))
            return [Review(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, review):
        values = tuple(getattr(review, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO reviews (review_id, product_id, customer_id, rating, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (review_id) DO UPDATE SET product_id = EXCLUDED.product_id, customer_id = EXCLUDED.customer_id, rating = EXCLUDED.rating, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return review

    def delete(self, review_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM reviews WHERE review_id = %s", (review_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM reviews GROUP BY status")
            return dict(cur.fetchall())


class ReportStore:
    table = "reports"
    columns = ('report_id', 'review_id', 'reporter_id', 'reason', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, report_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT report_id, review_id, reporter_id, reason, status, updated_at FROM reports WHERE report_id = %s", (report_id,))
            row = cur.fetchone()
        return Report(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=500):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT report_id, review_id, reporter_id, reason, status, updated_at FROM reports WHERE status = %s ORDER BY report_id LIMIT %s",
                        (status, limit))
            return [Report(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, report):
        values = tuple(getattr(report, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO reports (report_id, review_id, reporter_id, reason, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (report_id) DO UPDATE SET review_id = EXCLUDED.review_id, reporter_id = EXCLUDED.reporter_id, reason = EXCLUDED.reason, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return report

    def delete(self, report_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM reports WHERE report_id = %s", (report_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM reports GROUP BY status")
            return dict(cur.fetchall())
