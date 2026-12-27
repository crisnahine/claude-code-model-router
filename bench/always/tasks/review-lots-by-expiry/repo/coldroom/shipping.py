"""Orders that leave the house."""
from coldroom import days
from coldroom.allocation import order
from coldroom.errors import Refused


def send(db, number):
    """Enter that the lorry with an order has left."""
    if order(db, number)["status"] != "reserved":
        raise Refused(f"order {number} isn't reserved")
    if db.execute("SELECT 1 FROM reservations WHERE order_number = ? AND picked < quantity", (number,)).fetchone():
        raise Refused(f"order {number} hasn't been picked yet")
    with db:
        db.execute("INSERT INTO sent (order_number, line, pallet, sku, quantity, lot)"
                   " SELECT r.order_number, r.line, r.pallet, s.sku, r.quantity, s.lot FROM reservations r"
                   " JOIN stock s ON s.pallet = r.pallet WHERE r.order_number = ?", (number,))
        db.execute("DELETE FROM reservations WHERE order_number = ?", (number,))
        db.execute("UPDATE orders SET status = 'sent' WHERE number = ?", (number,))


def delivery_note(db, number):
    """The paper that goes with an order that is reserved."""
    row = order(db, number)
    customer = db.execute("SELECT * FROM customers WHERE code = ?", (row["customer"],)).fetchone()
    lines = [f"Order {number} for {customer['name']}", f"arrives {days.after(row['ship_on'], customer['days_under_way'])}"]
    for each in db.execute("SELECT s.sku, s.lot, MIN(s.expires) AS expires, SUM(r.quantity) AS cartons FROM reservations r"
                           " JOIN stock s ON s.pallet = r.pallet WHERE r.order_number = ?"
                           " GROUP BY s.sku, s.lot ORDER BY s.sku, s.lot", (number,)):
        lines.append(f"{each['cartons']:5d}  {each['sku']}  {each['lot']}  {each['expires'] or 'no date'}")
    return "\n".join(lines)
