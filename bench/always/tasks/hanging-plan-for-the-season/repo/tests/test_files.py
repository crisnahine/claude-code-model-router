import contextlib
import io
import unittest
from pathlib import Path

from flies import house, shows
from flies.cli import main
from flies.errors import DataError

HERE = str(Path(__file__).resolve().parent.parent)


def run(*argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(["--data", HERE, *argv])
    return code, out.getvalue(), err.getvalue()


class FilesTest(unittest.TestCase):
    def test_the_bars_come_from_the_front_to_the_back(self):
        found = house.bars(HERE)
        self.assertEqual([bar.number for bar in found[10:14]], [11, 12, 31, 13])
        self.assertEqual((found[3].drive, found[3].cradle, found[3].house_load), ("motor", None, 388250))

    def test_what_a_lamp_needs(self):
        self.assertEqual(house.stock(HERE)["wash-led"].needs, ("clamp-half", "clamp-half", "bond"))

    def test_a_show(self):
        show = shows.load(HERE, "MARE")
        self.assertEqual(show.title, "The Salt Mare")
        self.assertTrue(any(piece.on for piece in show.pieces))

    def test_a_show_that_is_not_there(self):
        with self.assertRaises(DataError):
            shows.load(HERE, "NOPE")
        self.assertEqual(run("show", "NOPE"), (1, "", "flies: there is no show NOPE\n"))

    def test_the_bars_command(self):
        code, out, _ = run("bars")
        self.assertEqual((code, out.splitlines()[0]), (0, "bar 1 | 25 cm | counterweight | house, 141.5 kg"))
        self.assertEqual(len(out.splitlines()), 33)

    def test_the_stock_command(self):
        self.assertEqual(run("stock", "strobe"), (0, "strobe | 4.3 kg | needs clamp-hook and bond\n", ""))
        self.assertEqual(run("stock", "piano")[0], 1)

    def test_the_show_command(self):
        code, out, _ = run("show", "OTTO")
        self.assertEqual((code, out.splitlines()[0]), (0, "OTTO, Otto Builds a Boat"))


if __name__ == "__main__":
    unittest.main()
