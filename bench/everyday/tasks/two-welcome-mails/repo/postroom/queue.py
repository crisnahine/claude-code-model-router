"""The mails that are to go out (docs/queue.md)."""
MAX_TRIES = 8
HOLD_FOR = 600
READY = "((state = 'ready' AND ready_at <= ?) OR (state = 'held' AND held_until <= ?))"


class Queue:
    def __init__(self, db, clock):
        self.db, self.clock = db, clock

    def put(self, kind: str, email: str, subject: str, text: str, useless_after=None) -> int:
        """Puts a mail in the queue and gives its ID."""
        now = self.clock.now()
        with self.db.transaction():
            self.db.run("INSERT INTO mails (kind, email, subject, text, queued_at, ready_at, useless_after)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?)", kind, email, subject, text, now, now, useless_after)
            return self.db.one("SELECT last_insert_rowid() AS id")["id"]

    def take(self, worker: str, limit: int) -> list:
        """Holds the oldest mails that are ready, for this worker, and gives them."""
        now = self.clock.now()
        with self.db.transaction():
            self.db.run(f"UPDATE mails SET state = 'buried', reason = 'tries used up', ended_at = ?, held_by = NULL,"
                        f" held_until = NULL WHERE tries >= ? AND {READY}", now, MAX_TRIES, now, now)
            found = self.db.rows(f"SELECT id FROM mails WHERE {READY} ORDER BY queued_at, id LIMIT ?", now, now, limit)
            for mail in found:
                self.db.run("UPDATE mails SET state = 'held', held_by = ?, held_until = ?, tries = tries + 1 WHERE id = ?",
                            worker, now + HOLD_FOR, mail["id"])
            return [self.get(mail["id"]) for mail in found]

    def renew(self, worker: str) -> None:
        """Makes the holds of this worker last 10 minutes from now. One that has run out is not renewed."""
        now = self.clock.now()
        self.db.run("UPDATE mails SET held_until = ? WHERE state = 'held' AND held_by = ? AND held_until > ?",
                    now + HOLD_FOR, worker, now)

    def end(self, mail_id: int, state: str, reason=None) -> None:
        """The mail has come to its end: sent, buried, expired or skipped."""
        self.db.run("UPDATE mails SET state = ?, reason = ?, ended_at = ?, held_by = NULL, held_until = NULL WHERE id = ?",
                    state, reason, self.clock.now(), mail_id)

    def again(self, mail_id: int, wait: float) -> None:
        """The mail is ready once more after a wait."""
        self.db.run("UPDATE mails SET state = 'ready', ready_at = ?, held_by = NULL, held_until = NULL WHERE id = ?",
                    self.clock.now() + wait, mail_id)

    def get(self, mail_id: int):
        return self.db.one("SELECT * FROM mails WHERE id = ?", mail_id)

    def waiting(self) -> list:
        return self.db.rows("SELECT id, kind, email, state, tries, CASE state WHEN 'held' THEN held_until ELSE ready_at END"
                            " AS due_at FROM mails WHERE state IN ('ready', 'held') ORDER BY queued_at, id")

    def ended(self) -> dict:
        found = {row["state"]: row["n"] for row in self.db.rows("SELECT state, COUNT(*) AS n FROM mails GROUP BY state")}
        return {state: found.get(state, 0) for state in ("sent", "buried", "expired", "skipped")}

    def buried(self) -> list:
        return self.db.rows("SELECT id, kind, email, reason FROM mails WHERE state = 'buried' ORDER BY id")

    def tidy(self, before: float) -> int:
        """Deletes the mails that ended before a moment."""
        return self.db.run("DELETE FROM mails WHERE ended_at < ?", before)
