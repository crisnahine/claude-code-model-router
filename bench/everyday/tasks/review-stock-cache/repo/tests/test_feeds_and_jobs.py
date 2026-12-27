import csv
import unittest

from stockroom import catalogue, picking, shipping, suppliers
from stockroom.feeds import marketplace, shop_screens
from stockroom.jobs import nightly_count, reorder_report
from stockroom.models import OrderLine
from tests.support import StockTest, lines


class MarketplaceTest(StockTest):
    def test_figures_hold_back_and_cap(self):
        partner = marketplace.Partner("test", "HAL", hold_back=2, max_shown=30)
        self.assertEqual(marketplace.figures(partner, ["MAT-FOAM", "TENT-DUO", "ROPE-60"], self.levels),
                         [("MAT-FOAM", 30), ("TENT-DUO", 6), ("ROPE-60", 0)])

    def test_publish_all_writes_a_file_for_each_partner(self):
        paths = marketplace.publish_all(self.folder, ["STOVE-1"], self.levels, self.clock)
        self.assertEqual([path.name for path in paths], ["overlook.csv", "trailpost.csv"])
        with open(paths[0], encoding="utf-8", newline="") as fh:
            self.assertEqual(list(csv.DictReader(fh)),
                             [{"sku": "STOVE-1", "quantity": "10", "as_of": "2026-11-02T09:00:00+00:00"}])


class ShopScreenTest(StockTest):
    def test_screen(self):
        self.service.transfer("TENT-DUO", "NOR", "SHP", 2)
        self.assertEqual(shop_screens.screen("TENT-DUO", self.levels), {"sku": "TENT-DUO", "here": "few", "tomorrow": "yes"})
        self.assertIsNone(shop_screens.screen("5901234123457", self.levels))


class JobsTest(StockTest):
    def test_nightly_count(self):
        path = self.folder / "count.csv"
        path.write_text("sku,warehouse,count\nTENT-DUO,HAL,4\nTENT-DUO,HAL,3\nSTOVE-1,HAL,12\nKIT-WEEKEND,HAL,2\nSTOVE-9,HAL,1\n",
                        encoding="utf-8")
        result = nightly_count.run(path, self.app.repository, self.clock, self.app.settings.warehouses)
        self.assertEqual((result.counted, result.changed, len(result.refused)), (2, 1, 2))
        self.assertEqual(self.service.get_level("TENT-DUO", "HAL", "web").on_hand, 7)

    def test_reorder_report(self):
        self.service.adjust("STOVE-1", "HAL", -9, "sold in the hall")
        found = reorder_report.rows(self.app.repository, self.levels)
        self.assertEqual([(row.sku, row.left) for row in found], [("STOVE-1", 9)])
        self.assertIn("Brenn & Voss", reorder_report.as_text(found))

    def test_reorder_watcher(self):
        self.service.adjust("STOVE-1", "HAL", -9, "sold in the hall")
        found = self.app.watcher.suggestions()
        self.assertEqual([(entry.sku, entry.on_hand) for entry in found], [("STOVE-1", 9)])
        terms = {"Brenn & Voss": suppliers.Terms("Brenn & Voss", carton=6, lead_days=9, minimum_pieces=12)}
        self.assertEqual(suppliers.purchase_orders(found, terms), {"Brenn & Voss": [suppliers.PurchaseLine("STOVE-1", 12)]})
        self.app.watcher.done("STOVE-1")
        self.assertEqual(self.app.watcher.suggestions(), [])


class OrderPapersTest(StockTest):
    def test_pick_list(self):
        self.app.checkout.place_order("F00000030", lines(KIT_WEEKEND=1), "web")
        found = picking.pick_list("F00000030", self.app.repository, self.levels, "web")
        self.assertEqual([(line.aisle, line.sku, line.quantity, line.left_after) for line in found],
                         [("MAT", "MAT-FOAM", 2, 38), ("STOV", "STOVE-1", 1, 11), ("TENT", "TENT-DUO", 1, 7)])
        self.assertIn("x2", picking.as_text("F00000030", found))

    def test_parcel(self):
        with self.app.repository.snapshot() as view:
            items = {item.sku: item for item in view.items()}
        self.assertEqual(shipping.parcel_for([OrderLine("TENT-DUO", 1)], items, "A").cents, 690)
        self.assertEqual(shipping.parcel_for([OrderLine("MAT-FOAM", 1)], items, "B").cents, 960)
        with self.assertRaises(shipping.NoParcel):
            shipping.parcel_for([OrderLine("TENT-DUO", 12)], items, "A")


class CatalogueTest(StockTest):
    def test_the_shipped_files_load(self):
        folder = catalogue.Path(__file__).resolve().parent.parent / "data"
        count = catalogue.load_items(self.app.repository, folder / "items.csv")
        self.assertGreater(count, 100)
        terms = suppliers.load_terms(folder / "suppliers.json")
        self.assertLessEqual({item.supplier for item in catalogue.read_items(folder / "items.csv") if item.kind == "item"},
                             set(terms))


if __name__ == "__main__":
    unittest.main()
