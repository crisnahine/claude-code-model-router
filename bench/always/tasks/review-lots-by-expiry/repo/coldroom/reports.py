"""Lists for the desk."""
from coldroom import days


def halls(db):
    """(product, pallets, cartons) for all that is in the house."""
    return [tuple(row) for row in db.execute(
        "SELECT sku, COUNT(*), SUM(quantity) FROM stock WHERE quantity > 0 GROUP BY sku ORDER BY sku")]


def expiring(db, today, within):
    """(expiry date, pallet, product, lot, place, cartons, hold) for what expires in the next days, the first in front."""
    return [tuple(row) for row in db.execute(
        "SELECT expires, pallet, sku, lot, place, quantity, hold FROM stock"
        " WHERE quantity > 0 AND expires BETWEEN ? AND ? ORDER BY expires, pallet", (today, days.after(today, within)))]
