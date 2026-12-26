import unittest

from stockroom.errors import LimitExceeded, NotEnoughStock
from stockroom.models import OrderLine
from tests.support import StockTest, lines


class CheckoutTest(StockTest):
    def test_preview(self):
        notes = self.app.checkout.preview(lines(TENT_DUO=12, STOVE_1=1) + [OrderLine("ROPE-60", 8)], "web")
        self.assertEqual(notes, [("TENT-DUO", "only 11 left"), ("STOVE-1", "in stock"), ("ROPE-60", "only 7 left")])

    def test_takes_the_first_warehouse_that_has_all(self):
        self.assertEqual(self.app.checkout.place_order("F00000010", lines(STOVE_1=2), "web").warehouse, "HAL")
        self.assertEqual(self.app.checkout.place_order("F00000011", lines(ROPE_60=1), "web").warehouse, "HAL-2")
        self.assertEqual(self.available("ROPE-60", "HAL-2"), 6)

    def test_lines_for_the_same_item_add_up(self):
        placed = self.app.checkout.place_order("F00000012", lines(STOVE_1=1) + lines(STOVE_1=1), "web")
        self.assertEqual(placed.lines, (OrderLine("STOVE-1", 2),))

    def test_no_warehouse_has_all(self):
        with self.assertRaises(NotEnoughStock):
            self.app.checkout.place_order("F00000013", lines(TENT_DUO=1, ROPE_60=1), "web")

    def test_a_low_item_is_limited(self):
        with self.assertRaises(LimitExceeded):
            self.app.checkout.place_order("F00000014", lines(ROPE_60=3), "web")
        self.app.checkout.place_order("F00000014", lines(ROPE_60=2), "web")


class ApiTest(StockTest):
    def get(self, path, **query):
        return self.app.api.handle("GET", path, query)

    def test_stock_pages(self):
        self.assertEqual(self.get("/stock/stove-1"), (200, {"sku": "STOVE-1", "available": 18}))
        status, page = self.get("/stock/NOR/mat-foam,KIT-WEEKEND")
        self.assertEqual((status, page["levels"]),
                         (200, [{"sku": "MAT-FOAM", "available": 9}, {"sku": "KIT-WEEKEND", "available": 3}]))

    def test_errors(self):
        self.assertEqual(self.get("/stock/STOVE-9")[0], 404)
        self.assertEqual(self.get("/stock/STOVE-1", channel="phone")[0], 400)
        self.assertEqual(self.get("/stock/HAL/,")[0], 400)
        self.assertEqual(self.get("/elsewhere")[0], 404)

    def test_order(self):
        body = {"order": "F00000020", "lines": [{"sku": "stove-1", "quantity": 1}]}
        self.assertEqual(self.app.api.handle("POST", "/orders", body=body),
                         (201, {"order": "F00000020", "warehouse": "HAL"}))
        self.assertEqual(self.app.api.handle("POST", "/orders", body=body)[0], 400)
        self.assertEqual(self.app.api.handle("POST", "/orders", body={"order": "F00000021", "lines": []})[0], 400)

    def test_cache_page(self):
        self.get("/stock/STOVE-1")
        self.get("/stock/STOVE-1")
        status, counters = self.get("/internal/cache")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(counters["hits"], 1)


class StockPageTest(StockTest):
    def test_correct_shows_the_new_count(self):
        page = self.app.page.correct("TENT-DUO", "HAL", -1, "torn", "mjelde")
        self.assertEqual(page["warehouses"][0], {"warehouse": "HAL", "on_hand": 7, "reserved": 0,
                                                 "available": {"web": 7, "shop": 7, "marketplace": 7}})
        self.assertEqual(page["movements"][0]["reason"], "adjusted: torn (mjelde)")
        self.assertEqual(page["kits"], ["KIT-WEEKEND"])


if __name__ == "__main__":
    unittest.main()
