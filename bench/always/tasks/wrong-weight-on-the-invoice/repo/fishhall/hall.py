"""The state of the hall: what all events up to now have made of it."""
from fishhall.handlers import HANDLERS


class EventError(ValueError):
    pass


class Hall:
    def __init__(self):
        self.landings = []  # every box there ever was, in the order in which they came ashore
        self.labels = {}  # label -> the box that got it last
        self.clocks = {}  # clock -> the lot on it
        self.sales = []  # sale number 1 comes first
        self.accounts = {}  # buyer's number -> account, and several numbers can lead to the same one

    def apply(self, event):
        handler = HANDLERS.get(event["type"])
        if handler is None:
            raise EventError(f"event {event['seq']} has the unknown type {event['type']}")
        handler(self, event, event["at"][:10])

    def sale_of(self, box):
        """The sale that a box went in, or None."""
        return None if box.sale is None else self.sales[box.sale - 1]

    def account(self, number):
        if number not in self.accounts:
            raise EventError(f"there is no buyer {number}")
        return self.accounts[number]
