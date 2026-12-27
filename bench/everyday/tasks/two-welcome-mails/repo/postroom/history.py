"""What the relay accepted, for the support team. It stays when the queue is tidied up."""


class History:
    def __init__(self, db, clock):
        self.db, self.clock = db, clock

    def add(self, mail: dict, relay_id: str) -> None:
        self.db.run("INSERT INTO history (mail, kind, email, relay_id, sent_at) VALUES (?, ?, ?, ?, ?)", mail["id"],
                    mail["kind"], mail["email"], relay_id, self.clock.now())

    def of(self, email: str) -> list:
        return self.db.rows("SELECT kind, sent_at, relay_id FROM history WHERE email = ? ORDER BY sent_at, id", email)
