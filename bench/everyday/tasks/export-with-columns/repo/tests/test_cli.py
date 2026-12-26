from shedbook.cli import COMMANDS, build_parser
from tests.helpers import ShedCase


class CommandLine(ShedCase):
    def test_every_command_has_help(self):
        listed = build_parser().format_help()
        for command in COMMANDS:
            name = command.__name__.rsplit(".", 1)[-1]
            with self.subTest(name):
                code, out, _ = self.shedbook(name, "--help")
                self.assertEqual(code, 0)
                self.assertIn(f"usage: shedbook {name}", out)
                self.assertIn(name, listed)

    def test_a_folder_without_books(self):
        code, _, err = self.shedbook("--data", self.path("nowhere"), "items")
        self.assertEqual(code, 1)
        self.assertIn("no items.csv in ", err)

    def test_a_day_that_is_none(self):
        self.assertEqual(self.shedbook("items", today="tomorrow")[0], 2)
