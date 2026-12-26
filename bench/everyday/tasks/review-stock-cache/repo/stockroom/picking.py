"""The lists that the pickers carry through the halls."""
from dataclasses import dataclass


@dataclass(frozen=True)
class PickLine:
    aisle: str
    sku: str
    name: str
    quantity: int
    left_after: int


def aisle_of(sku):
    """Shelves are laid out by the first group of the SKU that isn't the count of a multi-pack."""
    groups = [group for group in sku.split("-") if not group.isdigit()]
    return (groups[0] if groups else sku)[:4]


def pick_list(order, repository, levels, channel):
    """What to fetch for a reserved order, in walking order. `left_after` tells the picker how many should still be on
    the shelf afterwards, so that a wrong count is noticed there and then."""
    with repository.snapshot() as view:
        rows = view.reservations(order)
        names = {sku: view.item(sku).name for sku, _, _ in rows}
    if not rows:
        return []
    warehouse = rows[0][1]
    figures = levels.get_levels([sku for sku, _, _ in rows], warehouse, channel)
    lines = [PickLine(aisle_of(sku), sku, names[sku], quantity, level.on_hand - quantity)
             for (sku, _, quantity), level in zip(rows, figures)]
    return sorted(lines, key=lambda line: (line.aisle, line.sku))


def as_text(order, lines):
    width = max((len(line.sku) for line in lines), default=0)
    out = [f"Order {order}", ""]
    out += [f"{line.aisle:<5}{line.sku:<{width}}  x{line.quantity:<3} {line.name} (then {line.left_after} left)" for line in lines]
    return "\n".join(out) + "\n"
