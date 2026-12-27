import re
import unittest

from tradebook import refs, tables
from tests.helpers import customer, store


class TablesTest(unittest.TestCase):
    def test_every_country_is_whole(self):
        for code, country in tables.countries().items():
            self.assertRegex(code, r"^[A-Z]{2}$")
            self.assertTrue(country["names"] and country["postcode_shapes"] and country["vat_shapes"], code)
            self.assertRegex(country["vat_prefix"], r"^[A-Z]{2}$")
            self.assertRegex(country["calling_code"], r"^[0-9]{1,3}$")

    def test_no_name_stands_for_two_countries(self):
        names = [name.lower() for country in tables.countries().values() for name in country["names"] + [country["code"]]]
        self.assertEqual(len(names), len(set(names)))

    def test_no_heading_stands_for_two_fields(self):
        found = {}
        for heading, field in tables.headings():
            self.assertEqual(found.setdefault(re.sub(r"[\W_]", "", heading.lower()), field), field)

    def test_problem_texts(self):
        self.assertEqual({entry["severity"] for entry in tables.problem_texts().values()}, {"error", "warning"})
        self.assertTrue(all(entry["text"].endswith(".") for entry in tables.problem_texts().values()))


class RefsTest(unittest.TestCase):
    def test_check_digit(self):
        self.assertEqual([refs.check_digit("ZW", "0104"), refs.check_digit("HB", "0001"), refs.check_digit("AN", "2137")],
                         ["5", "2", "0"])

    def test_the_next_number(self):
        register = store(customer("ZW01045"), customer("ZW00088"), customer("UT00012"))
        self.assertEqual((refs.next_ref(register, "ZW"), refs.next_ref(register, "GN")), ("ZW01058", "GN00017"))
        for branch in ("EN", "QQ"):
            with self.assertRaises(ValueError):
                refs.next_ref(register, branch)

    def test_shape(self):
        self.assertTrue(refs.has_shape("ZW01045"))
        for text in ("zw01045", "ZW1045", "ZW010455", "Z101045", ""):
            self.assertFalse(refs.has_shape(text))
