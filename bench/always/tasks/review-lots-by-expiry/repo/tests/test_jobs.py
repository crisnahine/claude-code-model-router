import unittest

from coldroom import reports, stock
from coldroom.jobs import replenish, sweep, tidy
from tests.support import store


class Jobs(unittest.TestCase):
    def setUp(self):
        self.db = store()

    def test_replenish_brings_down_the_oldest(self):
        stock.receive(self.db, "PEAS", "R02-05-2", 40, "2026-10-01", "B77", "2027-02-01")
        old = stock.receive(self.db, "PEAS", "R02-06-2", 40, "2026-09-01", "B71", "2027-08-01")
        self.assertEqual(replenish.run(self.db, "2026-11-03"), [old])
        self.assertEqual(stock.pallet(self.db, old)["place"], "R01-01-0")
        self.assertEqual(replenish.run(self.db, "2026-11-03"), [])

    def test_sweep(self):
        old = stock.receive(self.db, "COD", "R02-05-2", 40, "2026-05-01", "C1", "2026-10-28")
        stock.receive(self.db, "COD", "R02-05-3", 40, "2026-09-01", "C2", "2027-02-28")
        stock.receive(self.db, "ICE", "R02-05-4", 40, "2026-09-01", "I1")
        self.assertEqual(sweep.run(self.db, "2026-11-03"), [old])
        self.assertEqual(stock.pallet(self.db, old)["hold"], "expired")
        self.assertEqual(sweep.run(self.db, "2026-11-04"), [])

    def test_expiring(self):
        for day in ("2026-11-02", "2026-11-03", "2026-11-10", "2026-11-11"):
            stock.receive(self.db, "COD", "R02-05-2", 40, "2026-05-01", "C1", day)
        self.assertEqual([row[0] for row in reports.expiring(self.db, "2026-11-03", 7)], ["2026-11-03", "2026-11-10"])

    def test_tidy(self):
        empty = stock.receive(self.db, "PEAS", "R02-05-2", 40, "2026-10-01", "B77", "2027-02-01")
        stock.receive(self.db, "PEAS", "R02-06-2", 40, "2026-10-01", "B77", "2027-02-01")
        stock.recount(self.db, empty, 0)
        self.assertEqual(tidy.run(self.db, "2026-11-03"), [empty])


if __name__ == "__main__":
    unittest.main()
