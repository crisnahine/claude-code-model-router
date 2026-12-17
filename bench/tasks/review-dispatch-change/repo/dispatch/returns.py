"""Parcels that come back to a depot."""
from . import ledger, stock


def restock(sku, qty):
    stock.release(sku, qty)
    ledger.post("return", sku, qty)
