"""Stock of parcels held at a depot."""
import threading

from . import ledger

LOCK = threading.Lock()
ON_HAND = {}


def reserve(sku, qty):
    with LOCK:
        have = ON_HAND.get(sku, 0)
        if have < qty:
            raise ValueError("not enough stock")
        ON_HAND[sku] = have - qty
        ledger.post("reserve", sku, qty)


def release(sku, qty):
    with LOCK:
        ON_HAND[sku] = ON_HAND.get(sku, 0) + qty
