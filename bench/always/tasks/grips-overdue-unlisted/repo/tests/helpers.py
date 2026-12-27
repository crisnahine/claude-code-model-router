import contextlib
import io
import json
import tempfile
from pathlib import Path

from ropeyard.cli import main

LIFTS = {"north": {"name": "North Chair", "summer": True}, "lake": {"name": "Lake Gondola", "summer": True}}
KINDS = {"grip": {"test_after_hours": 10}, "sheave": {"test_after_hours": 100}}
PARTS = {"G-1": {"kind": "grip", "made": 2019}, "G-2": {"kind": "grip", "made": 2019}, "S-1": {"kind": "sheave", "made": 2020}}


class NewBook:
    """An empty book in a folder of its own, with the commands on it."""

    def __init__(self, test):
        folder = tempfile.TemporaryDirectory()
        test.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        for name, table in (("lifts", LIFTS), ("kinds", KINDS), ("parts", PARTS)):
            (self.folder / f"{name}.json").write_text(json.dumps(table), encoding="utf-8")

    def __call__(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--book", str(self.folder), *argv])
        return out.getvalue().rstrip("\n") if code == 0 else f"{code}: {err.getvalue().strip()}"

    def enter(self, at, *words):
        return self("enter", *words, "--at", at)
