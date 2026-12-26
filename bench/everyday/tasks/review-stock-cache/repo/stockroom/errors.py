"""The errors that callers of the stock service handle."""


class StockError(Exception):
    """Base of all errors that Stockroom raises on purpose."""


class UnknownSku(StockError):
    def __init__(self, sku):
        super().__init__(f"unknown SKU: {sku}")
        self.sku = sku


class UnknownWarehouse(StockError):
    def __init__(self, warehouse):
        super().__init__(f"unknown warehouse: {warehouse}")
        self.warehouse = warehouse


class UnknownChannel(StockError):
    def __init__(self, channel):
        super().__init__(f"unknown channel: {channel}")
        self.channel = channel


class NotEnoughStock(StockError):
    """`short` maps each SKU that is short to the number that was available."""

    def __init__(self, short):
        super().__init__("not enough stock: " + ", ".join(f"{sku} ({left} left)" for sku, left in sorted(short.items())))
        self.short = dict(short)


class LimitExceeded(StockError):
    def __init__(self, sku, limit):
        super().__init__(f"{sku} is low, {limit} for each customer at most")
        self.sku = sku
        self.limit = limit


class InvalidChange(StockError):
    """A write that makes no sense, such as a delivery of a kit or a transfer of zero pieces."""


class StorageUnavailable(StockError):
    """The database did not answer. The same call may work a minute later."""
