"""Makes data folders to test with."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from fishhall import cli


class HallCase(unittest.TestCase):
    def setUp(self):
        kept = tempfile.TemporaryDirectory()
        self.addCleanup(kept.cleanup)
        self.data = Path(kept.name)
        (self.data / "journal").mkdir()
        (self.data / "vessels.json").write_text('{"AV-7": "Marigold", "AV-9": "Second Chance"}', encoding="utf-8")
        self.seq = 0

    def every(self, events):
        (self.data / "settings.json").write_text(json.dumps({"snapshot_every": events}), encoding="utf-8")

    def add(self, at, type_, **more):
        """Adds an event to the journal. `at` is a day, or a day and a time."""
        self.seq += 1
        event = {"seq": self.seq, "at": at if "T" in at else at + "T06:00:00", "type": type_, **more}
        with open(self.data / "journal" / f"{at[:7]}.jsonl", "a", encoding="utf-8") as file:
            file.write(json.dumps(event) + "\n")

    def run_command(self, *argv):
        """The lines that a command prints."""
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            code = cli.main(["--data", str(self.data), *argv])
        self.assertEqual(code, 0)
        return said.getvalue().splitlines()
