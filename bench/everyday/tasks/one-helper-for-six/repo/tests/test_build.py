import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from cairn import build
from cairn.cli import main
from tests.helpers import guide, site, walk


class Build(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name) / "out"
        self.site = site(walk(1), walk(2, "Tarn Foot", tags=["Views"]), guides=[guide("## Gates\nSee [[2]].")])

    def test_what_is_written(self):
        build.write(self.site, self.out)
        names = sorted(path.relative_to(self.out).as_posix() for path in self.out.rglob("*") if path.is_file())
        self.assertEqual(names, [
            "feed.xml", "guides/crossing-water.html", "guides/index.html", "index.html", "redirects.txt", "sitemap.xml", "style.css",
            "tags/index.html", "tags/river.html", "tags/views.html", "walks/hollin-bank-round.html", "walks/tarn-foot.html"])

    def test_a_second_time_only_what_has_changed(self):
        self.assertEqual(build.write(self.site, self.out), 12)
        self.assertEqual(build.write(self.site, self.out), 0)
        self.site.guides[0].body = "Nothing"
        self.assertEqual(build.write(self.site, self.out), 1)

    def test_the_front_page_goes_by_region_and_title(self):
        text = build.front_page(site(walk(1, "Weir"), walk(2, "Beck"), walk(3, "Sands", region="Coast")))
        places = [text.index(word) for word in ("Skarrowdale", "Beck", "Weir", "Coast", "Sands")]
        self.assertEqual(places, sorted(places))
        self.assertNotIn("Western Fells", text)

    def test_the_sitemap_has_walks_and_guides(self):
        text = build.sitemap(self.site)
        self.assertEqual(text.count("<url>"), 3)
        self.assertIn("<lastmod>2026-04-11T00:00:00Z</lastmod>", text)


class Commands(unittest.TestCase):
    def run_it(self, *words):
        """The exit code and what was printed."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(words))
        return code, out.getvalue() + err.getvalue()

    def test_our_data_is_fine(self):
        self.assertEqual(self.run_it("check"), (0, "All fine.\n"))

    def test_walks_with_two_tags(self):
        code, text = self.run_it("walks", "--tag", "sea", "--tag", "norway")
        self.assertEqual((code, len(text.splitlines())), (0, 1))

    def test_no_data(self):
        code, text = self.run_it("--data", "nowhere", "check")
        self.assertEqual(code, 1)
        self.assertTrue(text.startswith("cairn: "))
