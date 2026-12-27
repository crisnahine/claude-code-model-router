from shop import admin
from tests.support import ShopCase


class Commands(ShopCase):
    def run_command(self, *argv):
        return admin.run(self.conn, self.gateway, admin._parser().parse_args(argv))

    def test_products_and_stock(self):
        self.assertEqual(self.run_command("add-product", "VASE-2", "Glass vase", "24.50", "EUR"), "VASE-2 is on sale")
        self.assertEqual(self.run_command("receive", "VASE-2", "8", "note-55"), "VASE-2: 8 in stock")

    def test_refund_of_some_units(self):
        order = self.delivered_order(("MUG-7", 4))
        line = order.lines[0].id
        text = self.run_command("refund", str(order.id), "--item", f"{line}:3", "--as", "staff-nell")
        self.assertEqual(text, "refund 1: \u20ac37.50, processing")

    def test_refund_of_the_whole_order(self):
        order = self.delivered_order(("MUG-7", 2))
        text = self.run_command("refund", str(order.id), "--reason", "never arrived", "--as", "staff-nell")
        self.assertEqual(text, "refund 1: \u20ac29.95, processing")
