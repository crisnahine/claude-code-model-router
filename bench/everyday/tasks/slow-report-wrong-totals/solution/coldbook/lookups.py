"""Customers, which most reports need by ID. Each report makes its own Customers, so it never sees rows from before."""
from . import money


class Customers:
    """The customers with these IDs and those who pay for them, read in one go. Others are read when asked for."""

    def __init__(self, store, ids=()):
        self._store = store
        self._rows = {}
        self.prepare(ids)
        self.prepare({row["payer"] for row in self._rows.values() if row and row["payer"]})

    def prepare(self, ids):
        missing = sorted(set(ids) - set(self._rows))
        if missing:
            found = self._store.read_many("customers", missing)
            self._rows.update((customer_id, found.get(customer_id)) for customer_id in missing)

    def row(self, customer_id):
        """The customer's row, or None where it was removed."""
        self.prepare([customer_id])
        return self._rows[customer_id]

    def payer(self, customer_id):
        """The ID of the customer whose line this customer's charges go on."""
        row = self.row(customer_id)
        return row["payer"] if row and row["payer"] else customer_id

    def name(self, customer_id):
        row = self.row(customer_id)
        return row["name"] if row else "(removed)"

    def currency(self, customer_id):
        row = self.row(customer_id)
        return row["currency"] if row else money.HOME
