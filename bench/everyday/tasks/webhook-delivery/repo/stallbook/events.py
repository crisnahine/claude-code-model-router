"""The event log: what happened, in order. docs/events.md is the catalogue.

A service records an event in the same transaction as the change it tells of, so there is never one without the other.
Readers of the log each keep a cursor: the seq of the last event they are done with.
"""
import json
from dataclasses import dataclass

from stallbook import jsonio
from stallbook.ids import next_id

TYPES = (
    "booking.held",
    "booking.confirmed",
    "booking.moved",
    "booking.cancelled",
    "booking.expired",
    "invoice.issued",
    "invoice.paid",
    "invoice.payment.failed",
    "invoice.refunded",
    "invoice.written_off",
    "market.closed",
    "trader.registered",
    "trader.flagged",
)


@dataclass(frozen=True)
class Event:
    seq: int
    id: str
    type: str
    subject: str
    occurred_at: str
    data: dict


class EventLog:
    def __init__(self, db, clock):
        self.db = db
        self.clock = clock

    def record(self, type, subject, data):
        """Add an event. `subject` is "kind:ID" of the thing it is about; docs/events.md says which."""
        if type not in TYPES:
            raise ValueError(f"unknown event type {type!r}")
        with self.db.transaction():
            event_id = next_id(self.db, "ev_")
            self.db.execute(
                "INSERT INTO events (id, type, subject, occurred_at, data) VALUES (?, ?, ?, ?, ?)",
                (event_id, type, subject, self.clock.now_text(), jsonio.canonical(data).decode("utf-8")))
        return event_id

    def after(self, seq, limit=500):
        """Up to `limit` events that come after this seq, oldest first."""
        rows = self.db.all("SELECT * FROM events WHERE seq > ? ORDER BY seq LIMIT ?", (seq, limit))
        return [self._event(row) for row in rows]

    def get(self, event_id):
        row = self.db.one("SELECT * FROM events WHERE id = ?", (event_id,))
        return self._event(row) if row else None

    def cursor(self, name):
        row = self.db.one("SELECT seq FROM cursors WHERE name = ?", (name,))
        return row["seq"] if row else 0

    def move_cursor(self, name, seq):
        with self.db.transaction():
            self.db.execute("INSERT OR IGNORE INTO cursors (name, seq) VALUES (?, 0)", (name,))
            self.db.execute("UPDATE cursors SET seq = ? WHERE name = ? AND seq < ?", (seq, name, seq))

    def slowest_cursor(self):
        """The seq that every reader has passed."""
        return self.db.one("SELECT COALESCE(MIN(seq), 0) AS seq FROM cursors")["seq"]

    @staticmethod
    def _event(row):
        return Event(row["seq"], row["id"], row["type"], row["subject"], row["occurred_at"], json.loads(row["data"]))
