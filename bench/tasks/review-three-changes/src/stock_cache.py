"""A small cache of each sku's available figure, so the product listing does not take a lock per row."""

_available = {}


def available(store, sku):
    """Units on the shelf that no order has reserved."""
    figure = _available.get(sku)
    if figure is None:
        with store.sku_lock(sku):
            item = store.skus[sku]
            figure = _available[sku] = item["on_hand"] - item["reserved"]
    return figure


def drop(sku):
    _available.pop(sku, None)


def clear():
    _available.clear()
