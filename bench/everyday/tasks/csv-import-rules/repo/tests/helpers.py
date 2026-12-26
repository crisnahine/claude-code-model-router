"""What the tests share: customers and a register."""
from datetime import date

from tradebook.record import FIELDS
from tradebook.store import Store

TODAY = date(2026, 3, 7)


def customer(ref, **changes):
    """A customer who is fine in every way, with some fields changed."""
    record = dict.fromkeys(FIELDS, "")
    record.update(ref=ref, name="Bouwbedrijf Terpstra", type="company", street="Molenlaan 12", postcode="8011 AB", city="Zwolle",
                  country="NL", currency="EUR", credit_limit=0, payment_days=30, invoice_by="post", customer_since="2021-05-04",
                  updated_on="2025-01-15")
    record.update(changes)
    return record


def store(*records):
    return Store(records)
