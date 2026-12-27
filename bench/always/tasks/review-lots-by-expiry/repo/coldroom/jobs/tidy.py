"""Remove empty pallets that no reservation needs."""


def run(db, today):
    with db:
        gone = [row["pallet"] for row in db.execute(
            "SELECT pallet FROM stock WHERE quantity = 0 AND pallet NOT IN (SELECT pallet FROM reservations) ORDER BY pallet")]
        db.executemany("DELETE FROM stock WHERE pallet = ?", [(pallet,) for pallet in gone])
    return gone
