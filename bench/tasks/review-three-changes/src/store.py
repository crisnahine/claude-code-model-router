"""The in-memory store every module works on. Amounts are whole cents, times are milliseconds."""
import itertools
import threading

from .errors import Refused


class Store:
    def __init__(self):
        self.skus = {}
        self.users = {}
        self.customers = {}
        self.ledger = []
        self.ledger_lock = threading.Lock()
        self.invoices = {}
        self._sku_locks = {}
        self._invoice_locks = {}
        self._ids = itertools.count(1)
#<<1
        self.reservations = {}
        self.shipments = {}
        self.backorders = []
#>>
#<<2
        self.pos = {}
#>>
#<<3
        self.shipped = []
#>>

    def new_id(self, prefix):
        return f"{prefix}{next(self._ids)}"

    def add_user(self, name, role="clerk"):
        self.users[name] = {"name": name, "role": role}
        return self.users[name]

    def add_customer(self, name, terms_days=30, tax_exempt=False):
        self.customers[name] = {"name": name, "terms_days": terms_days, "tax_exempt": tax_exempt}
        return self.customers[name]

    def add_sku(self, sku, on_hand, price):
        self.skus[sku] = {"sku": sku, "on_hand": on_hand, "reserved": 0, "price": price}
        self._sku_locks[sku] = threading.Lock()
        return self.skus[sku]

    def sku_lock(self, sku):
        try:
            return self._sku_locks[sku]
        except KeyError:
            raise Refused(404, f"no sku {sku}") from None

#<<3
    def record_shipment(self, customer, sku, qty, price):
        """Note goods sent to a customer; the next invoice for that customer bills them."""
        line = {"customer": customer, "sku": sku, "qty": qty, "price": price, "billed": False}
        self.shipped.append(line)
        return line

#>>
    def invoice_lock(self, customer):
        return self._invoice_locks.setdefault(customer, threading.Lock())
