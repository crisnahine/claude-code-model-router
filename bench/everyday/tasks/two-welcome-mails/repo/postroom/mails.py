"""Makes the mails (docs/mails.md) and puts them in the queue."""
from pathlib import Path
from string import Template

TEXTS = Path(__file__).resolve().parent / "texts"
LINK_WORKS_FOR = 3600


def render(kind: str, **values) -> tuple:
    """(subject, text) of a mail. A value that the text needs and that isn't there raises KeyError."""
    whole = Template((TEXTS / f"{kind}.txt").read_text(encoding="utf-8")).substitute(values)
    subject, _, text = whole.partition("\n")
    return subject.strip(), text.strip() + "\n"


class Mails:
    def __init__(self, queue, customers, clock):
        self.queue, self.customers, self.clock = queue, customers, clock

    def welcome(self, email: str) -> int:
        return self._put("welcome", email)

    def order_shipped(self, email: str, order: str, parcel: str) -> int:
        return self._put("order_shipped", email, order=order, parcel=parcel)

    def parcel_waiting(self, email: str, order: str) -> int:
        return self._put("parcel_waiting", email, order=order)

    def password_link(self, email: str, link: str) -> int:
        return self._put("password_link", email, useless_after=self.clock.now() + LINK_WORKS_FOR, link=link)

    def newsletter(self, subject: str, text: str) -> list:
        return [self._put("newsletter", reader["email"], subject=subject, text=text) for reader in self.customers.readers()]

    def _put(self, kind: str, email: str, useless_after=None, **values) -> int:
        customer = self.customers.get(email)
        subject, text = render(kind, name=customer["name"], email=email, **values)
        return self.queue.put(kind, email, subject, text, useless_after)
