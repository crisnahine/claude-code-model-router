import unittest
from datetime import date, datetime

from fellboard.log import LogError
from tests.helpers import DAY, Office

LOG = """\
07:52 checked crow  # Ilse
08:20 gust ridge 9
08:05 fault mill  # chain

08:20 gust ridge 10
"""


class Reading(unittest.TestCase):
    def test_in_order_of_time(self):
        entries = Office(self, logs={DAY: LOG}).log.read(date(2027, 1, 16))
        self.assertEqual([(f"{one.at:%H:%M}", one.kind, one.subject, one.value) for one in entries],
                         [("07:52", "checked", "crow", None), ("08:05", "fault", "mill", None), ("08:20", "gust", "ridge", 9),
                          ("08:20", "gust", "ridge", 10)])
        self.assertEqual(entries[1].note, "chain")

    def test_a_day_without_a_log(self):
        self.assertEqual(Office(self).log.read(date(2027, 1, 16)), [])

    def test_mistakes_name_the_line(self):
        for line in ("8 checked crow", "08:00 greased crow", "08:00 checked raven", "08:00 gust ridge", "08:00 gust ridge 100",
                     "08:00 checked crow 3", "08:00"):
            with self.assertRaisesRegex(LogError, "line 2"):
                Office(self, logs={DAY: "07:00 checked crow\n" + line}).log.read(date(2027, 1, 16))


class Adding(unittest.TestCase):
    def test_add(self):
        office = Office(self)
        self.assertEqual(office("add", "gust", "ridge", "14", "--at", f"{DAY}T09:40", "--note", "Jon"), (0, "09:40 gust of 14 m/s at Ridge (Jon)"))
        self.assertEqual((office.folder / "log" / f"{DAY}.log").read_text(encoding="utf-8"), "09:40 gust ridge 14  # Jon\n")
        self.assertEqual(office.log.read(date(2027, 1, 16))[0].at, datetime(2027, 1, 16, 9, 40))

    def test_nothing_is_written_after_a_mistake(self):
        office = Office(self)
        for words in (["gust", "ridge", "150"], ["checked", "nowhere"], ["ridge"], ["gust", "ridge", "-1"]):
            code, said = office("add", "--at", f"{DAY}T09:40", "--", *words)
            self.assertEqual((code, said[:11]), (1, "fellboard: "))
        self.assertEqual(list((office.folder / "log").iterdir()), [])


class Showing(unittest.TestCase):
    def test_log(self):
        self.assertEqual(Office(self, logs={DAY: LOG})("log", "--on", DAY)[1].splitlines(), [
            "07:52 Crow Chair checked (Ilse)", "08:05 Mill Tow has a fault (chain)", "08:20 gust of 9 m/s at Ridge", "08:20 gust of 10 m/s at Ridge"])

    def test_wind(self):
        self.assertEqual(Office(self, logs={DAY: LOG})("wind", "--at", f"{DAY}T08:25")[1].splitlines(), [
            "Ridge: 10 m/s, 5 min ago", "Saddle: no reading today", "Summit: no reading today"])


if __name__ == "__main__":
    unittest.main()
