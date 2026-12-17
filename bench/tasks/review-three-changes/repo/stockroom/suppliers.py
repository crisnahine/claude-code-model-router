"""The supplier's ordering service. This stand-in keeps its records in memory."""
import itertools

from .errors import SupplierDown


class Supplier:
    def __init__(self):
        self.orders = {}
        self.down = 0
        self._by_key = {}
        self._ids = itertools.count(1)

    def submit(self, lines, key):
        """Place an order of (sku, qty, unit_cost) lines. A repeated key gets the first order back."""
        if self.down:
            self.down -= 1
            raise SupplierDown("the supplier did not answer")
        if key in self._by_key:
            return self._by_key[key]
        order = {"ref": f"S-{next(self._ids)}", "lines": [list(line) for line in lines]}
        self.orders[order["ref"]] = order
        self._by_key[key] = order
        return order

    def next_shipment(self, sku):
        """(leaves_at in ms, qty) of the next shipment of this sku, or None."""
        return None
