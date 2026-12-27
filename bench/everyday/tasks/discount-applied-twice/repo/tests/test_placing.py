from tests.helpers import WithShop


class Placing(WithShop):
    def test_a_customer_without_a_rate_pays_the_list_price(self):
        self.do("place C-001 HARB-1000=6 TAMP-58=1", "2026-11-20")
        self.assertEqual(self.lines(), [("HARB-1000", 6, 2500, 0), ("TAMP-58", 1, 2790, 0)])

    def test_the_price_of_the_day(self):
        self.do("place C-001 HARB-1000=6", "2026-04-30")
        self.assertEqual(self.lines(), [("HARB-1000", 6, 2400, 0)])

    def test_the_standing_rate_of_the_day(self):
        self.do("place C-002 FILT-250=10", "2026-06-30")
        self.do("place C-002 FILT-250=10", "2026-07-01")
        self.assertEqual(self.lines(20001), [("FILT-250", 10, 828, 7)])
        self.assertEqual(self.lines(20002), [("FILT-250", 10, 801, 10)])

    def test_the_highest_rate_alone(self):
        self.do("place C-001 HARB-1000=24 FILT-250=2", "2026-10-31")
        self.assertEqual(self.lines(20001), [("HARB-1000", 24, 2275, 9), ("FILT-250", 2, 819, 8)])
        self.do("place C-002 HARB-1000=24 FILT-250=2", "2026-10-31")
        self.assertEqual(self.lines(20002), [("HARB-1000", 24, 2250, 10), ("FILT-250", 2, 801, 10)])

    def test_an_agreed_price_gets_no_discount(self):
        self.do("place C-002 HARB-1000=24 --price harb-1000=21.50", "2026-10-31")
        self.assertEqual(self.lines(), [("HARB-1000", 24, 2150, 0)])
        self.assertTrue(self.order()["lines"][0]["agreed"])

    def test_what_is_stored(self):
        self.do("place c-002 filt-250=3 --coupon welcome", "2026-11-20")
        self.assertEqual(self.stored(), [{
            "number": 20001, "customer": "C-002", "placed": "2026-11-20", "state": "open", "coupon": "WELCOME",
            "lines": [{"sku": "FILT-250", "quantity": 3, "unit": 801, "rate": 10, "agreed": False}],
            "history": [{"on": "2026-11-20", "what": "placed"}]}])

    def test_what_can_not_be_placed(self):
        for command, text in (("place C-009 FILT-250=1", "there is no customer C-009"), ("place C-001 FILT-500=1", "there is no product FILT-500"),
                              ("place C-001 FILT-250=0", "0 pieces"), ("place C-001 FILT-250=1 filt-250=2", "FILT-250 is on the order twice"),
                              ("place C-001 FILT-250=1 --price TAMP-58=20", "isn't on the order"), ("place C-001 FILT-250", "not like HARB-1000=6")):
            code, out, error = self.desk(command, "2026-11-20")
            self.assertEqual((code, out), (2, ""))
            self.assertIn(text, error)
        self.assertEqual(self.stored(), [])
