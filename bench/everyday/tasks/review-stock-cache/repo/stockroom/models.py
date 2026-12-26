"""The objects that pass between the service and its callers."""
from dataclasses import dataclass

WEB = "web"
SHOP = "shop"
MARKETPLACE = "marketplace"
CHANNELS = (WEB, SHOP, MARKETPLACE)

NETWORK = "ALL"  # stands for all online warehouses together in a level


@dataclass
class StockLevel:
    """How many of one SKU there are in one warehouse, seen from one channel."""
    sku: str
    warehouse: str
    channel: str
    on_hand: int
    reserved: int
    available: int


@dataclass(frozen=True)
class OrderLine:
    sku: str
    quantity: int


@dataclass(frozen=True)
class Item:
    sku: str
    name: str
    kind: str  # "item" or "kit"
    supplier: str
    reorder_point: int
    weight_grams: int
