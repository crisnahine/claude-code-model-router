import unittest

from cairn import pages, tags
from tests.helpers import walk


class Tags(unittest.TestCase):
    def test_address(self):
        self.assertEqual(tags.address("Dog friendly"), "tags/dog-friendly.html")

    def test_walks_with_a_tag_however_it_is_written(self):
        walks = [walk(1, tags=["Dog friendly", "River"]), walk(2, tags=["River"]), walk(3, tags=["dog-friendly"])]
        self.assertEqual([found.number for found in tags.with_tag(walks, "DOG FRIENDLY")], [1, 3])

    def test_the_page(self):
        text = tags.tag_page("River", [walk(1), walk(2, "Tarn Foot")], pages.link)
        self.assertIn("<p>2 walks</p>", text)
        self.assertIn('<a href="../walks/tarn-foot.html">Tarn Foot</a>', text)
