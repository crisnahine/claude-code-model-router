"""Reads and writes the fraud tables."""
from contextlib import closing

from .models import Assessment, Case


class AssessmentStore:
    table = "assessments"
    columns = ('assessment_id', 'order_id', 'score', 'decision', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, assessment_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT assessment_id, order_id, score, decision, status, updated_at FROM assessments WHERE assessment_id = %s", (assessment_id,))
            row = cur.fetchone()
        return Assessment(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT assessment_id, order_id, score, decision, status, updated_at FROM assessments WHERE status = %s ORDER BY assessment_id LIMIT %s",
                        (status, limit))
            return [Assessment(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, assessment):
        values = tuple(getattr(assessment, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO assessments (assessment_id, order_id, score, decision, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (assessment_id) DO UPDATE SET order_id = EXCLUDED.order_id, score = EXCLUDED.score, decision = EXCLUDED.decision, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return assessment

    def delete(self, assessment_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM assessments WHERE assessment_id = %s", (assessment_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM assessments GROUP BY status")
            return dict(cur.fetchall())


class CaseStore:
    table = "cases"
    columns = ('case_id', 'order_id', 'analyst', 'priority', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, case_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT case_id, order_id, analyst, priority, status, updated_at FROM cases WHERE case_id = %s", (case_id,))
            row = cur.fetchone()
        return Case(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT case_id, order_id, analyst, priority, status, updated_at FROM cases WHERE status = %s ORDER BY case_id LIMIT %s",
                        (status, limit))
            return [Case(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, case):
        values = tuple(getattr(case, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO cases (case_id, order_id, analyst, priority, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (case_id) DO UPDATE SET order_id = EXCLUDED.order_id, analyst = EXCLUDED.analyst, priority = EXCLUDED.priority, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return case

    def delete(self, case_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM cases WHERE case_id = %s", (case_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM cases GROUP BY status")
            return dict(cur.fetchall())
