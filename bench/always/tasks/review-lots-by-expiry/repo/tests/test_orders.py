import unittest

from coldroom import allocation, picking, shipping, stock
from coldroom.errors import NotEnough, Refused
from tests.support import new_order, reserved, store


class Orders(unittest.TestCase):
    def setUp(self):
        self.db = store()
        self.first = stock.receive(self.db, "PEAS", "R02-05-2", 40, "2026-10-01", "B77", "2027-02-01")
        self.second = stock.receive(self.db, "PEAS", "R02-01-1", 60, "2026-09-01", "B71", "2027-08-01")

    def test_what_expires_first_goes_first(self):
        new_order(self.db, 1, "HARBOUR", ("PEAS", 50))
        allocation.reserve(self.db, 1)
        self.assertEqual(reserved(self.db, 1), {self.first: 40, self.second: 10})

    def test_too_few_days_left(self):
        short = stock.receive(self.db, "PEAS", "R02-02-1", 20, "2026-10-01", "B60", "2026-12-09")
        enough = stock.receive(self.db, "PEAS", "R02-02-2", 20, "2026-10-01", "B61", "2026-12-10")
        new_order(self.db, 1, "HARBOUR", ("PEAS", 30))
        allocation.reserve(self.db, 1)
        self.assertEqual(reserved(self.db, 1), {enough: 20, self.first: 10})
        self.assertEqual(stock.pallet(self.db, short)["reserved"], 0)

    def test_goods_without_a_date_come_last(self):
        ice = [stock.receive(self.db, "ICE", f"R03-0{n}-1", 10, "2026-10-01", "I1") for n in (1, 2)]
        dated = stock.receive(self.db, "ICE", "R03-03-1", 10, "2026-10-01", "I2", "2028-01-01")
        new_order(self.db, 1, "HARBOUR", ("ICE", 15))
        allocation.reserve(self.db, 1)
        self.assertEqual(reserved(self.db, 1), {dated: 10, ice[0]: 5})

    def test_a_hold(self):
        self.assertEqual(stock.hold(self.db, self.first, "torn foil"), "torn foil")
        self.assertEqual(stock.hold(self.db, self.first, "thawed"), "torn foil")
        new_order(self.db, 1, "HARBOUR", ("PEAS", 5))
        allocation.reserve(self.db, 1)
        self.assertEqual(reserved(self.db, 1), {self.second: 5})

    def test_all_or_nothing(self):
        new_order(self.db, 1, "HARBOUR", ("PEAS", 10), ("COD", 1))
        with self.assertRaises(NotEnough):
            allocation.reserve(self.db, 1)
        self.assertEqual(stock.pallet(self.db, self.first)["reserved"], 0)

    def test_cancel(self):
        new_order(self.db, 1, "HARBOUR", ("PEAS", 50))
        allocation.reserve(self.db, 1)
        allocation.cancel(self.db, 1)
        self.assertEqual([stock.pallet(self.db, each)["reserved"] for each in (self.first, self.second)], [0, 0])

    def test_the_pick_list_follows_the_places(self):
        new_order(self.db, 1, "HARBOUR", ("PEAS", 50))
        allocation.reserve(self.db, 1)
        self.assertEqual([row[0] for row in picking.pick_list(self.db, 1)], ["R02-01-1", "R02-05-2"])

    def test_pick_and_send(self):
        new_order(self.db, 1, "NORTH", ("PEAS", 30))
        allocation.reserve(self.db, 1)
        note = shipping.delivery_note(self.db, 1)
        self.assertIn("arrives 2026-11-12", note)
        self.assertIn("30  PEAS  B77  2027-02-01", note)
        picking.pick(self.db, 1, 1, self.first, 10)
        with self.assertRaises(Refused):
            shipping.send(self.db, 1)
        picking.pick(self.db, 1, 1, self.first, 20)
        shipping.send(self.db, 1)
        row = stock.pallet(self.db, self.first)
        self.assertEqual((row["quantity"], row["reserved"], reserved(self.db, 1)), (10, 0, {}))


if __name__ == "__main__":
    unittest.main()
