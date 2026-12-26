import unittest

from cairn import oldlinks
from tests.helpers import day, walk


class OldLinks(unittest.TestCase):
    def test_a_walk_of_the_old_site(self):
        self.assertEqual(oldlinks.old_address(walk(published=day("2019-12-31"))), "/walk/hollin-bank-round.htm")

    def test_a_walk_of_the_new_site(self):
        self.assertIsNone(oldlinks.old_address(walk(published=day("2020-01-01"))))

    def test_redirects_are_in_order_and_leave_out_new_walks(self):
        walks = [walk(1, "Weir", published=day("2014-01-01")), walk(2, "Causey", published=day("2015-01-01")), walk(3, "Beck")]
        self.assertEqual(oldlinks.redirects(walks), "/walk/causey.htm /walks/causey.html\n/walk/weir.htm /walks/weir.html\n")
