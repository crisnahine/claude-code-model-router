"""Reads and writes the recommendations tables."""
from contextlib import closing

from .models import Feed, Experiment


class FeedStore:
    table = "feeds"
    columns = ('feed_id', 'customer_id', 'slot', 'size', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, feed_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT feed_id, customer_id, slot, size, status, updated_at FROM feeds WHERE feed_id = %s", (feed_id,))
            row = cur.fetchone()
        return Feed(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT feed_id, customer_id, slot, size, status, updated_at FROM feeds WHERE status = %s ORDER BY feed_id LIMIT %s",
                        (status, limit))
            return [Feed(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, feed):
        values = tuple(getattr(feed, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO feeds (feed_id, customer_id, slot, size, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (feed_id) DO UPDATE SET customer_id = EXCLUDED.customer_id, slot = EXCLUDED.slot, size = EXCLUDED.size, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return feed

    def delete(self, feed_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM feeds WHERE feed_id = %s", (feed_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM feeds GROUP BY status")
            return dict(cur.fetchall())


class ExperimentStore:
    table = "experiments"
    columns = ('experiment_id', 'name', 'variant', 'traffic', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, experiment_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT experiment_id, name, variant, traffic, status, updated_at FROM experiments WHERE experiment_id = %s", (experiment_id,))
            row = cur.fetchone()
        return Experiment(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT experiment_id, name, variant, traffic, status, updated_at FROM experiments WHERE status = %s ORDER BY experiment_id LIMIT %s",
                        (status, limit))
            return [Experiment(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, experiment):
        values = tuple(getattr(experiment, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO experiments (experiment_id, name, variant, traffic, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (experiment_id) DO UPDATE SET name = EXCLUDED.name, variant = EXCLUDED.variant, traffic = EXCLUDED.traffic, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return experiment

    def delete(self, experiment_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM experiments WHERE experiment_id = %s", (experiment_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM experiments GROUP BY status")
            return dict(cur.fetchall())
