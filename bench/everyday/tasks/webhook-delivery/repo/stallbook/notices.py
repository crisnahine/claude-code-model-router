"""E-mail to traders. A notice is written in the transaction of what it tells of and leaves later, in App.tick."""
from string import Template

from stallbook import jsonio
from stallbook.ids import next_id
from stallbook.net import TransportError
from stallbook.texts import TEXTS

MOST_TRIES = 8


class Notices:
    def __init__(self, db, clock, transport, config):
        self.db = db
        self.clock = clock
        self.transport = transport
        self.config = config

    def queue(self, kind, trader, values):
        values = dict(values, name=trader["name"])
        subject, body = (Template(text).substitute(values) for text in TEXTS[kind])
        with self.db.transaction():
            self.db.execute(
                "INSERT INTO notices (id, kind, recipient, subject, body, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (next_id(self.db, "nt_"), kind, trader["email"], subject, body, self.clock.now_text()))

    def flush(self):
        """Hand the waiting notices to the mail relay. Without a mail_url they wait. One that fails is tried again in
        the next tick, eight times in all."""
        if not self.config.mail_url:
            return 0
        sent = 0
        rows = self.db.all("SELECT * FROM notices WHERE sent_at IS NULL AND tries < ? ORDER BY created_at, id LIMIT 50",
                           (MOST_TRIES,))
        for row in rows:
            message = {"to": row["recipient"], "subject": row["subject"], "text": row["body"], "reference": row["id"]}
            try:
                answer = self.transport.post(self.config.mail_url, headers={"Content-Type": "application/json"},
                                             body=jsonio.canonical(message), timeout=self.config.mail_timeout_seconds)
                ok = 200 <= answer.status < 300
            except TransportError:
                ok = False
            self.db.execute("UPDATE notices SET tries = tries + 1, sent_at = ? WHERE id = ?",
                            (self.clock.now_text() if ok else None, row["id"]))
            sent += ok
        return sent

    def waiting(self):
        return [dict(row) for row in self.db.all("SELECT * FROM notices WHERE sent_at IS NULL ORDER BY id")]
