"""Which pallets an order gets. docs/orders.md and docs/lots.md have the rules."""
from coldroom import days
from coldroom.errors import NotEnough, Refused


def order(db, number):
    row = db.execute("SELECT * FROM orders WHERE number = ?", (number,)).fetchone()
    if row is None:
        raise Refused(f"there is no order {number}")
    return row


def candidates(db, sku, customer, ship_on):
    """The pallets that an order of this customer can get goods from, the one to take first in front."""
    needed = days.after(ship_on, customer["min_days"])
    rows = db.execute("SELECT pallet, expires, quantity - reserved AS free FROM stock"
                      " WHERE sku = ? AND quantity > reserved AND hold IS NULL", (sku,)).fetchall()
    good = [row for row in rows if row["expires"] is None or row["expires"] >= needed]
    return sorted(good, key=lambda row: (row["expires"] is None, row["expires"], row["pallet"]))


def reserve(db, number):
    """Reserve all lines of an open order."""
    row = order(db, number)
    if row["status"] != "open":
        raise Refused(f"order {number} isn't open")
    customer = db.execute("SELECT * FROM customers WHERE code = ?", (row["customer"],)).fetchone()
    with db:
        for line in db.execute("SELECT * FROM lines WHERE order_number = ? ORDER BY line", (number,)).fetchall():
            missing = line["quantity"]
            for pallet in candidates(db, line["sku"], customer, row["ship_on"]):
                taken = min(missing, pallet["free"])
                if not taken:
                    break
                db.execute("UPDATE stock SET reserved = reserved + ? WHERE pallet = ?", (taken, pallet["pallet"]))
                db.execute("INSERT INTO reservations (order_number, line, pallet, quantity) VALUES (?, ?, ?, ?)",
                           (number, line["line"], pallet["pallet"], taken))
                missing -= taken
            if missing:
                raise NotEnough(f"line {line['line']}: {missing} cartons of {line['sku']} are missing")
        db.execute("UPDATE orders SET status = 'reserved' WHERE number = ?", (number,))


def cancel(db, number):
    """Give back what an order has reserved."""
    if order(db, number)["status"] not in ("open", "reserved"):
        raise Refused(f"order {number} can't be cancelled any more")
    with db:
        db.execute("UPDATE stock SET reserved = reserved - (SELECT SUM(r.quantity) FROM reservations r"
                   " WHERE r.order_number = ? AND r.pallet = stock.pallet)"
                   " WHERE pallet IN (SELECT pallet FROM reservations WHERE order_number = ?)", (number, number))
        db.execute("DELETE FROM reservations WHERE order_number = ?", (number,))
        db.execute("UPDATE orders SET status = 'cancelled' WHERE number = ?", (number,))
