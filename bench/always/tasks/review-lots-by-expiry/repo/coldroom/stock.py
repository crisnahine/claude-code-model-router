"""Pallets: coming in, moving, counting, holds."""
from coldroom.errors import Refused


def pallet(db, number):
    row = db.execute("SELECT * FROM stock WHERE pallet = ?", (number,)).fetchone()
    if row is None:
        raise Refused(f"there is no pallet {number}")
    return row


def receive(db, sku, place, quantity, today, lot, expires=None):
    """Enter a pallet that has come in, with the lot and the expiry date of its label. Returns its number."""
    if db.execute("SELECT 1 FROM products WHERE sku = ?", (sku,)).fetchone() is None:
        raise Refused(f"there is no product {sku}")
    if quantity < 1:
        raise Refused("a pallet has at least one carton")
    if not lot.strip():
        raise Refused("the lot is missing")
    with db:
        return db.execute("INSERT INTO stock (sku, place, arrived, quantity, lot, expires) VALUES (?, ?, ?, ?, ?, ?)",
                          (sku, place, today, quantity, lot, expires)).lastrowid


def move(db, number, place):
    """Enter that a pallet stands somewhere else now."""
    pallet(db, number)
    with db:
        db.execute("UPDATE stock SET place = ? WHERE pallet = ?", (place, number))


def recount(db, number, counted):
    """Enter how many cartons are on a pallet. Promised ones can't be counted away."""
    with db:
        done = db.execute("UPDATE stock SET quantity = ? WHERE pallet = ? AND reserved <= ?", (counted, number, counted))
    if done.rowcount != 1:
        raise Refused(f"pallet {number} has {pallet(db, number)['reserved']} cartons reserved, more than {counted}")


def hold(db, number, reason):
    """Put a hold on a pallet for the quality desk. Returns the reason that holds now."""
    pallet(db, number)
    with db:
        db.execute("UPDATE stock SET hold = ? WHERE pallet = ? AND hold IS NULL", (reason, number))
    return pallet(db, number)["hold"]
