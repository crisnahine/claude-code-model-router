from tests.helpers import WithShop


class Changing(WithShop):
    def setUp(self):
        super().setUp()
        self.do("place C-001 HARB-1000=6 TAMP-58=1", "2026-11-20")

    def test_other_pieces(self):
        self.do("change 20001 harb-1000=8", "2026-11-21")
        self.assertEqual(self.lines(), [("HARB-1000", 8, 2500, 0), ("TAMP-58", 1, 2790, 0)])

    def test_more_pieces_reach_a_quantity_rate(self):
        self.do("change 20001 HARB-1000=12", "2026-11-21")
        self.assertEqual(self.lines(), [("HARB-1000", 12, 2375, 5), ("TAMP-58", 1, 2790, 0)])

    def test_a_line_more_and_a_line_less(self):
        self.do("add 20001 FILT-250=4", "2026-11-21")
        self.do("remove 20001 TAMP-58", "2026-11-21")
        self.assertEqual(self.lines(), [("HARB-1000", 6, 2500, 0), ("FILT-250", 4, 890, 0)])

    def test_another_customer(self):
        self.do("move 20001 C-002", "2026-11-21")
        self.assertEqual(self.order()["customer"], "C-002")
        self.assertEqual(self.lines(), [("HARB-1000", 6, 2250, 10), ("TAMP-58", 1, 2511, 10)])

    def test_an_agreed_price_stays(self):
        self.do("add 20001 FILT-250=4 --price 8.00", "2026-11-21")
        self.do("change 20001 FILT-250=40", "2026-11-22")
        self.assertEqual(self.lines()[2], ("FILT-250", 40, 800, 0))

    def test_the_history(self):
        self.do("change 20001 HARB-1000=8", "2026-11-21")
        self.do("coupon 20001 AUTUMN26", "2026-11-21")
        self.do("send 20001", "2026-11-23")
        self.assertEqual([(one["on"], one["what"]) for one in self.stored()[0]["history"]],
                         [("2026-11-20", "placed"), ("2026-11-21", "HARB-1000 from 6 to 8"), ("2026-11-21", "coupon AUTUMN26"), ("2026-11-23", "sent")])

    def test_what_has_left_stays_as_it_is(self):
        self.do("send 20001", "2026-11-23")
        before = self.stored()
        for command in ("add 20001 FILT-250=4", "change 20001 HARB-1000=8", "remove 20001 TAMP-58", "move 20001 C-002", "cancel 20001"):
            self.assertEqual(self.desk(command, "2026-11-24"), (2, "", "orderdesk: order 20001 is sent already"))
        self.assertEqual(self.stored(), before)

    def test_what_can_not_be_changed(self):
        for command, text in (("add 20001 TAMP-58=1", "has TAMP-58 already"), ("change 20001 FILT-250=1", "order 20001 has no FILT-250"), ("change 20009 TAMP-58=1", "there is no order 20009")):
            self.assertIn(text, self.desk(command, "2026-11-21")[2])
        self.do("remove 20001 TAMP-58", "2026-11-21")
        self.assertIn("the only line", self.desk("remove 20001 HARB-1000", "2026-11-21")[2])


class Repeating(WithShop):
    def test_the_same_again(self):
        self.do("place C-003 HARB-1000=3 TAMP-58=2 --price TAMP-58=25 --coupon WELCOME", "2026-11-02")
        self.do("repeat 20001", "2026-11-20")
        again = self.order(20002)
        self.assertEqual((again["customer"], again["placed"], again["state"], again["coupon"]), ("C-003", "2026-11-20", "open", None))
        self.assertEqual(self.lines(20002), [("HARB-1000", 3, 2500, 0), ("TAMP-58", 2, 2500, 0)])
        self.assertEqual(self.stored()[1]["history"], [{"on": "2026-11-20", "what": "placed, the same as 20001"}])
