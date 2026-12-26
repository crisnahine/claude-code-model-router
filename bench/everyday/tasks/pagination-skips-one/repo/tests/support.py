"""A small yard for the tests."""
import datetime
import unittest

from slipway import db as database
from slipway.api import Api
from slipway.errors import ApiError

YARD = {
    "customers": [
        [1, "Mora Haldane", "Hollin Reach", "020 111 22 33", "B4"],
        [2, "van Harlow Charters", "Sandhaven", None, None],
        [3, "Åsa Brink", None, None, "C1"],
        [4, "Teun Zandt", "Marram", "031 555 66 77", None],
    ],
    "jobs": [
        [11, 1, "Skua", "antifouling, two coats", "done", "2026-10-01T08:10", "2026-10-20", "2026-10-19", 6],
        [12, 2, "Tender 1", "replace impeller", "open", "2026-10-02T09:00", "2026-11-30", None, 0],
        [13, 2, "la Perdrix", "new stern gland", "waiting", "2026-10-02T09:00", None, None, 2],
        [14, 3, "Merle", "polish hull", "open", "2026-10-05T14:45", "2026-11-12", None, 0],
        [15, 4, "Ørn", "survey for the insurance", "open", "2026-10-06T10:30", "2026-11-30", None, 5],
    ],
    "parts": [
        [51, "Impeller 09-1027", "Lund Bronze", "B-7", 3, 2, 3675],
        [52, "Seacock, bronze, 1 in", "Lund Bronze", "a-2", 1, 4, 6120],
        [53, "Propeller, 3 blades", "Brandt Marine Supply", None, 0, 0, None],
        [54, "hose clamp, 40-60", "Brandt Marine Supply", "A-1", 40, 10, 210],
    ],
    "used_parts": [[11, 51, 2], [11, 54, 4]],
    "invoices": [[31, 11, "2026-10-19", 22500, None]],
}


class YardCase(unittest.TestCase):
    def setUp(self):
        self.now = datetime.datetime(2026, 11, 13, 9, 20)
        self.db = database.connect()
        self.addCleanup(self.db.close)
        database.load(self.db, YARD)
        self.api = Api(self.db, lambda: self.now)

    def numbers(self, name, **params):
        return [entry["number"] for entry in self.api.get(name, params)["entries"]]

    def assertRefused(self, status, code, call, *args):
        with self.assertRaises(ApiError) as caught:
            call(*args)
        self.assertEqual((caught.exception.status, caught.exception.code), (status, code), caught.exception.message)
