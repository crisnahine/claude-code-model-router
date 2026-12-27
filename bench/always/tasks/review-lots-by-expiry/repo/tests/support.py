"""A small cold store to test with."""
from coldroom import db as database


def store(upto=None):
    db = database.connect()
    database.migrate(db, upto)
    with db:
        db.executemany("INSERT INTO products VALUES (?, ?, ?)", [
            ("PEAS", "Garden peas 2.5 kg", "R01-01-0"), ("COD", "Cod fillets 5 kg", "R01-02-0"), ("ICE", "Crushed ice", None)])
        db.executemany("INSERT INTO customers (code, name, days_under_way) VALUES (?, ?, ?)", [
            ("HARBOUR", "Harbour Canteens", 0), ("NORTH", "Northway Shops", 2)])
        if upto is None:
            db.execute("UPDATE customers SET min_days = 30 WHERE code = 'HARBOUR'")
        db.executemany("INSERT INTO shelf_lives VALUES (?, ?)", [("PEAS", 400), ("COD", 180)])
    return db


def new_order(db, number, customer, *lines, ship_on="2026-11-10"):
    """lines are (product, cartons)."""
    with db:
        db.execute("INSERT INTO orders (number, customer, ship_on) VALUES (?, ?, ?)", (number, customer, ship_on))
        db.executemany("INSERT INTO lines VALUES (?, ?, ?, ?)", [(number, n, *line) for n, line in enumerate(lines, 1)])


def reserved(db, number):
    """{pallet: cartons} of an order"""
    return {row["pallet"]: row["quantity"] for row in db.execute("SELECT * FROM reservations WHERE order_number = ?", (number,))}
