import datetime
import unittest

from hirebook import db
from hirebook.api import office
from hirebook.services import dispatch


class Patterns(unittest.TestCase):
    def test_what_the_user_types_is_escaped(self):
        self.assertEqual(db.starts_with("50%"), "50\\%%")
        self.assertEqual(db.contains("a_b"), "%a\\_b%")
        self.assertEqual(db.ends_with("4417"), "%4417")


class Months(unittest.TestCase):
    def test_the_month_of_a_day(self):
        self.assertEqual(office.month_of(datetime.date(2026, 12, 31)),
                         (datetime.date(2026, 12, 1), datetime.date(2027, 1, 1)))
        self.assertEqual(office.month_of(datetime.date(2028, 2, 29)),
                         (datetime.date(2028, 2, 1), datetime.date(2028, 3, 1)))


class Runs(unittest.TestCase):
    def test_heavy_things_first(self):
        self.assertEqual(dispatch.fill({1: 900, 2: 2400, 3: 1500, 4: 600}, 3000), [[2, 4], [3, 1]])

    def test_too_heavy_for_any_truck(self):
        with self.assertRaises(dispatch.TooHeavy):
            dispatch.fill({7: 5200}, 3500)


if __name__ == "__main__":
    unittest.main()
