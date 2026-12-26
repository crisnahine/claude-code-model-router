import json
import tempfile
import unittest
from pathlib import Path

from kit.trail import MemoryTrail, Trail, TrailDown

EVENT = {"at": "2026-11-02T08:30:00.000Z", "service": "parking", "action": "permit.issue", "outcome": "done",
         "reason": None, "actor": "staff:S-104", "acting_for": None, "target": "permit:M-7", "details": {},
         "request": "req-1"}


class TrailTest(unittest.TestCase):
    def test_a_file_has_a_line_for_each_event(self):
        with tempfile.TemporaryDirectory() as folder:
            trail = Trail(Path(folder) / "parking.jsonl")
            trail.append(EVENT)
            trail.append({**EVENT, "target": "permit:M-8"})
            lines = trail.path.read_text(encoding="utf-8").splitlines()
        self.assertEqual([json.loads(line)["target"] for line in lines], ["permit:M-7", "permit:M-8"])

    def test_a_trail_that_can_t_write(self):
        with self.assertRaises(TrailDown):
            Trail("/nowhere/at/all.jsonl").append(EVENT)

    def test_the_form(self):
        for wrong in ({**EVENT, "outcome": "ok"}, {**EVENT, "extra": 1}, {**EVENT, "details": None}):
            with self.assertRaises(ValueError):
                MemoryTrail().append(wrong)


if __name__ == "__main__":
    unittest.main()
