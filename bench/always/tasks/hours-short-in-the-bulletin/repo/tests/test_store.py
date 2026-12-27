import json

from tests.helpers import StoreCase, series


class Segments(StoreCase):
    def segments(self):
        return sorted((self.store / "segments").glob("*.seg"))

    def test_a_full_log_goes_into_a_segment(self):
        self.take("clock TN1 1 0", "clock GR2 1 60", *series("TN1", 1, "2026-08-14T00:00:00Z", 150), *series("GR2", 1, "2026-08-14T00:01:00Z", 49))
        self.assertEqual(self.segments(), [])
        self.take(*series("GR2", 1, "2026-08-14T08:11:00Z", 1))
        header, *rows = self.segments()[0].read_text().splitlines()
        header = json.loads(header)
        self.assertEqual([header["format"], header["rows"], len(rows), len(header["index"])], [1, 200, 200, 7])
        self.assertEqual([header["first"], header["last"]], [["GR2", 1786665600], ["TN1", 1786755000]])
        self.assertEqual((self.store / "log.txt").read_text(), "")

    def test_the_index_leads_to_its_rows(self):
        self.take("clock TN1 1 0", *series("TN1", 1, "2026-08-14T00:00:00Z", 230))
        text = self.segments()[0].read_text()
        rows = text.index("\n") + 1
        for buoy, time, place in json.loads(text[:rows])["index"]:
            self.assertTrue(text[rows + place:].startswith(f"{buoy} {time} "))

    def test_commands_read_the_log_and_all_segments(self):
        for day in range(14, 18):
            self.take("clock TN1 1 0", *series("TN1", 1, f"2026-08-{day}T00:00:00Z", 100, wave=day))
        self.assertEqual(len(self.segments()), 2)
        self.assertEqual(len(self.run_command("readings", "TN1", "2026-08-14T00:00:00Z", "2026-08-18T00:00:00Z")), 400)

    def test_tidy(self):
        for wave in (10, 20, 30):
            self.take("clock TN1 1 0", *series("TN1", 1, "2026-08-14T00:00:00Z", 200, wave=wave))
        before = self.run_command("readings", "TN1", "2026-08-14T00:00:00Z", "2026-08-16T00:00:00Z")
        self.assertEqual(self.run_command("tidy"), ["3 segments"])
        self.assertEqual([path.name for path in self.segments()], ["000004.seg"])
        self.assertEqual(self.run_command("readings", "TN1", "2026-08-14T00:00:00Z", "2026-08-16T00:00:00Z"), before)
        self.assertEqual(before[0], "2026-08-14T00:00:00Z 3.0 10.0 1010.0")

    def test_take_tidies_when_there_are_more_than_eight(self):
        for hour in range(9):
            self.take("clock TN1 1 0", *series("TN1", 1, f"2026-08-14T0{hour}:00:00Z", 200))
        self.assertEqual(len(self.segments()), 1)
