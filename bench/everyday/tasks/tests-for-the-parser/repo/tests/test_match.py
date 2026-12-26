import datetime
import unittest

from pigeonhole.match import find, fits
from pigeonhole.terms import Query, Term
from tests.helpers import at, case, message


def one(field, *values, negated=False):
    return Query((Term(field, values, negated),), "newest")


class Terms(unittest.TestCase):
    def test_text_is_looked_for_in_the_subject_and_in_every_message(self):
        found = case(subject="Broken Window", messages=[message("2026-03-02"), message("2026-03-03", "note", "Glazier called")])
        self.assertTrue(fits(found, one("text", "window")))
        self.assertTrue(fits(found, one("text", "glazier")))
        self.assertFalse(fits(found, one("text", "door")))

    def test_from_looks_at_name_and_address(self):
        self.assertTrue(fits(case(), one("from", "ada m")))
        self.assertTrue(fits(case(), one("from", "mail.example")))

    def test_a_tag_has_to_be_the_whole_tag(self):
        self.assertFalse(fits(case(tags=["move-out"]), one("tag", "move")))

    def test_one_value_of_several_is_enough(self):
        self.assertTrue(fits(case(tags=["water"]), one("tag", "heating", "water")))
        self.assertFalse(fits(case(tags=["water"]), one("tag", "heating", "water", negated=True)))

    def test_before_is_without_the_day_and_after_with_it(self):
        day = datetime.date(2026, 3, 2)
        self.assertFalse(fits(case(day="2026-03-02"), one("before", day)))
        self.assertTrue(fits(case(day="2026-03-02"), one("after", day)))

    def test_every_term_has_to_fit(self):
        both = Query((Term("status", ("open",), False), Term("tag", ("water",), False)), "newest")
        self.assertFalse(fits(case(), both))

    def test_a_query_without_terms_fits_all(self):
        self.assertTrue(fits(case(), Query((), "newest")))


class Order(unittest.TestCase):
    def setUp(self):
        answered = [message("2026-03-04"), message("2026-03-05", "reply")]
        self.cases = [case("WH-1", "2026-03-04", messages=answered), case("WH-2", "2026-03-02"), case("WH-3", "2026-03-06"),
                      case("WH-4", "2026-03-01", status="closed")]

    def numbers(self, sort):
        return [found.number for found in find(self.cases, Query((), sort))]

    def test_by_time(self):
        self.assertEqual(self.numbers("newest"), ["WH-3", "WH-1", "WH-2", "WH-4"])
        self.assertEqual(self.numbers("oldest"), ["WH-4", "WH-2", "WH-1", "WH-3"])

    def test_those_that_wait_for_us_first(self):
        self.assertEqual(self.numbers("waiting"), ["WH-2", "WH-3", "WH-1", "WH-4"])
        self.cases[0].messages.append(message("2026-03-05", time="15:00"))
        self.assertEqual(self.cases[0].waiting_since(), at("2026-03-05", "15:00"))
        self.assertEqual(self.numbers("waiting"), ["WH-2", "WH-1", "WH-3", "WH-4"])
