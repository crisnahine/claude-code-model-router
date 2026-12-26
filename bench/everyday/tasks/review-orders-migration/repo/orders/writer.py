"""Every change to an order. The stage says whether it goes to the old columns, the new ones or both."""
from typing import Any, Dict, Optional

from orders import money, states
from orders.clock import Clock, to_wall
from orders.config import Stage
from orders.model import Address, Line, NewOrder

ADDRESS_FIELDS = ("name", "company", "street", "postcode", "city", "country")
OLD_PREFIX = {"shipping": "ship_", "billing": "bill_"}


def _insert(table: str, row: Dict[str, Any], tail: str = "") -> str:
    names = ", ".join(row)
    marks = ", ".join(f"%({name})s" for name in row)
    return f"INSERT INTO {table} ({names}) VALUES ({marks}) {tail}".rstrip()


def _old_address(kind: str, address: Address) -> Dict[str, Any]:
    return {OLD_PREFIX[kind] + field: getattr(address, field) for field in ADDRESS_FIELDS}


class OrderWriter:
    """The methods take the cursor of a transaction that the caller opened, so what they write is saved together."""

    def __init__(self, stage: Stage, clock: Clock) -> None:
        self.stage = stage
        self.clock = clock

    def next_number(self, cur: Any) -> str:
        cur.execute("UPDATE counters SET value = value + 1 WHERE name = 'order_number' RETURNING value")
        return f"T{cur.fetchone()['value']:07d}"

    def insert(self, cur: Any, order: NewOrder, skip_known: bool = False) -> Optional[int]:
        """Stores a new order and gives its id. With skip_known, None if its channel already sent this reference."""
        now = self.clock.now()
        row: Dict[str, Any] = {
            "number": self.next_number(cur),
            "customer_id": order.customer_id,
            "channel": order.channel,
            "external_ref": order.external_ref,
            "currency": order.currency,
            "note": order.note,
            "created_at": now,
        }
        if self.stage.writes_old:
            row["total"] = money.from_minor(order.total_minor, order.currency)
            row["discount"] = money.from_minor(order.discount_minor, order.currency)
            row["status"] = states.TO_STATUS[order.state]
            row["status_at"] = to_wall(now)
            row.update(_old_address("shipping", order.shipping))
            if order.billing:
                row.update(_old_address("billing", order.billing))
        if self.stage.writes_new:
            row["total_minor"] = order.total_minor
            row["discount_minor"] = order.discount_minor
            row["refunded_minor"] = 0
            row["state"] = order.state
            row["state_changed_at"] = now

        known = "ON CONFLICT (channel, external_ref) DO NOTHING " if skip_known else ""
        cur.execute(_insert("orders", row, known + "RETURNING id"), row)
        stored = cur.fetchone()
        if stored is None:
            return None
        order_id = stored["id"]
        for line in order.lines:
            self._insert_line(cur, order_id, order.currency, line)
        if self.stage.writes_new:
            self._put_address(cur, order_id, "shipping", order.shipping)
            if order.billing:
                self._put_address(cur, order_id, "billing", order.billing)
        return order_id

    def _insert_line(self, cur: Any, order_id: int, currency: str, line: Line) -> None:
        row: Dict[str, Any] = {
            "order_id": order_id,
            "sku": line.sku,
            "quantity": line.quantity,
            "vat_rate": line.vat_rate,
        }
        if self.stage.writes_old:
            row["unit_price"] = money.from_minor(line.unit_price_minor, currency)
        if self.stage.writes_new:
            row["unit_price_minor"] = line.unit_price_minor
        cur.execute(_insert("order_lines", row), row)

    def _put_address(self, cur: Any, order_id: int, kind: str, address: Address) -> None:
        row: Dict[str, Any] = {"order_id": order_id, "kind": kind}
        row.update({field: getattr(address, field) for field in ADDRESS_FIELDS})
        update = ", ".join(f"{field} = excluded.{field}" for field in ADDRESS_FIELDS)
        cur.execute(_insert("order_addresses", row, f"ON CONFLICT (order_id, kind) DO UPDATE SET {update}"), row)

    def _update(self, cur: Any, order_id: int, values: Dict[str, Any]) -> None:
        sets = ", ".join(f"{name} = %({name})s" for name in values)
        cur.execute(f"UPDATE orders SET {sets} WHERE id = %(order_id)s", {**values, "order_id": order_id})

    def set_state(self, cur: Any, order_id: int, state: str) -> None:
        now = self.clock.now()
        values: Dict[str, Any] = {}
        if self.stage.writes_old:
            values.update(status=states.TO_STATUS[state], status_at=to_wall(now))
        if self.stage.writes_new:
            values.update(state=state, state_changed_at=now)
        self._update(cur, order_id, values)

    def set_refunded(self, cur: Any, order_id: int, currency: str, refunded_minor: int) -> None:
        """What the customer got back in all, not what this refund adds. The caller holds the lock on the order."""
        values: Dict[str, Any] = {}
        if self.stage.writes_old:
            values["refunded"] = money.from_minor(refunded_minor, currency)
        if self.stage.writes_new:
            values["refunded_minor"] = refunded_minor
        self._update(cur, order_id, values)

    def set_carrier(self, cur: Any, order_id: int, carrier: str, cost_cents: int) -> None:
        values: Dict[str, Any] = {"carrier": carrier}
        if self.stage.writes_old:
            values["carrier_cost"] = money.from_minor(cost_cents, "EUR")
        if self.stage.writes_new:
            values["carrier_cost_cents"] = cost_cents
        self._update(cur, order_id, values)

    def set_address(self, cur: Any, order_id: int, kind: str, address: Address) -> None:
        if self.stage.writes_old:
            self._update(cur, order_id, _old_address(kind, address))
        if self.stage.writes_new:
            self._put_address(cur, order_id, kind, address)
