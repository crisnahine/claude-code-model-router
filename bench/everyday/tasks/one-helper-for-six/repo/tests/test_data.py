import json
import tempfile
import unittest
from pathlib import Path

from cairn import load
from cairn.check import problems
from tests.helpers import day, guide, photo, site, walk


class Load(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.data = Path(folder.name)
        (self.data / "guides").mkdir()
        (self.data / "guides" / "gates.md").write_text("# Gates\n\nClose them.\n", encoding="utf-8")
        (self.data / "photos.csv").write_text("walk,number,caption,by,taken\n3,1,Café,Per,2026-01-02\n9,1,Lost,Per,2026-01-02\n",
                                              encoding="utf-8")
        row = dict(number=3, title="Weir", region="Coast", km=3.4, ascent=40, grade="easy", tags=["Sea", "River"],
                   start=dict(place="Pier", lat=54.2, lon=-2.9), published="2026-01-01", changed="2026-01-02", text=["One", "", "Two"])
        (self.data / "walks.json").write_text(json.dumps([row]), encoding="utf-8")

    def test_the_whole_folder(self):
        site = load.site(self.data)
        found = site.walk(3)
        self.assertEqual((found.place, found.published, found.text), ("Pier", day("2026-01-01"), "One\n\nTwo"))
        self.assertEqual([photo.caption for photo in found.photos], ["Café"])
        self.assertEqual([photo.caption for photo in site.stray_photos], ["Lost"])
        self.assertEqual([(guide.name, guide.title, guide.body) for guide in site.guides], [("gates", "Gates", "Close them.")])
        self.assertEqual(site.tags(), ["River", "Sea"])
        self.assertIsNone(site.walk(4))


class Check(unittest.TestCase):
    def test_nothing_wrong(self):
        self.assertEqual(problems(site(walk(photos=[photo(1), photo(2)]))), [])

    def test_mistakes_in_a_walk(self):
        bad = walk(region="Moon", grade="fun", changed=day("2020-01-01"), lat=0.0)
        self.assertEqual(len(problems(site(bad))), 4)

    def test_photos_out_of_order(self):
        self.assertEqual(problems(site(walk(photos=[photo(1), photo(3)]))), ["walk 1: photos are numbered [1, 3]"])

    def test_two_walks_with_one_address(self):
        self.assertEqual(problems(site(walk(1, "Weir"), walk(2, "The weir"), walk(3, "Weir!"))),
                         ["two walks have the address walks/weir.html"])

    def test_things_that_lead_nowhere(self):
        found = problems(site(walk(), guides=[guide("See [[9]].")], stray=[photo(walk=8)]))
        self.assertEqual(found, ["photo of walk 8, which doesn't exist: The ford after rain", "guide crossing-water: there is no walk 9"])
