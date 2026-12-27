import unittest

from cairn import pages
from tests.helpers import photo, site, walk


class Pages(unittest.TestCase):
    def test_address(self):
        self.assertEqual(pages.address(walk(title="Hollin Bank Round")), "walks/hollin-bank-round.html")

    def test_two_walks_have_two_addresses(self):
        self.assertNotEqual(pages.address(walk(title="Tarn Foot")), pages.address(walk(title="Skarrow Head")))

    def test_link_escapes_the_title(self):
        self.assertIn(">Ford &lt;and&gt; Fell</a>", pages.link(walk(title="Ford <and> Fell")))

    def test_the_facts(self):
        facts = pages.facts(walk(km=12, ascent=450))
        for part in ("<dd>12 km</dd>", "<dd>450 m</dd>", "<dd>3 h 50 min</dd>", "<dd>easy</dd>"):
            self.assertIn(part, facts)

    def test_a_page_has_text_photos_tags_and_neighbours(self):
        one, other = walk(1, photos=[photo()]), walk(2, "Tarn Foot", lat=54.447, lon=-2.371)
        text = pages.walk_page(site(one, other), one)
        for part in ("<p>Back beside the river.</p>", "../photos/small/1-the-ford-after-rain-1.jpg", "../tags/river.html",
                     '<a href="../walks/tarn-foot.html">Tarn Foot</a>', "11 April 2026"):
            self.assertIn(part, text)

    def test_nothing_near_and_no_tags(self):
        alone = walk(tags=[])
        text = pages.walk_page(site(alone, walk(2, lat=62.0, lon=8.9)), alone)
        self.assertNotIn("Near here", text)
        self.assertNotIn("class=tags", text)
