import unittest

from lanebook import settings
from lanebook.errors import SettingsError


def parse(**dependency):
    return settings.parse({"port": 1, "database": "x", "tokens": {}, "dependencies": {"mail": dependency}}).dependencies[0]


class Dependencies(unittest.TestCase):
    def test_the_file_we_ship(self):
        shipped = {d.name: d for d in settings.load().dependencies}
        self.assertEqual(list(shipped), ["database", "turnstiles", "payments", "mail", "lockers"])
        self.assertFalse(shipped["lockers"].enabled)
        self.assertTrue(shipped["payments"].required)

    def test_in_use_unless_it_says_otherwise(self):
        self.assertTrue(parse(required=False, timeout_ms=100).enabled)
        self.assertFalse(parse(required=False, timeout_ms=100, enabled=False).enabled)

    def test_mistakes(self):
        for wrong in ({"timeout_ms": 100}, {"required": 1, "timeout_ms": 100}, {"required": True}, {"required": True, "timeout_ms": 0},
                      {"required": True, "timeout_ms": 1.5}, {"required": True, "timeout_ms": 100, "retries": 3}):
            with self.subTest(wrong), self.assertRaises(SettingsError):
                parse(**wrong)

    def test_a_missing_part(self):
        with self.assertRaisesRegex(SettingsError, "port"):
            settings.parse({"database": "x", "tokens": {}, "dependencies": {}})


if __name__ == "__main__":
    unittest.main()
