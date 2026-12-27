"""Customers, which most reports need by ID. A row that was read is kept, since a report asks for the same few again
and again."""

_kept = {}


def prepare(store, ids):
    """Read these customers in one go, so that customer() has them at hand."""
    _kept.update(store.read_many("customers", [i for i in ids if i not in _kept]))


def customer(store, customer_id):
    """The customer's row, or None where it was removed."""
    if customer_id not in _kept:
        _kept[customer_id] = store.read("customers", customer_id)
    return _kept[customer_id]


def payer(store, customer_id):
    """The ID of the customer whose line this customer's charges go on."""
    row = customer(store, customer_id)
    return row["payer"] if row and row["payer"] else customer_id


def name(store, customer_id):
    row = customer(store, customer_id)
    return row["name"] if row else "(removed)"
