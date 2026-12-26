"""The whole of it, as docs/architecture.md describes it."""
from . import reports
from .customers import Customers
from .db import Database
from .history import History
from .mails import Mails
from .queue import Queue
from .relay import Relay, key
from .worker import Worker

KEEP_FOR = 90 * 86400


class Postroom:
    def __init__(self, path, clock, transport, worker: str = "mail-1"):
        self.clock = clock
        self.db = Database(path)
        self.customers = Customers(self.db, clock)
        self.queue = Queue(self.db, clock)
        self.mails = Mails(self.queue, self.customers, clock)
        self.relay = Relay(transport)
        self.record = History(self.db, clock)
        self.worker = Worker(worker, self.db, clock, self.queue, self.customers, self.relay, self.record)

    # Customers

    def sign_up(self, email: str, name: str) -> None:
        with self.db.transaction():
            self.customers.add(email, name)
            self.mails.welcome(email)

    def close_account(self, email: str) -> None:
        self.customers.close(email)

    def opt_out(self, email: str) -> None:
        self.customers.opt_out(email)

    # Mails

    def order_shipped(self, email: str, order: str, parcel: str) -> None:
        self.mails.order_shipped(email, order, parcel)

    def parcel_waiting(self, email: str, order: str) -> None:
        self.mails.parcel_waiting(email, order)

    def password_link(self, email: str, link: str) -> None:
        self.mails.password_link(email, link)

    def newsletter(self, subject: str, text: str) -> int:
        with self.db.transaction():
            return len(self.mails.newsletter(subject, text))

    # The worker, and what became of the mails

    def work(self, seconds: float) -> None:
        self.worker.run(seconds)

    def history(self, email: str) -> list:
        return self.record.of(email)

    def waiting(self) -> list:
        return self.queue.waiting()

    def ended(self) -> dict:
        return self.queue.ended()

    def buried(self) -> list:
        return self.queue.buried()

    def tidy(self) -> int:
        return self.queue.tidy(self.clock.now() - KEEP_FOR)

    def report(self) -> dict:
        return reports.morning(self.db, self.clock.now())

    def trace(self, mail_id: int) -> dict:
        """A mail as the queue has it, and what the relay says it accepted for it."""
        mail = self.queue.get(mail_id)
        if mail is None:
            raise ValueError(f"no mail {mail_id}")
        found = []
        for tries in range(1, mail["tries"] + 1):
            found += self.relay.accepted(key({**mail, "tries": tries}))
        return {"mail": {k: mail[k] for k in ("id", "kind", "email", "state", "tries", "reason")}, "relay": found}
