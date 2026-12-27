"""The audit log: a copy of every event that nobody can change without it showing.

Each row has the SHA-256 of the digest before it and the event's canonical JSON, internal fields and all. It is a reader
of the event log like any other, with the cursor "audit".
"""
import hashlib

from stallbook import jsonio

START = "0" * 64


def digest(before, event):
    return hashlib.sha256(before.encode("ascii") + b"\n" + event).hexdigest()


class AuditLog:
    def __init__(self, db, events):
        self.db = db
        self.events = events

    def catch_up(self):
        """Copy the events that aren't in the log yet. App.tick calls this."""
        copied = 0
        while True:
            batch = self.events.after(self.events.cursor("audit"))
            if not batch:
                return copied
            with self.db.transaction():
                last = self._last()
                for event in batch:
                    text = jsonio.canonical({"id": event.id, "type": event.type, "subject": event.subject,
                                             "occurred_at": event.occurred_at, "data": event.data})
                    last = digest(last, text)
                    self.db.execute("INSERT INTO audit_log (seq, event, digest) VALUES (?, ?, ?)",
                                    (event.seq, text.decode("utf-8"), last))
                self.events.move_cursor("audit", batch[-1].seq)
            copied += len(batch)

    def verify(self):
        """The seq of the first row that doesn't fit the one before it, or None when the chain is whole."""
        before = START
        for row in self.db.all("SELECT seq, event, digest FROM audit_log ORDER BY seq"):
            before = digest(before, row["event"].encode("utf-8"))
            if before != row["digest"]:
                return row["seq"]
        return None

    def _last(self):
        row = self.db.one("SELECT digest FROM audit_log ORDER BY seq DESC LIMIT 1")
        return row["digest"] if row else START
