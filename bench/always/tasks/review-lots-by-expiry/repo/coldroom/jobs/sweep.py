"""Put a hold on what has expired."""


def run(db, today):
    with db:
        expired = [row["pallet"] for row in db.execute(
            "SELECT pallet FROM stock WHERE expires <= ? AND hold IS NULL ORDER BY pallet", (today,))]
        db.executemany("UPDATE stock SET hold = 'expired' WHERE pallet = ? AND hold IS NULL", [(pallet,) for pallet in expired])
    return expired
