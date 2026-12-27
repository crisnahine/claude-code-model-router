import datetime as dt
import unittest

from tests.helpers import ACCOUNTS, CATALOG, account, entry
from tollbook import zones
from tollbook.errors import CatalogError, JournalError
from tollbook.journal import parse, read

START = entry("2026-03-02T09:00:00Z", "start", plan="team", seats=4)


class Days(unittest.TestCase):
    def test_day_at_the_customers_place(self):
        late = [zones.moment("2026-06-09T22:30:00Z")]
        self.assertEqual(zones.days(late, "Europe/Berlin"), [dt.date(2026, 6, 10)])
        self.assertEqual(zones.days(late, "Europe/Lisbon"), [dt.date(2026, 6, 9)])
        self.assertEqual(zones.days(late, "America/Chicago"), [dt.date(2026, 6, 9)])
        self.assertEqual(zones.days([], "Asia/Tokyo"), [])

    def test_order_is_kept(self):
        moments = [zones.moment(f"2026-06-{d:02d}T12:00:00Z") for d in (3, 4, 9)]
        self.assertEqual([d.day for d in zones.days(moments, "Asia/Tokyo")], [3, 4, 9])

    def test_refuses(self):
        for text in ("2026-06-09", "2026-06-09T22:30:00", "2026-13-01T00:00:00Z", None):
            with self.assertRaises(JournalError):
                zones.moment(text)
        with self.assertRaises(JournalError):
            zones.days([zones.moment("2026-06-09T22:30:00Z")], "Europe/Nowhere")


class Parse(unittest.TestCase):
    def refused(self, *journal, **more):
        with self.assertRaises(JournalError):
            parse(account(*journal, **more), CATALOG)

    def test_reads_every_account(self):
        files = sorted(ACCOUNTS.glob("*.json"))
        self.assertGreater(len(files), 10)
        for path in files:
            self.assertEqual(parse(read(path), CATALOG).id, path.stem)

    def test_entries(self):
        found = parse(account(START, entry("2026-04-07T10:00:00Z", "coupon", percent=20, by="Runa", note="x")), CATALOG)
        self.assertEqual([(e.day, e.type, e.data) for e in found.entries], [
            (dt.date(2026, 3, 2), "start", {"plan": "team", "seats": 4}),
            (dt.date(2026, 4, 7), "coupon", {"percent": 20})])
        self.assertEqual(found.anchor, dt.date(2026, 3, 2))

    def test_refuses(self):
        self.refused()
        self.refused(entry("2026-03-02T09:00:00Z", "change", plan="team", seats=4))
        self.refused(START, START)
        self.refused(START, entry("2026-03-01T09:00:00Z", "cancel"))
        self.refused(START, entry("2026-03-03T09:00:00Z", "cancel"), entry("2026-03-04T09:00:00Z", "coupon_end"))
        self.refused(START, entry("2026-03-03T09:00:00Z", "change", plan="gold", seats=4))
        self.refused(START, entry("2026-03-03T09:00:00Z", "change", plan="team"))
        self.refused(START, entry("2026-03-03T09:00:00Z", "change", plan="team", seats=0))
        self.refused(START, entry("2026-03-03T09:00:00Z", "coupon", percent=101))
        self.refused(START, entry("2026-03-03T09:00:00Z", "addon", addon="team"))
        self.refused(START, entry("2026-03-03T09:00:00Z", "pause"))
        self.refused(START, interval="week")

    def test_unknown_region(self):
        with self.assertRaises(CatalogError):
            parse(account(START, region="moon"), CATALOG)


if __name__ == "__main__":
    unittest.main()
