"""Takes mails from the queue and hands them to the relay."""
from .queue import MAX_TRIES
from .relay import Refused, TryLater

BATCH = 20
LOOK_EVERY = 60
WAITS = [60, 300, 1800, 7200, 21600, 43200, 86400]


class Worker:
    def __init__(self, name: str, db, clock, queue, customers, relay, history):
        self.name, self.db, self.clock = name, db, clock
        self.queue, self.customers, self.relay, self.history = queue, customers, relay, history

    def run(self, seconds: float) -> None:
        """Works for this long. It looks for new mail once a minute, and goes straight on after a batch."""
        end = self.clock.now() + seconds
        while self.clock.now() < end:
            self.beat()
            if not self.batch():
                self.clock.sleep(min(LOOK_EVERY, max(end - self.clock.now(), 0.001)))

    def beat(self) -> None:
        """Tells the watchdog that the worker is alive, and keeps its holds."""
        with self.db.transaction():
            self.db.run("INSERT OR REPLACE INTO workers (name, seen_at) VALUES (?, ?)", self.name, self.clock.now())
            self.queue.renew(self.name)

    def batch(self) -> int:
        """One batch: takes it, hands it over mail by mail, writes the results. Gives the number of mails."""
        mails = self.queue.take(self.name, BATCH)
        results = []
        for mail in mails:
            results.append((mail, *self.hand_over(mail)))
            self.beat()
        with self.db.transaction():
            for mail, state, detail in results:
                if state == "again":
                    self.queue.again(mail["id"], detail)
                elif state == "sent":
                    self.history.add(mail, detail)
                    self.queue.end(mail["id"], "sent")
                else:
                    self.queue.end(mail["id"], state, detail)
        return len(mails)

    def hand_over(self, mail: dict) -> tuple:
        """(state, detail) of a mail after a try: the relay's ID when sent, a wait for `again`, otherwise a reason."""
        if mail["useless_after"] is not None and mail["useless_after"] <= self.clock.now():
            return "expired", None
        if not self.customers.wants(mail["email"], mail["kind"]):
            return "skipped", None
        try:
            return "sent", self.relay.send(mail)
        except Refused as error:
            return "buried", str(error)
        except TryLater as error:
            if mail["tries"] >= MAX_TRIES:
                return "buried", "tries used up"
            return "again", max(WAITS[mail["tries"] - 1], error.wait)
