"""Append-only record of what happened to stock."""
import threading

from . import stock

LOCK = threading.Lock()
ENTRIES = []


def post(kind, sku, qty):
    with LOCK:
        ENTRIES.append({"kind": kind, "sku": sku, "qty": qty})


def void(index):
    with LOCK:
        entry = ENTRIES[index]
        if entry["kind"] == "reserve":
            stock.release(entry["sku"], entry["qty"])
        ENTRIES.append({"kind": "void", "sku": entry["sku"], "qty": entry["qty"]})
