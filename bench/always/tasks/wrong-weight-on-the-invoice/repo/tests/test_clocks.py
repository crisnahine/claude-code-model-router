from tests.helpers import HallCase


class Clocks(HallCase):
    def setUp(self):
        super().setUp()
        self.add("2026-11-09", "buyer", buyer="B1", name="Quayle")
        self.add("2026-11-12", "landed", vessel="AV-7", boxes=[[n, "ling", 2, 200 + n] for n in range(1, 8)])
        self.add("2026-11-12", "offered", clock="C", lot="L-0001", boxes=[3, 1, 2, 7, 6])

    def test_what_is_left(self):
        self.add("2026-11-12", "sold", clock="C", buyer="B1", price=310, count=1)
        self.assertEqual(self.run_command("clocks"), ["C: L-0001, 4 of 5 boxes left, next 00001, 00002, 00007"])

    def test_a_lot_goes_off_the_clock(self):
        self.add("2026-11-12", "sold", clock="C", buyer="B1", price=310, count=2)
        self.add("2026-11-12", "sold", clock="C", buyer="B1", price=290)
        self.assertEqual(self.run_command("clocks"), ["The clocks are empty."])
        self.assertEqual(self.run_command("day", "2026-11-12"), ["ling: 5 boxes, 101.9 kg, 303.59", "All: 303.59"])
