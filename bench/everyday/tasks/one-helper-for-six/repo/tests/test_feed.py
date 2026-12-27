import unittest
import xml.etree.ElementTree as ElementTree

from cairn import feed
from tests.helpers import day, walk

ATOM = "{http://www.w3.org/2005/Atom}"


class Feed(unittest.TestCase):
    def test_id(self):
        self.assertEqual(feed.entry_id(walk(published=day("2026-03-07"))),
                         "tag:fellmarkwalks.example,2026-03-07:hollin-bank-round")

    def test_the_id_stays_when_a_walk_is_changed(self):
        self.assertEqual(feed.entry_id(walk(changed=day("2026-01-01"))), feed.entry_id(walk(changed=day("2026-02-02"))))

    def test_the_last_fifteen_the_newest_first(self):
        walks = [walk(n, f"Walk {n}", published=day(f"2026-01-{n:02}")) for n in range(1, 18)]
        titles = [title.text for title in ElementTree.fromstring(feed.feed(walks).encode()).iter(ATOM + "title")]
        self.assertEqual(titles, ["Fellmark Walks"] + [f"Walk {n}" for n in range(17, 2, -1)])

    def test_the_summary_is_the_first_paragraph(self):
        self.assertIn("<summary>Up through the wood.</summary>", feed.entry(walk()))

    def test_no_walks(self):
        self.assertEqual(len(ElementTree.fromstring(feed.feed([]).encode())), 2)
