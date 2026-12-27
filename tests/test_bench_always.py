"""The page of the round at `always` says what its records give. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import sys
import unittest
from datetime import datetime, timedelta

from support import ROOT

FOLDER, PAGE = ROOT / "bench/always", ROOT / "docs/BENCHMARK_OPUS_5.6.md"
MODEL = r"claude-(?:haiku|sonnet|opus)-\d-\d"
COUNTS = rf"(?:{MODEL} at \w+ \d+(?:; {MODEL} at \w+ \d+)*)?"
WORDS = r"[\w-]+ \d+(?: \+ [\w-]+ \d+)*"
MAY = {"kind": "build|debugging|document|implementation|review", "side": "opus-medium|router|sonnet-medium", "run": "[0-3]", "aside": r"[a-z_]*", "usd": r"\d+(?:\.\d+)?", "reserved": "1?", "usd_prompt": r"(?:\d+(?:\.\d+)?)?", "usd_unseen": r"\d+(?:\.\d+)?(?:e-0\d)?|",
       "solved": "[01]?", "failure": "|seen|hidden|not reached", "answers": r"\d?", "timed_out": r"\d?", "ended": r"[a-z_]*", "visible_ok": "[01]?", "grade": r"[a-z_]*", "ran_on": rf"(?:{MODEL}(?: {MODEL})*)?", "requests": COUNTS, "agent_requests": COUNTS,
       "own": rf"(?:[\w-]+: \d+ sent, \d+ answered, words (?:{WORDS})?, models (?:{WORDS})?(?: \| |$))*", "agents": r"\d*", "refused": r"\d*", "thin": "[01]?", "cached": r"\d*", "seconds": r"\d*",
       "load_start": r"(?:\d+(?:\.\d+)?/\d+(?:\.\d+)?)?", "load_end": r"(?:\d+(?:\.\d+)?/\d+(?:\.\d+)?)?", "started_at": r"(?:20\d\d-\d\d-\d\dT\d\d:\d\dZ)?"}


class RoundAtAlways(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # In a process of its own, since the round's files have names such as `read` and `rule`.
        cls.said = subprocess.run([sys.executable, "-B", str(FOLDER / "recount.py")], capture_output=True, text=True, encoding="utf-8", check=True).stdout
        cls.page = PAGE.read_text(encoding="utf-8")

    def test_the_page_has_each_sentence_as_the_records_give_it(self):
        sentences = re.findall(r"^(?:VERDICT|ALWAYS) +(.+)$", self.said, re.M)
        self.assertGreaterEqual(len(sentences), 8)
        self.assertEqual([one for one in sentences if one not in " ".join(self.page.split())], [])
        beside = [line.strip() for line in self.said.split("beside the rule's words", 1)[1].splitlines()[1:]]
        self.assertGreaterEqual(len(beside), 20)
        plain = re.sub(r"<!--.*?-->", "", self.page)
        self.assertEqual([one for one in beside if one not in plain], [])

    def test_the_table_by_kind_adds_up_the_table_of_every_task(self):
        cell = r"\$([\d.]+), (\d+)(?:/| of )(\d+)"
        tasks = re.findall(rf"^\| `[\w-]+` \| ([^|]+) \| {cell} \| {cell} \| {cell} \|", self.page, re.M)
        kinds = re.findall(rf"^\| ([^|`]+) \| (\d+) \| {cell} \| {cell} \| [^|]+ \| {cell} \|", self.page, re.M)
        self.assertEqual((len(kinds), sum(int(row[1]) for row in kinds)), (5, len(tasks)))
        for name, count, *cells in kinds:
            mine = [row[1:] for row in tasks if row[0] == name]
            self.assertEqual(len(mine), int(count), name)
            for at in range(0, 9, 3):
                self.assertEqual([sum(int(row[at + n]) for row in mine) for n in (1, 2)], [int(cells[at + 1]), int(cells[at + 2])], name)
                self.assertAlmostEqual(sum(float(row[at]) for row in mine) / len(mine), float(cells[at]), delta=.0101, msg=name)  # each is rounded to a cent

    def test_the_records_hold_only_what_each_field_may_and_were_made_under_the_rule(self):
        frozen, digest = json.loads((FOLDER / "FROZEN.json").read_text(encoding="utf-8")), hashlib.sha256((FOLDER / "RULES.md").read_bytes()).hexdigest()[:16]
        self.assertEqual(frozen["rules_hash"], digest)
        may = {"task": "|".join(path.name for path in (FOLDER / "tasks").iterdir() if path.is_dir()), **MAY, "rules_hash": f"|{digest}"}
        with open(FOLDER / "runs.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(list(rows[0]), list(may))
        self.assertEqual({(field, row[field]) for row in rows for field, one in may.items() if not re.fullmatch(one, row[field])}, set())
        self.assertEqual([row for row in rows if row["reserved"] and row["aside"] != "killed"], [])
        self.assertEqual([row for row in rows if not row["aside"] and not (row["rules_hash"] and row["ran_on"] and row["solved"])], [])

    def test_no_run_started_while_another_job_held_the_machine_and_none_on_record_was_at_work_at_a_reset(self):
        with open(FOLDER / "runs.csv", newline="", encoding="utf-8") as f:
            ran = [(datetime.strptime(row["started_at"], "%Y-%m-%dT%H:%MZ"), int(row["seconds"] or 0)) for row in csv.DictReader(f) if row["started_at"]]
        day = lambda clock: datetime.strptime(f"2026-12-27 {clock}", "%Y-%m-%d %H:%M")  # noqa: E731
        self.assertEqual([str(at) for at, _ in ran if day("14:33") <= at < day("15:09")], [])
        for page in (self.page, (ROOT / "docs/BENCHMARK_FABLE_5.2.md").read_text(encoding="utf-8")):  # both tell of the same job
            self.assertEqual(re.findall(r"from (14:\d\d) to (15:\d\d) UTC", page), [("14:32", "15:09")])
        self.assertEqual([str(at) for at, seconds in ran for reset in ("16:14", "16:20") if at < day(reset) and at + timedelta(seconds=seconds) > day(reset) + timedelta(minutes=1)], [])

    def test_no_file_of_the_round_names_a_folder_of_one_machine(self):
        found = [path.relative_to(ROOT).as_posix() for path in FOLDER.rglob("*") if path.is_file() and "__pycache__" not in path.parts and re.search(rb"/(?:Users|home)/(?!runner\b)[a-z]\w+/|/private/tmp/claude", path.read_bytes())]
        self.assertEqual(found, [])


if __name__ == "__main__":
    unittest.main()
