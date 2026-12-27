from tests.helpers import HallCase


class Snapshots(HallCase):
    def setUp(self):
        super().setUp()
        self.every(4)
        self.add("2026-10-30", "buyer", buyer="B1", name="Quayle")
        self.add("2026-10-30", "landed", vessel="AV-7", boxes=[[1, "cod", 3, 289], [2, "cod", 3, 314], [3, "cod", 4, 240]])
        self.add("2026-10-30", "offered", clock="A", lot="L-0001", boxes=[1, 2, 3])

    def test_one_is_written_when_it_is_due(self):
        self.assertEqual(self.run_command("status")[1:], ["Started from: 0", "Read after that: 3"])
        self.add("2026-10-30", "sold", clock="A", buyer="B1", price=412, count=1)
        self.assertEqual(self.run_command("status")[1:], ["Started from: 0", "Read after that: 4"])
        self.add("2026-11-02", "crates.back", buyer="B1", count=1)
        self.assertEqual(self.run_command("status"), ["Events in the journal: 5", "Started from: 4", "Read after that: 1"])

    def test_the_commands_print_the_same(self):
        self.add("2026-10-30", "sold", clock="A", buyer="B1", price=412, count=1)
        asked = [("invoice", "B1", "2026-W44"), ("statement", "AV-7", "2026-W44"), ("day", "2026-10-30"), ("clocks",), ("crates",)]
        first = self.run_command(*asked[0])  # writes the snapshot
        self.assertEqual(self.run_command("status")[1], "Started from: 4")
        self.assertEqual(self.run_command(*asked[0]), first)
        self.assertEqual(self.run_command("clocks"), ["A: L-0001, 2 of 3 boxes left, next 00002, 00003"])

    def test_a_line_that_is_still_being_written(self):
        with open(self.data / "journal" / "2026-10.jsonl", "a", encoding="utf-8") as file:
            file.write('{"seq": 4, "at": "2026-10-30T06:00')
        self.assertEqual(self.run_command("status")[0], "Events in the journal: 3")
