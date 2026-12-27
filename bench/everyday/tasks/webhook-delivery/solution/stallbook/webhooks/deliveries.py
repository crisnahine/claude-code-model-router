"""The deliveries and their state: made from events, sent, delivered or dead (docs/webhooks.md)."""
from datetime import timedelta

from stallbook.clock import to_text
from stallbook.errors import Conflict, NotFound
from stallbook.ids import next_id
from stallbook.webhooks.signing import body_of

CURSOR = "webhooks"
INTERNAL_TYPES = ("trader.flagged", "invoice.written_off")
KEEP_DELIVERED = timedelta(days=7)
KEEP_DEAD = timedelta(days=30)

FIELDS = ("id", "endpoint_id", "event_id", "event_type", "subject", "status", "reason", "attempts", "created_at",
          "next_attempt_at", "last_attempt_at", "last_status", "finished_at")
SHOWN = f"SELECT {', '.join(FIELDS)} FROM webhook_deliveries"


def subscribed(entries, event_type):
    return any(entry == "*" or entry == event_type or entry.endswith(".*") and event_type.startswith(entry[:-1])
               for entry in entries)


class Deliveries:
    def __init__(self, db, clock, events, endpoints):
        self.db = db
        self.clock = clock
        self.events = events
        self.endpoints = endpoints

    def make(self):
        """Make the deliveries of every event that wasn't looked at yet."""
        while True:
            with self.db.transaction():
                batch = self.events.after(self.events.cursor(CURSOR))
                if not batch:
                    return
                enabled = [endpoint for endpoint in self.endpoints.all() if endpoint["enabled"]]
                for event in batch:
                    self._make_for(event, enabled)
                self.events.move_cursor(CURSOR, batch[-1].seq)

    def _make_for(self, event, endpoints):
        if event.type in INTERNAL_TYPES:
            return
        now, body = self.clock.now_text(), body_of(event)
        for endpoint in endpoints:
            if endpoint["created_at"] <= event.occurred_at and subscribed(endpoint["events"], event.type):
                self.db.execute(
                    "INSERT INTO webhook_deliveries (id, endpoint_id, seq, event_id, event_type, subject, body, status,"
                    " created_at, next_attempt_at) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)",
                    (next_id(self.db, "wd_"), endpoint["id"], event.seq, event.id, event.type, event.subject, body,
                     now, now))

    def next_to_send(self):
        """The delivery whose turn it is, or None. An earlier pending one with the same endpoint and subject is in the
        way, whether or not its own time has come."""
        row = self.db.one(
            "SELECT d.* FROM webhook_deliveries d JOIN webhook_endpoints e ON e.id = d.endpoint_id"
            " WHERE d.status = 'pending' AND e.enabled = 1 AND d.next_attempt_at <= ?"
            " AND NOT EXISTS (SELECT 1 FROM webhook_deliveries b WHERE b.status = 'pending'"
            "  AND b.endpoint_id = d.endpoint_id AND b.subject = d.subject AND b.seq < d.seq)"
            " ORDER BY d.seq, d.endpoint_id LIMIT 1", (self.clock.now_text(),))
        return dict(row) if row else None

    def delivered(self, delivery, when, status):
        with self.db.transaction():
            self._attempted(delivery, when, status)
            self._finish("id = ?", (delivery["id"],), "delivered", None)

    def failed(self, delivery, when, status, next_attempt_at):
        with self.db.transaction():
            self._attempted(delivery, when, status)
            self.db.execute("UPDATE webhook_deliveries SET next_attempt_at = ? WHERE id = ?",
                            (next_attempt_at, delivery["id"]))

    def died(self, delivery, when, status, reason):
        with self.db.transaction():
            self._attempted(delivery, when, status)
            self._finish("id = ?", (delivery["id"],), "dead", reason)

    def gone(self, delivery, when, status):
        """The endpoint answered 410: this delivery, the endpoint and all that waited for it."""
        with self.db.transaction():
            self.died(delivery, when, status, "gone")
            try:
                self.endpoints.disable(delivery["endpoint_id"], reason="gone")
            except NotFound:
                return  # somebody deleted it during the request
            self._finish("endpoint_id = ? AND status = 'pending'", (delivery["endpoint_id"],), "dead", "endpoint_gone")

    def _attempted(self, delivery, when, status):
        self.db.execute("UPDATE webhook_deliveries SET attempts = attempts + 1, tries = tries + 1, last_attempt_at = ?,"
                        " last_status = ? WHERE id = ?", (when, status, delivery["id"]))

    def _finish(self, which, values, status, reason):
        self.db.execute(f"UPDATE webhook_deliveries SET status = ?, reason = ?, finished_at = ?, next_attempt_at = NULL"
                        f" WHERE {which}", (status, reason, self.clock.now_text(), *values))

    def of_endpoint(self, endpoint_id, status=None):
        self.endpoints.get(endpoint_id)
        if status is None:
            return self._list("endpoint_id = ?", (endpoint_id,))
        return self._list("endpoint_id = ? AND status = ?", (endpoint_id, status))

    def dead(self, endpoint_id=None):
        if endpoint_id is None:
            return self._list("status = 'dead'", ())
        return self._list("status = 'dead' AND endpoint_id = ?", (endpoint_id,))

    def _list(self, where, values):
        return [dict(row) for row in self.db.all(f"{SHOWN} WHERE {where} ORDER BY id", values)]

    def replay(self, delivery_id):
        with self.db.transaction():
            found = self._list("id = ? AND status = 'dead'", (delivery_id,))
            if not found:
                raise NotFound(f"no dead letter {delivery_id}")
            try:
                self._check_enabled(found[0]["endpoint_id"])
            except NotFound:
                raise Conflict(f"endpoint {found[0]['endpoint_id']} was deleted", code="endpoint_deleted") from None
            self._revive("id = ?", (delivery_id,))
        return self._list("id = ?", (delivery_id,))[0]

    def replay_all(self, endpoint_id):
        with self.db.transaction():
            self._check_enabled(endpoint_id)
            return self._revive("endpoint_id = ? AND status = 'dead'", (endpoint_id,))

    def _check_enabled(self, endpoint_id):
        if not self.endpoints.get(endpoint_id)["enabled"]:
            raise Conflict(f"endpoint {endpoint_id} is disabled", code="endpoint_disabled")

    def _revive(self, which, values):
        return self.db.execute(
            "UPDATE webhook_deliveries SET status = 'pending', reason = NULL, finished_at = NULL, tries = 0,"
            f" next_attempt_at = ? WHERE {which}", (self.clock.now_text(), *values)).rowcount

    def prune(self):
        """Delete what was delivered over a week ago and what died over 30 days ago."""
        now = self.clock.now()
        with self.db.transaction():
            return self.db.execute(
                "DELETE FROM webhook_deliveries WHERE status = 'delivered' AND finished_at < ?"
                " OR status = 'dead' AND finished_at < ?",
                (to_text(now - KEEP_DELIVERED), to_text(now - KEEP_DEAD))).rowcount
