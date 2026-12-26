"""A small data folder for tests, written fresh for each one."""
import json
import tempfile
import unittest
from pathlib import Path

BRANCHES = [
    {"id": "leipzig", "name": "Quillbrook Leipzig", "country": "DE", "currency": "EUR", "zone": "Europe/Berlin",
     "opened": "2023-09-15", "day_starts": [{"from": "2023-09-15", "at": "04:00"}]},
    {"id": "phoenix", "name": "Quillbrook Phoenix", "country": "US", "currency": "USD", "zone": "America/Phoenix",
     "opened": "2024-02-16", "day_starts": [{"from": "2024-02-16", "at": "00:00"}]},
    {"id": "brooklyn", "name": "Quillbrook Brooklyn", "country": "US", "currency": "USD", "zone": "America/New_York",
     "opened": "2023-11-03", "day_starts": [{"from": "2023-11-03", "at": "00:00"}, {"from": "2026-02-02", "at": "02:30"}]},
]
VAT = {"DE": [{"from": "2023-01-01", "bps": 1900}, {"from": "2026-01-01", "bps": 700}],
       "US": [{"from": "2023-01-01", "bps": 860}]}


class DataCase(unittest.TestCase):
    """self.data is a data folder with the branches above and no orders."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.data = Path(tmp.name)
        self.write_json("branches.json", BRANCHES)
        self.write_json("vat.json", VAT)

    def write_json(self, name, value):
        (self.data / name).write_text(json.dumps(value), encoding="utf-8")

    def web(self, day, *rows):
        path = self.data / "web" / f"{day}.csv"
        path.parent.mkdir(exist_ok=True)
        path.write_text("\n".join(["order,branch,placed_at,kind,total", *rows]) + "\n", encoding="utf-8")

    def till(self, branch, day, *lines):
        path = self.data / "tills" / branch / f"{day}.log"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
