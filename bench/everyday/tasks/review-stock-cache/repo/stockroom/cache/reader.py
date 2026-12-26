"""The reading calls of the stock service, answered from the store where that is allowed."""
from stockroom.cache.keys import level_key, network_key
from stockroom.errors import StorageUnavailable


class CachedStockReader:
    def __init__(self, service, store):
        self._service = service
        self._store = store

    def get_levels(self, skus, warehouse, channel, fresh=False):
        skus = list(skus)
        keys = {sku: level_key(sku, warehouse, channel) for sku in skus}
        found = {} if fresh else self._store.get_many(keys.values())
        cached = [found[keys[sku]] for sku in skus if keys[sku] in found]
        missing = [sku for sku in skus if keys[sku] not in found]
        if cached and not missing:
            return cached
        mark = self._store.mark()
        try:
            loaded = self._service.get_levels(missing, warehouse, channel)
        except StorageUnavailable:
            if fresh:
                raise
            loaded = [self._store.get_stale(keys[sku]) for sku in missing]
            if None in loaded:
                raise
            return cached + loaded
        for sku, level in zip(missing, loaded):
            self._store.put(keys[sku], level, mark)
        return cached + loaded

    def get_level(self, sku, warehouse, channel, fresh=False):
        return self._read(level_key(sku, warehouse, channel), fresh,
                          lambda: self._service.get_level(sku, warehouse, channel))

    def get_network_level(self, sku, channel, fresh=False):
        return self._read(network_key(sku, channel), fresh,
                          lambda: self._service.get_network_level(sku, channel))

    def _read(self, key, fresh, load):
        """One level: from the store, or else from `load`, or else an old one from the store."""
        if not fresh:
            level = self._store.get(key)
            if level is not None:
                return level
        try:
            level = load()
        except StorageUnavailable:
            stale = None if fresh else self._store.get_stale(key)
            if stale is None:
                raise
            return stale
        self._store.put(key, level, self._store.mark())
        return level
