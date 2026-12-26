"""Drops the entries that a write made wrong. app.py subscribes this before every other handler."""
from stockroom.cache.keys import level_key, network_key
from stockroom.events import KitDefined, SafetyChanged, StockChanged
from stockroom.models import CHANNELS


class CacheInvalidator:
    def __init__(self, store, warehouses):
        self._store = store
        self._warehouses = tuple(warehouses)

    def attach(self, bus):
        bus.subscribe(StockChanged, self.on_stock_changed)
        bus.subscribe(SafetyChanged, self.on_safety_changed)
        bus.subscribe(KitDefined, self.on_kit_defined)

    def on_stock_changed(self, event):
        """The figures of an item moved in some warehouses, for every channel."""
        keys = [network_key(event.sku, channel) for channel in CHANNELS]
        for sku in (event.sku, *event.kits):
            for warehouse in event.warehouses:
                keys.extend(level_key(sku, warehouse, channel) for channel in CHANNELS)
        self._store.drop(keys)

    def on_safety_changed(self, event):
        """The safety stock of an item counts in each warehouse, for one channel."""
        keys = []
        for sku in (event.sku, *event.kits):
            keys.append(network_key(sku, event.channel))
            keys.extend(level_key(sku, warehouse, event.channel) for warehouse in self._warehouses)
        self._store.drop(keys)

    def on_kit_defined(self, event):
        """A kit has other parts now, which moves all of its figures."""
        keys = [network_key(event.kit, channel) for channel in CHANNELS]
        for warehouse in self._warehouses:
            keys.extend(level_key(event.kit, warehouse, channel) for channel in CHANNELS)
        self._store.drop(keys)
