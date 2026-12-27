import unittest

from coldroom import allocation, db as database, picking, stock
from coldroom.trace import trace
from tests.support import new_order, store


class GoingOver(unittest.TestCase):
    def test_pallets_get_a_lot_and_a_date(self):
        db = store(upto=4)
        with db:
            db.execute("INSERT INTO stock VALUES (17, 'PEAS', 'R02-05-2', '2026-09-01', 40, 5)")
            db.execute("INSERT INTO sent VALUES (3, 1, 9, 'PEAS', 12)")
        self.assertEqual(database.migrate(db), ["0005_lots.sql"])
        self.assertEqual(tuple(stock.pallet(db, 17)), (17, "PEAS", "R02-05-2", "2026-09-01", 40, 5, "OLD-17", "2027-10-06", None))
        self.assertEqual(db.execute("SELECT lot FROM sent").fetchone()["lot"], "OLD-9")


class Trace(unittest.TestCase):
    def test_reserved_and_picked(self):
        db = store()
        pallets = [stock.receive(db, "PEAS", f"R02-0{n}-1", 10, "2026-10-01", "B77", "2027-02-01") for n in (1, 2)]
        for number, customer in ((1, "HARBOUR"), (2, "NORTH")):
            new_order(db, number, customer, ("PEAS", 8))
            allocation.reserve(db, number)
        picking.pick(db, 1, 1, pallets[0], 8)
        self.assertEqual(trace(db, "B77"), [(1, "HARBOUR", "reserved", 8), (2, "NORTH", "reserved", 8)])
        self.assertEqual(trace(db, "B78"), [])


if __name__ == "__main__":
    unittest.main()
