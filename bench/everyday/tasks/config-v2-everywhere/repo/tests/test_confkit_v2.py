import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from confkit import v2


class V2Test(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        (self.root / "demo").mkdir()

    def load(self, base, overlay=None, environ=None, **envelope):
        head = {"format": 2, "job": "demo", **envelope}
        (self.root / "demo" / "base.json").write_text(json.dumps({**head, **base}), encoding="utf-8")
        if overlay is not None:
            (self.root / "demo" / "production.json").write_text(json.dumps({**head, **overlay}), encoding="utf-8")
        return v2.load("demo", "production", self.root, environ or {})

    def test_an_overlay_merges_and_null_takes_away(self):
        cfg = self.load({"a": {"x": 1, "y": 2}, "b": [1, 2]}, {"a": {"x": None, "z": 3}, "b": [9]})
        self.assertEqual(cfg.table("a", "integer"), {"y": 2, "z": 3})

    def test_durations(self):
        cfg = self.load({"a": "90s", "b": "1.5h", "c": "unlimited", "d": 5})
        self.assertEqual(cfg.duration("a"), dt.timedelta(minutes=1.5))
        self.assertIsNone(cfg.duration("c", unlimited=True))
        for path in "bcd":
            with self.assertRaises(v2.WrongType):
                cfg.duration(path)

    def test_the_environment(self):
        cfg = self.load({"a": "${NAME}/$$5"}, environ={"NAME": "x"})
        self.assertEqual(cfg.text("a"), "x/$5")
        with self.assertRaises(v2.ConfigError):
            self.load({"a": "${OTHER}"})
        with self.assertRaises(v2.ConfigError):
            self.load({"a": "costs $5"})

    def test_a_missing_key(self):
        with self.assertRaises(v2.MissingKey):
            self.load({"a": {}}).text("a.b")
        self.assertIsNone(self.load({"a": {}}).text("a.b", optional=True))

    def test_a_key_that_nobody_reads(self):
        cfg = self.load({"a": 1, "list": [{"x": 1, "y": 2}]})
        cfg.integer("a")
        cfg.array("list")[0].integer("x")
        with self.assertRaisesRegex(v2.UnknownKey, r"list\[0\]\.y"):
            cfg.done()

    def test_the_envelope(self):
        with self.assertRaises(v2.ConfigError):
            self.load({"a": 1}, job="other")


if __name__ == "__main__":
    unittest.main()
