"""Two books and a clock that a test moves by hand."""
import datetime

from bookbridge.books import DeskBook, RoundsBook

START = datetime.datetime(2026, 11, 2, 8, 0, tzinfo=datetime.timezone.utc)


class Clock:
    def __init__(self):
        self.now = START

    def __call__(self):
        return self.now

    def on(self, minutes=1, days=0):
        self.now += datetime.timedelta(minutes=minutes, days=days)


def books():
    clock = Clock()
    return DeskBook(clock), RoundsBook(clock), clock


def by_name(book):
    return {entry["fields"]["name"]: entry for entry in book.changes()["entries"]}


OAKHAM = dict(name="Marit Oakham", farm="Oakham Dairy", town="Netherwell", notes="Gate code 4418. The dog is loud and harmless.",
              phones=["07700 900 118", "01632 960 233"], emails=["marit@oakhamdairy.example"], tags=["dairy"])
SELL = dict(name="Pieter Sell", town="Cold Barrow", phones=["07700 900 541"], tags=["horses"])
