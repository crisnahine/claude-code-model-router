from tests.helpers import HallCase


class Invoices(HallCase):
    def setUp(self):
        super().setUp()
        self.add("2026-11-09", "buyer", buyer="B1", name="Quayle")
        self.add("2026-11-09", "buyer", buyer="B2", name="Osk & Lind")
        self.add("2026-11-12", "landed", vessel="AV-7", boxes=[[1, "cod", 3, 289], [2, "cod", 3, 314], [3, "cod", 4, 240]])
        self.add("2026-11-12", "offered", clock="A", lot="L-0001", boxes=[1, 2, 3])
        self.add("2026-11-12", "sold", clock="A", buyer="B1", price=412, count=2)

    def test_a_week(self):
        self.add("2026-11-13", "crates.back", buyer="B1", count=5)
        self.assertEqual(self.run_command("invoice", "B1", "2026-W46"), [
            "Invoice 2026-W46 for Quayle (B1)", "",
            "12 Nov  L-0001  60.3 kg at 4.12 = 248.44",
            "        00001  cod 3  28.9 kg",
            "        00002  cod 3  31.4 kg", "",
            "Fish: 248.44", "Handling: 3.73", "Crates, 2 taken and 5 back: -10.50", "To pay: 241.67"])

    def test_a_box_that_is_weighed_again_after_the_sale(self):
        self.add("2026-11-12", "box.reweighed", box=2, weight=300)
        self.assertIn("        00002  cod 3  30.0 kg", self.run_command("invoice", "B1", "2026-W46"))

    def test_a_box_that_comes_back(self):
        self.add("2026-11-12", "box.returned", box=1)
        lines = self.run_command("invoice", "B1", "2026-W46")
        self.assertIn("12 Nov  L-0001  31.4 kg at 4.12 = 129.37", lines)
        self.assertNotIn("        00001  cod 3  28.9 kg", lines)

    def test_one_invoice_for_two_numbers(self):
        self.add("2026-11-12", "sold", clock="A", buyer="B2", price=400)
        self.add("2026-11-13", "buyer.merged", buyer="B2", into="B1")
        lines = self.run_command("invoice", "B2", "2026-W46")
        self.assertEqual(lines[0], "Invoice 2026-W46 for Quayle (B1, B2)")
        self.assertIn("Fish: 344.44", lines)
        self.assertEqual(self.run_command("crates"), ["B1, B2  Quayle: 3"])

    def test_an_unknown_buyer(self):
        with self.assertRaises(AssertionError):
            self.run_command("invoice", "B9", "2026-W46")
