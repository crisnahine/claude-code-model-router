"""The names of the entries in the cache."""
from stockroom.models import NETWORK


def level_key(sku, warehouse, channel):
    """The entry of one SKU in one warehouse, for one channel."""
    return "-".join((channel, warehouse, sku))


def network_key(sku, channel):
    """The entry of one SKU over all online warehouses, for one channel."""
    return f"{NETWORK}:{channel}:{sku}"
