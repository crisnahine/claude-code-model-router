"""Fill the empty pick places on the floor from the reserve above."""


def run(db, today):
    moved = []
    with db:
        for product in db.execute("SELECT sku, pick_place FROM products WHERE pick_place IS NOT NULL ORDER BY sku").fetchall():
            if db.execute("SELECT 1 FROM stock WHERE place = ? AND quantity > 0", (product["pick_place"],)).fetchone():
                continue
            pallet = db.execute("SELECT pallet FROM stock WHERE sku = ? AND quantity > 0 AND place <> ?"
                                " ORDER BY arrived, pallet LIMIT 1", (product["sku"], product["pick_place"])).fetchone()
            if pallet:
                db.execute("UPDATE stock SET place = ? WHERE pallet = ?", (product["pick_place"], pallet["pallet"]))
                moved.append(pallet["pallet"])
    return moved
