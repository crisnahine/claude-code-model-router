import tempfile
import unittest
from pathlib import Path

import helpers  # noqa: F401
from nightly import settings


class Load(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "config").mkdir()
        self.write("default", "[import]\nbatch_size = 9\nattempts = 2\ninbox = in\narchive = old\n[import.coast]\n"
                              "batch_size = 8\n[estimate]\nafter_days = 1\n[purge]\nkeep_days = 1\n[database]\npath = x\n")
        self.write("trial", "[import]\nbatch_size = 7\n")

    def write(self, name, text):
        (self.root / "config" / f"{name}.ini").write_text(text, encoding="utf-8")

    def test_default(self):
        self.assertEqual(settings.load("default", "north", self.root).batch_size, 9)

    def test_the_environment_comes_on_top(self):
        conf = settings.load("trial", "north", self.root)
        self.assertEqual((conf.batch_size, conf.attempts), (7, 2))

    def test_the_area_comes_on_top_of_both(self):
        self.assertEqual(settings.load("trial", "coast", self.root).batch_size, 8)


if __name__ == "__main__":
    unittest.main()
