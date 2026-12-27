import io
import tempfile
import unittest
from pathlib import Path

from swellbook import times
from swellbook.cli import main


class StoreCase(unittest.TestCase):
    """A test with a store of its own."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.store = self.folder / "store"

    def run_command(self, *argv):
        out = io.StringIO()
        self.assertEqual(main(["--store", str(self.store), *map(str, argv)], out), 0)
        return out.getvalue().splitlines()

    def take(self, *lines):
        path = self.folder / "pass.txt"
        path.write_text("\n".join(lines) + "\n")
        return self.run_command("take", path)


def series(buoy, setting, start, count, wave=20, gust=100, pressure=10100, every=600):
    """The lines of `count` readings, with what the buoy's clock showed."""
    first = times.parse(start)
    return [f"{buoy} {setting} {times.show(first + n * every)} {wave // 10}.{wave % 10} {gust // 10}.{gust % 10} "
            f"{(pressure + n) // 10}.{(pressure + n) % 10}" for n in range(count)]
