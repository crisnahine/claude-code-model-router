"""Reads and writes the notifications tables."""
from contextlib import closing

from .models import Message, Preference


class MessageStore:
    table = "messages"
    columns = ('message_id', 'recipient', 'channel', 'template', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, message_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT message_id, recipient, channel, template, status, updated_at FROM messages WHERE message_id = %s", (message_id,))
            row = cur.fetchone()
        return Message(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=50):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT message_id, recipient, channel, template, status, updated_at FROM messages WHERE status = %s ORDER BY message_id LIMIT %s",
                        (status, limit))
            return [Message(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, message):
        values = tuple(getattr(message, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO messages (message_id, recipient, channel, template, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (message_id) DO UPDATE SET recipient = EXCLUDED.recipient, channel = EXCLUDED.channel, template = EXCLUDED.template, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return message

    def delete(self, message_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM messages WHERE message_id = %s", (message_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM messages GROUP BY status")
            return dict(cur.fetchall())


class PreferenceStore:
    table = "preferences"
    columns = ('preference_id', 'customer_id', 'channel', 'opted_in', 'status', 'updated_at')

    def __init__(self, db):
        self.db = db

    def get(self, preference_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT preference_id, customer_id, channel, opted_in, status, updated_at FROM preferences WHERE preference_id = %s", (preference_id,))
            row = cur.fetchone()
        return Preference(**dict(zip(self.columns, row))) if row else None

    def list_by_status(self, status, limit=100):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT preference_id, customer_id, channel, opted_in, status, updated_at FROM preferences WHERE status = %s ORDER BY preference_id LIMIT %s",
                        (status, limit))
            return [Preference(**dict(zip(self.columns, row))) for row in cur.fetchall()]

    def save(self, preference):
        values = tuple(getattr(preference, c) for c in self.columns)
        with closing(self.db.cursor()) as cur:
            cur.execute("INSERT INTO preferences (preference_id, customer_id, channel, opted_in, status, updated_at) VALUES (%s, %s, %s, %s, %s, %s) "
                        "ON CONFLICT (preference_id) DO UPDATE SET customer_id = EXCLUDED.customer_id, channel = EXCLUDED.channel, opted_in = EXCLUDED.opted_in, status = EXCLUDED.status, updated_at = EXCLUDED.updated_at", values)
        self.db.commit()
        return preference

    def delete(self, preference_id):
        with closing(self.db.cursor()) as cur:
            cur.execute("DELETE FROM preferences WHERE preference_id = %s", (preference_id,))
            deleted = cur.rowcount
        self.db.commit()
        return deleted == 1

    def count_by_status(self):
        with closing(self.db.cursor()) as cur:
            cur.execute("SELECT status, COUNT(*) FROM preferences GROUP BY status")
            return dict(cur.fetchall())
