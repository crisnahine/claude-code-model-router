#!/bin/bash
set -eu

mkdir -p inventory tests
touch inventory/__init__.py

cat > inventory/models.py <<'PYEOF'
from dataclasses import dataclass


@dataclass
class Item:
    sku: str
    name: str
    on_hand: int
PYEOF

cat > inventory/store.py <<'PYEOF'
from inventory.models import Item


class Store:
    def __init__(self):
        self._items = {}

    def add(self, item):
        if item.sku in self._items:
            raise ValueError("duplicate sku: " + item.sku)
        self._items[item.sku] = item

    def remove(self, sku, qty):
        item = self.get(sku)
        if qty > item.on_hand:
            raise ValueError("not enough on hand for " + sku)
        item.on_hand -= qty

    def get(self, sku):
        return self._items[sku]

    def skus(self):
        return sorted(self._items)

    def available(self, sku):
        return self.get(sku).on_hand
PYEOF

cat > inventory/report.py <<'PYEOF'
def summary(store):
    rows = []
    for sku in store.skus():
        item = store.get(sku)
        rows.append({"sku": item.sku, "name": item.name, "on_hand": item.on_hand})
    return rows
PYEOF

cat > tests/test_inventory.py <<'PYEOF'
import unittest

from inventory.models import Item
from inventory.report import summary
from inventory.store import Store


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.store.add(Item("A-1", "Widget", 10))
        self.store.add(Item("B-2", "Gadget", 4))

    def test_get_returns_item(self):
        self.assertEqual(self.store.get("A-1").name, "Widget")

    def test_add_rejects_duplicate_sku(self):
        with self.assertRaises(ValueError):
            self.store.add(Item("A-1", "Other", 1))

    def test_available_matches_on_hand(self):
        self.assertEqual(self.store.available("B-2"), 4)

    def test_remove_lowers_on_hand(self):
        self.store.remove("A-1", 3)
        self.assertEqual(self.store.get("A-1").on_hand, 7)

    def test_summary_lists_every_sku(self):
        rows = summary(self.store)
        self.assertEqual([row["sku"] for row in rows], ["A-1", "B-2"])
PYEOF
