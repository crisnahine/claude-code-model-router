"""The list for the buyers' Monday meeting: every item below its reorder point, the emptiest first."""
from dataclasses import dataclass

from stockroom.models import SHOP


@dataclass(frozen=True)
class Row:
    sku: str
    name: str
    supplier: str
    left: int
    reorder_point: int

    @property
    def share(self):
        return self.left / self.reorder_point


def rows(repository, levels):
    with repository.snapshot() as view:
        items = [item for item in view.items() if item.kind == "item" and item.reorder_point > 0]
    out = []
    for item in items:
        level = levels.get_network_level(item.sku, SHOP)
        left = level.on_hand - level.reserved
        if left < item.reorder_point:
            out.append(Row(item.sku, item.name, item.supplier, left, item.reorder_point))
    return sorted(out, key=lambda row: (row.share, row.sku))


def as_text(found):
    if not found:
        return "Nothing is below its reorder point.\n"
    lines = [f"{'SKU':<18}{'Left':>6}{'Point':>7}  Supplier"]
    lines += [f"{row.sku:<18}{row.left:>6}{row.reorder_point:>7}  {row.supplier}" for row in found]
    return "\n".join(lines) + "\n"
