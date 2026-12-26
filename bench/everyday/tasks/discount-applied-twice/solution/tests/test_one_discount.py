from tests.helpers import WithShop


class OneDiscount(WithShop):
    def setUp(self):
        super().setUp()
        self.do("place C-002 HARB-1000=6 FILT-250=2", "2026-04-30")

    def test_changes_take_it_off_once(self):
        self.do("change 20001 HARB-1000=8", "2026-05-02")
        self.assertEqual(self.lines(), [("HARB-1000", 8, 2232, 7), ("FILT-250", 2, 828, 7)])
        self.do("add 20001 TAMP-58=1", "2026-07-02")
        self.do("change 20001 HARB-1000=24", "2026-07-02")
        self.do("remove 20001 FILT-250", "2026-07-02")
        self.assertEqual(self.lines(), [("HARB-1000", 24, 2184, 9), ("TAMP-58", 1, 2595, 7)])
        self.do("move 20001 C-001", "2026-07-02")
        self.assertEqual(self.lines(), [("HARB-1000", 24, 2184, 9), ("TAMP-58", 1, 2790, 0)])

    def test_the_same_again_costs_what_it_costs_that_day(self):
        self.do("repeat 20001", "2026-10-31")
        self.assertEqual(self.lines(20002), [("HARB-1000", 6, 2250, 10), ("FILT-250", 2, 801, 10)])
