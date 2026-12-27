from tests.helpers import HallCase


class Statements(HallCase):
    def test_a_week(self):
        self.add("2026-11-09", "buyer", buyer="B1", name="Quayle")
        self.add("2026-11-12", "landed", vessel="AV-7", boxes=[[1, "cod", 3, 289], [2, "cod", 3, 314], [3, "cod", 4, 240]])
        self.add("2026-11-12", "offered", clock="A", lot="L-0001", boxes=[1, 2, 3])
        self.add("2026-11-12", "sold", clock="A", buyer="B1", price=412, count=2)
        self.add("2026-11-12", "passed", clock="A")
        self.assertEqual(self.run_command("statement", "AV-7", "2026-W46"), [
            "Statement 2026-W46 for AV-7 Marigold", "",
            "12 Nov  L-0001  2 boxes, 60.3 kg at 4.12 = 248.44", "",
            "Fish: 248.44", "Harbour dues: 7.95", "Landing of 3 boxes: 1.35", "To be paid out: 239.14",
            "Not sold: 1 boxes, 24.0 kg"])

    def test_two_boxes_with_one_label(self):
        self.add("2026-11-02", "buyer", buyer="B1", name="Quayle")
        for day, weight in (("2026-11-03", 200), ("2026-11-24", 100)):
            self.add(day, "landed", vessel="AV-9", boxes=[[7, "hake", 2, weight]])
            self.add(day, "offered", clock="B", lot="L-" + day[-2:], boxes=[7])
            self.add(day, "sold", clock="B", buyer="B1", price=500)
        self.add("2026-11-24", "box.reweighed", box=7, weight=120)
        self.assertIn("Fish: 100.00", self.run_command("statement", "AV-9", "2026-W45"))
        self.assertIn("Fish: 60.00", self.run_command("statement", "AV-9", "2026-W48"))
