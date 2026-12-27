"""Who got what of a lot, for the day when a maker calls one back."""


def trace(db, lot):
    """(order, customer, status, cartons) for each order with goods of a lot."""
    return [tuple(row) for row in db.execute(
        "SELECT o.number, o.customer, o.status, SUM(r.quantity) FROM reservations r"
        " JOIN stock s ON s.pallet = r.pallet JOIN orders o ON o.number = r.order_number"
        " WHERE s.lot = ? GROUP BY o.number ORDER BY o.number", (lot,))]
