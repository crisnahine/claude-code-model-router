"""Reads and writes the search tables."""
from contextlib import closing

from .models import Query, Synonym


class QueryStore:
    table = "queries"
    columns = ('query_id', 'text', 'locale', 'page', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, query_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT query_id, text, locale, page, status, updated_at FROM queries WHERE query_id = %s", (query_id,))
            row = cur.fetchone()
        return Query(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT query_id, text, locale, page, status, updated_at FROM queries WHERE status = %s ORDER BY query_id LIMIT %s",
                        (status, limit))
            return [Query(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, query):
        values = tuple(getattr(query, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO queries (query_id, text, locale, page, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (query_id) DO UPDATE SET text = EXCLUDED.text, locale = EXCLUDED.locale, page = EXCLUDED.page, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return query

    def delete(self, query_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM queries WHERE query_id = %s", (query_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM queries GROUP BY status")
            return dict(cur.fetchall())


class SynonymStore:
    table = "synonyms"
    columns = ('synonym_id', 'term', 'locale', 'weight', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, synonym_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT synonym_id, term, locale, weight, status, updated_at FROM synonyms WHERE synonym_id = %s", (synonym_id,))
            row = cur.fetchone()
        return Synonym(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=500):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT synonym_id, term, locale, weight, status, updated_at FROM synonyms WHERE status = %s ORDER BY synonym_id LIMIT %s",
                        (status, limit))
            return [Synonym(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, synonym):
        values = tuple(getattr(synonym, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO synonyms (synonym_id, term, locale, weight, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (synonym_id) DO UPDATE SET term = EXCLUDED.term, locale = EXCLUDED.locale, weight = EXCLUDED.weight, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return synonym

    def delete(self, synonym_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM synonyms WHERE synonym_id = %s", (synonym_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM synonyms GROUP BY status")
            return dict(cur.fetchall())
