from tests.helpers import StoreCase, series


class ClockSetBack(StoreCase):
    """KB4's clock is 50 minutes ahead until 10:05, and right from then on."""

    def setUp(self):
        super().setUp()
        self.lines = ["clock KB4 1 3000", "clock KB4 2 0", *series("KB4", 1, "2026-10-12T00:50:00Z", 60), *series("KB4", 2, "2026-10-12T10:05:00Z", 80)]

    def look(self, count):
        bulletin = self.run_command("bulletin", "2026-10-12")
        self.assertEqual([line.split()[2] for line in bulletin[10:13]], ["6", "6", "6"])
        times = [line.split()[0] for line in self.run_command("readings", "KB4", "2026-10-12T00:00:00Z", "2026-10-14T00:00:00Z")]
        self.assertEqual(times, sorted(times))
        self.assertEqual(len(times), count)
        self.assertEqual(self.run_command("gaps", "KB4", "2026-10-12"), [])
        self.assertEqual(self.run_command("latest")[0].split()[1], times[-1])

    def test_in_the_log(self):
        self.take(*self.lines)
        self.look(140)

    def test_in_a_segment(self):
        self.take(*self.lines, "clock TN1 1 0", *series("TN1", 1, "2026-10-12T00:00:00Z", 70))
        self.look(140)

    def test_in_a_segment_that_goes_by_the_clocks(self):
        self.test_in_a_segment()
        path = self.store / "segments" / "000001.seg"
        header, *rows = path.read_text().splitlines()
        header = header.replace('"ordered": true, ', "")
        rows[59:63] = rows[61], rows[59], rows[62], rows[60]
        path.write_text("\n".join([header, *rows]) + "\n")
        self.look(140)
        self.assertEqual(self.run_command("tidy"), ["1 segments"])
        self.look(140)

    def test_one_time_with_two_settings(self):
        early, late = series("KB4", 1, "2026-10-12T00:50:00Z", 100, gust=100), series("KB4", 2, "2026-10-12T00:00:00Z", 100, gust=200)
        self.take(*self.lines[:2], *late, *early, "clock TN1 1 0", *series("TN1", 1, "2026-10-12T00:00:00Z", 10))
        self.assertEqual(self.run_command("bulletin", "2026-10-12")[1], "KB4  00     6   2.0   10.0   1010.0")
        rows = (self.store / "segments" / "000001.seg").read_text().splitlines()[1:]
        self.assertEqual(len(rows), 110)
