import unittest

from skerry import config, legacy
from skerry.options import BY_NAME


class Names(unittest.TestCase):
    def test_new_names_exist_and_old_ones_do_not(self):
        for old, (new, _) in legacy.RENAMED.items():
            self.assertIn(new, BY_NAME)
            self.assertNotIn(old, BY_NAME)
        for old in legacy.REMOVED:
            self.assertNotIn(old, BY_NAME)

    def test_an_old_name_still_works(self):
        settings, warnings = config.load("[log]\nfile = /tmp/skerry.log\n")
        self.assertEqual(settings["log.path"], "/tmp/skerry.log")
        self.assertEqual(len(warnings), 1)

    def test_a_removed_name_is_passed_over(self):
        _, warnings = config.load("[server]\ndaemon = yes\n")
        self.assertEqual(warnings, ["server.daemon does nothing since 3.0"])

    def test_old_and_new_together(self):
        with self.assertRaisesRegex(config.ConfigError, "set twice"):
            config.load("[log]\nfile = /tmp/a\npath = /tmp/b\n")


if __name__ == "__main__":
    unittest.main()
