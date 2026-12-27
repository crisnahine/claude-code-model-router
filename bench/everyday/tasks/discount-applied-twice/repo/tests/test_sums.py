from tests.helpers import WithShop


class Sums(WithShop):
    def sums(self, number=20001):
        order = self.order(number)
        return [order[key] for key in ("goods", "coupon_off", "delivery", "vat", "total")]

    def test_delivery_and_vat(self):
        self.do("place C-001 HARB-1000=2", "2026-11-20")
        self.assertEqual(self.sums(), [5000, 0, 450, 436, 5886])

    def test_free_delivery(self):
        self.do("place C-001 HARB-1000=3", "2026-11-20")
        self.assertEqual(self.sums(), [7500, 0, 0, 600, 8100])

    def test_a_coupon_can_cost_the_free_delivery(self):
        self.do("place C-001 HARB-1000=2 FILT-250=2 --coupon WELCOME", "2026-11-20")
        self.assertEqual(self.sums(), [6780, 1000, 450, 498, 6728])

    def test_a_coupon_that_asks_for_more(self):
        self.do("place C-003 HARB-1000=3 --coupon AUTUMN26", "2026-11-20")
        self.assertEqual(self.sums(), [7500, 0, 1400, 712, 9612])
        self.do("change 20001 HARB-1000=5", "2026-11-20")
        self.assertEqual(self.sums(), [12500, 625, 1400, 1062, 14337])


class Pages(WithShop):
    def test_the_invoice(self):
        self.do("place C-002 HARB-1000=2 TAMP-58=1 --price TAMP-58=25.00", "2026-11-20")
        page = self.desk("invoice 20001")[1].splitlines()
        self.assertEqual(page[:5], ["Brackenhollow Roasters", "Invoice for order 20001 of 2026-11-20", "", "Hollow Oak Inn", "Netherby"])
        self.assertEqual(page[6].split(), ["2", "x", "Harbour", "Espresso", "1000", "g", "22.50", "45.00", "-10", "%"])
        self.assertEqual(page[7].split(), ["1", "x", "Tamper", "58", "mm", "25.00", "25.00", "agreed"])
        self.assertEqual([line.split()[-1] for line in page[9:13]], ["70.00", "7.50", "6.20", "83.70"])

    def test_the_lists(self):
        self.do("place C-001 HARB-1000=2 FILT-250=1", "2026-10-02")
        self.do("place C-003 HARB-1000=3", "2026-10-05")
        self.do("place C-001 TAMP-58=1", "2026-11-05")
        self.do("send 20002", "2026-11-06")
        self.assertEqual([line.split()[0] for line in self.desk("orders --customer C-001")[1].splitlines()], ["20001", "20003"])
        self.assertEqual([line.split()[0] for line in self.desk("orders --open")[1].splitlines()], ["20001", "20003"])
        self.assertEqual([line.split() for line in self.desk("roast")[1].splitlines()], [["Harbour", "Espresso", "2.00", "kg"], ["Mill", "Lane", "Filter", "0.25", "kg"]])
        self.assertEqual([line.split() for line in self.desk("month 2026-10")[1].splitlines()], [["C-003", "Pier", "Kiosk", "1", "89.00"], ["C-001", "Café", "Lantern", "1", "63.40"]])
