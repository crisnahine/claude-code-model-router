"""What bench/effort/ask.py makes of Sonnet's answers. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import json
import sys
import unittest

from support import ROOT

sys.path.insert(0, str(ROOT / "bench/effort"))
import ask  # noqa: E402

TASKS = sorted({row["task"] for row in ask.table("runs.csv") if row["part"] in ("tasks", "quality")})


def rows(named: dict | None = None) -> list:
    """Three answers for each task: medium, but where `named` has others."""
    return [{"id": task, "run": run, "level": level, "text": level, "why": None, "ms": 800, "usd": .0025} for task in TASKS for run, level in enumerate((named or {}).get(task, ["medium"] * 3))]


class Reading(unittest.TestCase):
    def test_all_at_medium_costs_what_a_session_at_medium_does_and_holds_each_bar(self):
        said = ask.read(rows())
        self.assertIn("| 48 mixed tasks: 48 | 144 of 144 (100%) |", said)
        self.assertRegex(said, r"against a session at `medium`: 1\.0[01] to 1\.0[01] times")
        self.assertIn("| `tests-for-the-shore-outbox` | 0 of 1 (0) | 3 of 3 (3) | medium, medium, medium |", said)
        self.assertEqual((said.count("- holds: "), said.count("DOES NOT HOLD")), (6, 0))

    def test_a_bar_that_is_missed_is_named(self):
        for named, bar in (({TASKS[0]: ["medium", "xhigh", "medium"]}, "no prompt gets both medium and xhigh"), ({task: ["xhigh"] * 3 for task in TASKS}, "at most 15 in 100 of them get xhigh"),
                           ({task: ["high"] * 3 for task in TASKS}, "the 48 tasks cost no more than with two levels, even if high costs what xhigh does"), ({TASKS[0]: [None] * 3, TASKS[1]: [None] * 3}, "at least 98 in 100 answers name a level")):
            self.assertIn(f"- DOES NOT HOLD: {bar}", ask.read(rows(named)))


    def test_the_page_has_the_tables_of_the_answers_beside_it(self):
        folder = ROOT / "bench/effort"
        page = (folder / "README.md").read_text(encoding="utf-8")
        said = ask.read([json.loads(line) for line in (folder / "answers.jsonl").read_text(encoding="utf-8").splitlines()])
        for line in said.split("**The bars**")[0].splitlines():
            if line.startswith("| ") or "against a session" in line or "against two" in line or line.startswith("An answer took"):
                self.assertIn(line, page)


if __name__ == "__main__":
    unittest.main()
