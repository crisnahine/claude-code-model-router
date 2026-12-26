"""What a refund comes to."""
import dataclasses

from shop import money
from shop.errors import BadRequest, NothingToRefund


@dataclasses.dataclass(frozen=True)
class Part:
    """The units of one order line that a refund gives back."""

    line_id: int
    quantity: int
    amount: int


@dataclasses.dataclass(frozen=True)
class Quote:
    parts: tuple
    shipping: int

    @property
    def total(self):
        return sum(part.amount for part in self.parts) + self.shipping


def quote(order, items, taken_units, taken_shipping):
    """The parts and the shipping of a refund of `items`, {line id: units}. None stands for all that is left."""
    left = {line.id: line.quantity - taken_units.get(line.id, 0) for line in order.lines}
    if items is None:
        items = {line_id: units for line_id, units in left.items() if units > 0}
    for line_id, units in items.items():
        if line_id not in left:
            raise BadRequest(f"order {order.id} has no line {line_id}")
        if units < 1:
            raise BadRequest(f"line {line_id}: ask for one unit or more")
        if units > left[line_id]:
            raise NothingToRefund(f"line {line_id} has {left[line_id]} units left to refund")
    parts = tuple(
        Part(line.id, items[line.id], money.share(line.paid, items[line.id], line.quantity))
        for line in order.lines
        if line.id in items
    )
    takes_the_rest = all(units == items.get(line_id, 0) for line_id, units in left.items())
    result = Quote(parts, order.shipping_paid - taken_shipping if takes_the_rest else 0)
    if result.total <= 0:
        raise NothingToRefund(f"order {order.id} has nothing left to refund")
    return result
