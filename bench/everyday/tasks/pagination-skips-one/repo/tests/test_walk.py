import unittest

from slipway.walk import WalkError, walk
from tests.support import YardCase


def book(*pages, total):
    """Something like Api.get that has these pages, each with the numbers of its entries."""
    def get(name, params):
        n = int(params.get("after", 0))
        return {"entries": [{"number": k} for k in pages[n]], "total": total, "next": str(n + 1) if n + 1 < len(pages) else None}
    return get


class Walk(unittest.TestCase):
    def test_whole_lists(self):
        self.assertEqual([e["number"] for e in walk(book([1, 2], [3], total=3), "jobs")], [1, 2, 3])
        self.assertEqual(walk(book([], total=0), "jobs"), [])

    def test_pages_that_do_not_add_up(self):
        for pages, total, text in (([[1, 2], [3]], 4, "4 entries, 3 received"), ([[1, 2], [2, 3]], 4, "4 entries, 4 received, 2 twice"),
                                   ([[1, 2], [3, 4], [5, 6], [7]], 3, "3 entries, 4 received")):
            with self.subTest(pages), self.assertRaisesRegex(WalkError, r"^jobs\?sort=due&size=2: " + text + "$"):
                walk(book(*pages, total=total), "jobs", 2, sort="due")


class WalkTheApi(YardCase):
    def test_by_number(self):
        for size in range(1, 7):
            with self.subTest(size):
                self.assertEqual([job["number"] for job in walk(self.api.get, "jobs", size)], [11, 12, 13, 14, 15])

    def test_with_a_filter(self):
        self.assertEqual([job["number"] for job in walk(self.api.get, "jobs", 1, sort="opened", status="open")], [12, 14, 15])
