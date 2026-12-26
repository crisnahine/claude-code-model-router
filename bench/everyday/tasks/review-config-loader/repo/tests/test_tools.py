import io
import unittest
from pathlib import Path

from moorings.services.runtime import configure
from moorings.tools import check_routes, confshow

ROOT = Path(__file__).resolve().parent.parent / "config"


class ConfshowTest(unittest.TestCase):
    def shown(self, *args):
        out = io.StringIO()
        code = confshow.main([*args, "--root", str(ROOT)], out)
        return code, out.getvalue()

    def test_shows_a_section(self):
        code, text = self.shown("tides", "--environment", "staging", "--only", "tides.draught", "--set", "tides.draught.tern=2.20")
        self.assertEqual(code, 0)
        self.assertEqual(sorted(text.splitlines()), ["tides.draught.eider = 2.45", "tides.draught.fulmar = 2.45",
                                                     "tides.draught.guillemot = 3.30", "tides.draught.tern = 2.20"])

    def test_hides_passwords(self):
        _, text = self.shown("booking", "--environment", "staging", "--only", "database", "--origins")
        self.assertIn("database.password = ***    (env/staging.conf:12)", text)
        self.assertNotIn("moorings:staging", text)


class CheckRoutesTest(unittest.TestCase):
    def test_our_own_files_are_fine_but_for_the_guillemot(self):
        config = configure("tides", "staging", environ={}, root=ROOT)
        self.assertEqual(check_routes.problems(config), ["guillemot can hardly ever lie at skerry: it needs a tide of 1.05 m"])

    def test_a_route_to_nowhere(self):
        config = configure("tides", "staging", {"routes.open": "wexholm-lista", "vessels.fleet": "tern"}, environ={}, root=ROOT)
        self.assertEqual(check_routes.problems(config), ["route wexholm-lista names a terminal that isn't open: lista",
                                                         "the largest vessel, guillemot, isn't in the fleet"])


if __name__ == "__main__":
    unittest.main()
