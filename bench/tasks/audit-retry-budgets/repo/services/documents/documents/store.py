"""Reads and writes the documents tables."""
from contextlib import closing

from .models import Document, Template


class DocumentStore:
    table = "documents"
    columns = ('document_id', 'account_id', 'kind', 'size_bytes', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, document_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT document_id, account_id, kind, size_bytes, status, updated_at FROM documents WHERE document_id = %s", (document_id,))
            row = cur.fetchone()
        return Document(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT document_id, account_id, kind, size_bytes, status, updated_at FROM documents WHERE status = %s ORDER BY document_id LIMIT %s",
                        (status, limit))
            return [Document(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, document):
        values = tuple(getattr(document, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO documents (document_id, account_id, kind, size_bytes, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (document_id) DO UPDATE SET account_id = EXCLUDED.account_id, kind = EXCLUDED.kind, size_bytes = EXCLUDED.size_bytes, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return document

    def delete(self, document_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM documents WHERE document_id = %s", (document_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM documents GROUP BY status")
            return dict(cur.fetchall())


class TemplateStore:
    table = "templates"
    columns = ('template_id', 'name', 'locale', 'version', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, template_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT template_id, name, locale, version, status, updated_at FROM templates WHERE template_id = %s", (template_id,))
            row = cur.fetchone()
        return Template(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT template_id, name, locale, version, status, updated_at FROM templates WHERE status = %s ORDER BY template_id LIMIT %s",
                        (status, limit))
            return [Template(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, template):
        values = tuple(getattr(template, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO templates (template_id, name, locale, version, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (template_id) DO UPDATE SET name = EXCLUDED.name, locale = EXCLUDED.locale, version = EXCLUDED.version, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return template

    def delete(self, template_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM templates WHERE template_id = %s", (template_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM templates GROUP BY status")
            return dict(cur.fetchall())
