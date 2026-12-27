"""Reads single orders. The stage says from which columns."""
from typing import Any, Dict, List, Optional

from orders import money, states
from orders.clock import from_wall
from orders.config import Stage
from orders.model import Address, Line, Order

COMMON = "id, number, channel, currency, note, created_at"
OLD_COLUMNS = """total, discount, refunded, status, status_at,
       ship_name, ship_company, ship_street, ship_postcode, ship_city, ship_country,
       bill_name, bill_company, bill_street, bill_postcode, bill_city, bill_country"""
NEW_COLUMNS = "total_minor, discount_minor, refunded_minor, state, state_changed_at"


class OrderRepository:
    def __init__(self, stage: Stage) -> None:
        self.stage = stage

    def by_number(self, cur: Any, number: str, lock: bool = False) -> Optional[Order]:
        """The order with this number. With lock, nobody else can change it until the transaction ends."""
        return self._one(cur, "number = %(key)s", number, lock)

    def by_id(self, cur: Any, order_id: int, lock: bool = False) -> Optional[Order]:
        return self._one(cur, "id = %(key)s", order_id, lock)

    def _one(self, cur: Any, where: str, key: Any, lock: bool) -> Optional[Order]:
        columns = NEW_COLUMNS if self.stage.reads_new else OLD_COLUMNS
        cur.execute(f"SELECT {COMMON}, {columns} FROM orders WHERE {where}{' FOR UPDATE' if lock else ''}", {"key": key})
        row = cur.fetchone()
        if row is None:
            return None
        return self._new_order(cur, row) if self.stage.reads_new else self._old_order(cur, row)

    def _old_order(self, cur: Any, row: Dict[str, Any]) -> Order:
        currency = row["currency"]
        cur.execute("SELECT sku, quantity, unit_price, vat_rate FROM order_lines WHERE order_id = %(id)s ORDER BY id",
                    {"id": row["id"]})
        lines = [Line(r["sku"], r["quantity"], money.to_minor(r["unit_price"], currency), r["vat_rate"])
                 for r in cur.fetchall()]
        return Order(
            id=row["id"], number=row["number"], channel=row["channel"], currency=currency,
            total_minor=money.to_minor(row["total"], currency),
            discount_minor=money.to_minor(row["discount"], currency),
            refunded_minor=money.to_minor(row["refunded"], currency),
            state=states.FROM_STATUS[row["status"]],
            state_changed_at=from_wall(row["status_at"]),
            shipping=old_address(row, "ship_"),
            billing=old_address(row, "bill_") if row["bill_name"] else None,
            lines=lines, note=row["note"], created_at=row["created_at"],
        )

    def _new_order(self, cur: Any, row: Dict[str, Any]) -> Order:
        cur.execute("SELECT sku, quantity, unit_price_minor, vat_rate FROM order_lines "
                    "WHERE order_id = %(id)s ORDER BY id", {"id": row["id"]})
        lines: List[Line] = [Line(**r) for r in cur.fetchall()]
        cur.execute("SELECT kind, name, company, street, postcode, city, country FROM order_addresses "
                    "WHERE order_id = %(id)s", {"id": row["id"]})
        addresses = {r.pop("kind"): Address(**r) for r in cur.fetchall()}
        return Order(
            id=row["id"], number=row["number"], channel=row["channel"], currency=row["currency"],
            total_minor=row["total_minor"], discount_minor=row["discount_minor"],
            refunded_minor=row["refunded_minor"], state=row["state"], state_changed_at=row["state_changed_at"],
            shipping=addresses["shipping"], billing=addresses.get("billing"),
            lines=lines, note=row["note"], created_at=row["created_at"],
        )


def old_address(row: Dict[str, Any], prefix: str) -> Address:
    return Address(name=row[prefix + "name"], company=row[prefix + "company"], street=row[prefix + "street"],
                   postcode=row[prefix + "postcode"], city=row[prefix + "city"], country=row[prefix + "country"])
