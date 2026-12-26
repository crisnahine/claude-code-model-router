import tempfile
import unittest

from skerry import config
from skerry.cache import Entry, Store
from skerry.sweep import sweep, victims


class OnDisk(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        text = f"[cache]\npath = {folder.name}\nttl = 10m\nnegative_ttl = 2m\n"
        self.settings, _ = config.load(text)
        self.store = Store(self.settings)
        self.store.open()

    def test_keeps_a_body(self):
        self.assertTrue(self.store.keep("/pypi/a", b"wheel", now=0))
        self.assertEqual(self.store.body("/pypi/a", now=5), b"wheel")
        self.assertEqual(self.store.entries["/pypi/a"].used, 5)

    def test_finds_it_again_after_a_restart(self):
        self.store.keep("/pypi/a", b"wheel", now=0)
        again = Store(self.settings)
        again.open()
        self.assertEqual(again.body("/pypi/a", now=1), b"wheel")

    def test_a_miss_runs_out_sooner(self):
        self.store.keep("/pypi/a", b"wheel", now=0)
        self.store.keep("/pypi/b", b"", now=0, status=404)
        self.assertIsNotNone(self.store.fresh("/pypi/a", now=121_000))
        self.assertIsNone(self.store.fresh("/pypi/b", now=121_000))
        self.assertIsNone(self.store.fresh("/pypi/a", now=600_000))

    def test_offline_serves_what_is_old(self):
        self.store.keep("/pypi/a", b"wheel", now=0)
        self.settings["cache.offline"] = True
        self.assertIsNotNone(self.store.fresh("/pypi/a", now=10**9))

    def test_a_damaged_body_is_dropped(self):
        self.store.keep("/pypi/a", b"wheel", now=0)
        self.store.file_of("/pypi/a").write_bytes(b"whee")
        self.assertIsNone(self.store.body("/pypi/a", now=1))
        self.assertNotIn("/pypi/a", self.store.entries)

    def test_too_large_to_keep(self):
        self.settings["cache.max_object"] = 4
        self.assertFalse(self.store.keep("/pypi/a", b"wheel", now=0))

    def test_sweep(self):
        for number in range(5):
            self.store.keep(f"/pypi/{number}", b"x" * 10, now=number)
        self.settings.update({"cache.max_size": 40, "cache.low_water": 50})
        self.assertEqual(sweep(self.store), 3)
        self.assertEqual(sorted(self.store.entries), ["/pypi/3", "/pypi/4"])


class Victims(unittest.TestCase):
    def test_nothing_goes_while_it_fits(self):
        self.assertEqual(victims([Entry("a", 100, "", 0)], 100, 50), [])

    def test_what_was_used_last_stays(self):
        entries = [Entry("a", 60, "", 0, used=9), Entry("b", 60, "", 1)]
        self.assertEqual(victims(entries, 100, 80), ["b"])


if __name__ == "__main__":
    unittest.main()
