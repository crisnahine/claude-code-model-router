"""In-memory tables for accounts, events, tickets and orders."""
import secrets
import threading

import cache


class Refused(Exception):
    """A request the service turns down, with the HTTP status to answer it with."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.users = {}
        self.events = {}
        self.tickets = {}
        self.orders = {}
        self.promos = {}
        self.seats_left = cache.Cache()
        self._event_locks = {}
        self._next = 1

    def new_id(self):
        with self.lock:
            n = self._next
            self._next += 1
            return n

    def event_lock(self, event_id):
        with self.lock:
            return self._event_locks.setdefault(event_id, threading.Lock())

    def add_user(self, name, admin=False):
        with self.lock:
            self.users[name] = {"name": name, "admin": admin}
            return self.users[name]

    def all_events(self):
        with self.lock:
            return list(self.events.values())

    def add_ticket(self, event_id, holder, order_id=None):
        with self.lock:
            ticket = {"id": self.new_id(), "event_id": event_id, "holder": holder, "code": secrets.token_hex(8),
                      "order": order_id, "passes": 0}
            self.tickets[ticket["id"]] = ticket
            return ticket

    def tickets_of(self, holder):
        with self.lock:
            return [t for t in self.tickets.values() if t["holder"] == holder]

    def orders_of(self, buyer):
        with self.lock:
            return [o for o in self.orders.values() if o["buyer"] == buyer]

    def stale_orders(self, now):
        with self.lock:
            return [o for o in self.orders.values() if o["status"] == "pending" and now >= o["hold_until"]]
