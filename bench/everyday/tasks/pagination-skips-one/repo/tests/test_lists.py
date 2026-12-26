from slipway.lists import LISTS
from tests.support import YardCase


class Order(YardCase):
    def test_without_a_sort(self):
        self.assertEqual(self.numbers("jobs"), [11, 12, 13, 14, 15])
        self.assertEqual(self.numbers("parts"), [54, 51, 53, 52])
        self.assertEqual(self.numbers("customers"), [1, 4, 2, 3])

    def test_equal_values_go_by_number(self):
        self.assertEqual(self.numbers("jobs", sort="opened"), [11, 12, 13, 14, 15])
        self.assertEqual(self.numbers("jobs", sort="-opened"), [15, 14, 12, 13, 11])

    def test_entries_without_a_value_come_last(self):
        self.assertEqual(self.numbers("jobs", sort="due"), [11, 14, 12, 15, 13])
        self.assertEqual(self.numbers("jobs", sort="-due"), [12, 15, 14, 11, 13])
        self.assertEqual(self.numbers("parts", sort="-price"), [52, 51, 54, 53])

    def test_capitals_do_not_count(self):
        self.assertEqual(self.numbers("jobs", sort="boat"), [13, 14, 11, 12, 15])
        self.assertEqual(self.numbers("parts", sort="shelf"), [54, 52, 51, 53])

    def test_what_can_not_be_a_sort(self):
        for name in ("colour", "", "--due", "-", "due desc"):
            with self.subTest(name):
                self.assertRefused(400, "bad_sort", self.api.get, "jobs", {"sort": name})


class Filters(YardCase):
    def test_filters(self):
        self.assertEqual(self.numbers("jobs", status="open"), [12, 14, 15])
        self.assertEqual(self.numbers("jobs", status="open", customer="2"), [12])
        self.assertEqual(self.numbers("jobs", due_before="2026-11-30"), [11, 14])
        self.assertEqual(self.numbers("parts", short="1"), [52])
        self.assertEqual(self.numbers("invoices", open="0"), [])
        self.assertEqual(self.api.get("jobs", {"status": "open", "size": 1})["total"], 3)

    def test_what_can_not_be_a_filter(self):
        self.assertRefused(400, "bad_filter", self.api.get, "jobs", {"colour": "red"})
        self.assertRefused(400, "bad_filter", self.api.get, "parts", {"short": "yes"})


class Pages(YardCase):
    def test_one_after_the_other(self):
        first = self.api.get("jobs", {"size": "2"})
        self.assertEqual(([entry["number"] for entry in first["entries"]], first["total"]), ([11, 12], 5))
        second = self.api.get("jobs", {"size": "2", "after": first["next"]})
        self.assertEqual([entry["number"] for entry in second["entries"]], [13, 14])
        third = self.api.get("jobs", {"size": "2", "after": second["next"]})
        self.assertEqual(([entry["number"] for entry in third["entries"]], third["next"]), ([15], None))

    def test_a_list_that_fills_its_last_page(self):
        self.assertIsNone(self.api.get("jobs", {"size": 5})["next"])
        self.assertIsNotNone(self.api.get("jobs", {"size": 4})["next"])
        self.assertIsNone(self.api.get("invoices", {"open": 0})["next"])

    def test_sizes(self):
        for size in ("0", "201", "-1", "many", "", "\u00b2"):
            with self.subTest(size):
                self.assertRefused(400, "bad_size", self.api.get, "jobs", {"size": size})
        self.assertEqual(len(self.api.get("jobs", {"size": "200"})["entries"]), 5)

    def test_a_token_of_something_else(self):
        token = self.api.get("jobs", {"size": 1, "sort": "due"})["next"]
        for name, sort in (("jobs", "-due"), ("jobs", "number"), ("invoices", "number")):
            with self.subTest(name, sort=sort):
                self.assertRefused(400, "bad_token", self.api.get, name, {"sort": sort, "after": token})
        for word in ("x", "????", "bm9uZQ", "WzEsMl0", token[:-4], "\u00e9"):
            with self.subTest(word):
                self.assertRefused(400, "bad_token", self.api.get, "jobs", {"sort": "due", "after": word})

    def test_the_fields_of_every_list(self):
        for name, listing in LISTS.items():
            with self.subTest(name):
                self.assertEqual(list(self.api.get(name)["entries"][0]), list(listing.fields))
        job = self.api.get("jobs")["entries"][4]
        self.assertEqual((job["customer"], job["hours"], job["due"]), ("Teun Zandt", 1.25, "2026-11-30"))
