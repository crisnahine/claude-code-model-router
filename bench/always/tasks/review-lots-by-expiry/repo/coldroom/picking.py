"""What the pickers get to see, and what they report."""
from coldroom.allocation import order
from coldroom.errors import Refused


def pick_list(db, number):
    """(place, pallet, product, lot, cartons) for all that hasn't been picked, in the order of the places."""
    order(db, number)
    return [tuple(row) for row in db.execute(
        "SELECT s.place, s.pallet, s.sku, s.lot, r.quantity - r.picked FROM reservations r JOIN stock s ON s.pallet = r.pallet"
        " WHERE r.order_number = ? AND r.picked < r.quantity ORDER BY s.place, s.pallet, r.line", (number,))]


def pick(db, number, line, pallet, cartons):
    """Enter that cartons of a reservation have been taken off the pallet."""
    with db:
        done = db.execute("UPDATE reservations SET picked = picked + ? WHERE order_number = ? AND line = ? AND pallet = ?"
                          " AND ? BETWEEN 1 AND quantity - picked", (cartons, number, line, pallet, cartons))
        if done.rowcount != 1:
            raise Refused(f"order {number} doesn't have {cartons} cartons left to pick from pallet {pallet} for line {line}")
        db.execute("UPDATE stock SET quantity = quantity - ?, reserved = reserved - ? WHERE pallet = ?",
                   (cartons, cartons, pallet))
