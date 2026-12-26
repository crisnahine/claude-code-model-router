"""Puts an item on the buyers' list once it falls below its reorder point."""
import threading
from dataclasses import dataclass

from stockroom.events import StockChanged
from stockroom.models import SHOP


@dataclass(frozen=True)
class Suggestion:
    sku: str
    supplier: str
    on_hand: int
    reorder_point: int


class ReorderWatcher:
    """Looks at an item whenever its stock changed. The buyers' list has each item once, until a buyer takes it off."""

    def __init__(self, levels, repository):
        self._levels = levels
        self._repository = repository
        self._lock = threading.Lock()
        self._list = {}

    def attach(self, bus):
        bus.subscribe(StockChanged, self.on_stock_changed)

    def on_stock_changed(self, event):
        with self._repository.snapshot() as view:
            item = view.item(event.sku)
        level = self._levels.get_network_level(event.sku, SHOP)
        left = level.on_hand - level.reserved
        with self._lock:
            if left < item.reorder_point:
                self._list[item.sku] = Suggestion(item.sku, item.supplier, left, item.reorder_point)

    def suggestions(self):
        with self._lock:
            return sorted(self._list.values(), key=lambda suggestion: (suggestion.supplier, suggestion.sku))

    def done(self, sku):
        with self._lock:
            self._list.pop(sku, None)
