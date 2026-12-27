from tests.helpers import StoreCase, series


class Bulletin(StoreCase):
    def test_a_line_for_each_hour(self):
        self.take("clock TN1 1 0", *series("TN1", 1, "2026-08-14T01:00:00Z", 6), "TN1 1 2026-08-14T02:00:00Z 2.5 14.1 1009.9")
        lines = self.run_command("bulletin", "2026-08-14")
        self.assertEqual(len(lines), 25)
        self.assertEqual(lines[1:5], ["TN1  00     0     -      -        -", "TN1  01     6   2.0   10.0   1010.0",
                                      "TN1  02     1   2.5   14.1   1009.9", "TN1  03     0     -      -        -"])

    def test_the_clock_is_put_right(self):
        self.take("clock TN1 7 95", "TN1 7 2026-08-14T09:01:30Z 1.4 9.8 1016.2")
        self.assertEqual(self.run_command("bulletin", "2026-08-14")[9:11],
                         ["TN1  08     1   1.4    9.8   1016.2", "TN1  09     0     -      -        -"])

    def test_the_reading_that_came_last_counts(self):
        self.take("clock TN1 1 0", "TN1 1 2026-08-14T01:00:00Z 9.9 99.9 1016.2")
        self.take("TN1 1 2026-08-14T01:00:00Z 1.0 5.0 1016.2")
        self.assertEqual(self.run_command("bulletin", "2026-08-14")[2], "TN1  01     1   1.0    5.0   1016.2")


class Others(StoreCase):
    def test_readings(self):
        self.take("clock TN1 1 -30", *series("TN1", 1, "2026-08-14T01:00:00Z", 6))
        self.assertEqual(self.run_command("readings", "TN1", "2026-08-14T01:10:30Z", "2026-08-14T01:30:30Z"),
                         ["2026-08-14T01:10:30Z 2.0 10.0 1010.1", "2026-08-14T01:20:30Z 2.0 10.0 1010.2"])

    def test_latest_with_the_change_of_the_pressure(self):
        self.take("clock TN1 1 0", "clock GR2 4 12", *series("TN1", 1, "2026-08-14T01:00:00Z", 19),
                  "GR2 4 2026-08-14T03:00:12Z 0.4 3.0 1012.0")
        self.assertEqual(self.run_command("latest"), ["GR2  2026-08-14T03:00:00Z 0.4 3.0 1012.0 -",
                                                      "TN1  2026-08-14T04:00:00Z 2.0 10.0 1011.8 +1.8"])

    def test_gaps(self):
        self.take("clock TN1 1 0", *series("TN1", 1, "2026-08-14T01:00:00Z", 3), *series("TN1", 1, "2026-08-14T02:10:00Z", 3))
        self.assertEqual(self.run_command("gaps", "TN1", "2026-08-14"), ["2026-08-14T01:20:00Z to 2026-08-14T02:10:00Z, 50 min"])
