"""The pages of the everyday round and of the test of late answers say what their records give. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import ROOT


class EverydayRound(unittest.TestCase):
    def test_the_page_has_each_sentence_and_each_tasks_figures_as_the_records_give_them(self):
        # In a process of its own, since the round's files have names such as `read` and `rule`.
        said = subprocess.run([sys.executable, "-B", str(ROOT / "bench/everyday/recount.py")], capture_output=True, text=True, check=True).stdout
        page = (ROOT / "docs/BENCHMARK_OPUS_5.6_2026-12-26.md").read_text(encoding="utf-8")
        sentences = re.findall(r"^(?:VERDICT|COST|QUALITY|ALWAYS) +(.+)$", said, re.M)
        self.assertGreaterEqual(len(sentences), 11)
        self.assertEqual([one for one in sentences if one not in " ".join(page.split())], [])
        tasks = re.findall(r"^  ([\w-]+) +" + r" +".join([r"([\d.]+) (\d+/\d+)[ +]"] * 3) + r" +(.+)$", said, re.M)
        self.assertGreaterEqual(len(tasks), 12)
        rows = {row[0]: row[1:] for row in re.findall(r"^\| `([\w-]+)` \| [^|]+ \| ([^|]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$", page, re.M)}
        self.assertEqual(rows, {t: (f"${a}, {b}", f"${c}, {d}", f"${e}, {f}", on) for t, a, b, c, d, e, f, on in tasks})
        beside = [line.strip() for line in said.split("beside the rule's words", 1)[1].splitlines()[1:]]
        self.assertGreaterEqual(len(beside), 20)
        plain = re.sub(r"<!--.*?-->", "", page)
        self.assertEqual([one for one in beside if one not in plain], [])

    def test_the_table_by_kind_adds_up_the_table_of_every_task(self):
        page = (ROOT / "docs/BENCHMARK_OPUS_5.6_2026-12-26.md").read_text(encoding="utf-8")
        cell = r"\$([\d.]+), (\d+)(?:/| of )(\d+)"
        tasks = re.findall(rf"^\| `[\w-]+` \| ([^|]+) \| {cell} \| {cell} \| {cell} \|", page, re.M)
        kinds = re.findall(rf"^\| ([^|`]+) \| (\d+) \| {cell} \| {cell} \| [^|]+ \| {cell} \|", page, re.M)
        self.assertEqual((len(kinds), sum(int(row[1]) for row in kinds)), (10, len(tasks)))
        for name, count, *cells in kinds:
            mine = [row[1:] for row in tasks if row[0] == name]
            self.assertEqual(len(mine), int(count), name)
            for at in range(0, 9, 3):
                self.assertEqual([sum(int(row[at + n]) for row in mine) for n in (1, 2)], [int(cells[at + 1]), int(cells[at + 2])], name)
                self.assertAlmostEqual(sum(float(row[at]) for row in mine) / len(mine), float(cells[at]), delta=.0101, msg=name)  # each is rounded to a cent


class HardestTasks(unittest.TestCase):
    """The study of two of the round's tasks on stronger settings, which has a section on the round's page."""

    def test_the_page_has_the_table_and_the_sums_as_the_records_give_them(self):
        said = subprocess.run([sys.executable, "-B", str(ROOT / "bench/climb/recount.py")], capture_output=True, text=True, check=True).stdout
        page = (ROOT / "docs/BENCHMARK_OPUS_5.6_2026-12-26.md").read_text(encoding="utf-8")
        part = page.split("\n## The two hardest tasks on stronger settings\n", 1)[1].split("\n## ", 1)[0]
        lines = [[line for line in text.splitlines() if line.startswith("|")] for text in (part, said)]
        self.assertEqual(len(lines[0]), 18)
        self.assertEqual(*lines)
        self.assertIn("solved both tasks every time: no setting\nthe same with the disputed line left out: sonnet-xhigh, opus-xhigh\n", said)
        allows, runs, spent, aside, more = re.search(r"^(8 of 8 still allows \d+ in 100 failures).*\nThe (\d+) runs cost (\S+) at list price\nset aside: (\d) runs for (\S+), 1 fable-high, 1 fable-medium, 3 sonnet-high, 1 sonnet-xhigh$", said, re.M).groups()
        for words in (allows, f"the {runs} cost {spent} at list price", f"They cost {more} more"):
            self.assertIn(words, part)
        self.assertEqual(aside, "6")

    def test_the_records_hold_only_what_each_field_may_and_were_made_under_the_rule(self):
        digest = hashlib.sha256(b"RULES.md\0" + (ROOT / "bench/climb/RULES.md").read_bytes() + b"\0").hexdigest()[:16]
        may = {"task": "csv-import-rules|sync-loses-edits", "setting": "(?:opus|sonnet)-x?high|fable-(?:medium|high)", "run": "[0-7]", "aside": "(?:stopped)?", "usd": r"\d+\.\d+", "solved": "[01]?", "disputed": "[01]?",
               "agents": r"\d", "agents_usd": r"\d+(?:\.\d+)?", "refused": r"\d", "seconds": r"\d+", "started_at": r"2026-12-27T\d\d:\d\dZ", "rules_hash": digest}
        with open(ROOT / "bench/climb/runs.csv", newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual((len(rows), list(rows[0])), (102, list(may)))
        self.assertEqual({(field, row[field]) for row in rows for field, one in may.items() if not re.fullmatch(one, row[field])}, set())


class LateAnswers(unittest.TestCase):
    def test_the_page_has_the_result_and_each_tasks_figures_as_the_rows_give_them(self):
        said = subprocess.run([sys.executable, "-B", str(ROOT / "bench/late/recount.py")], capture_output=True, text=True, check=True).stdout
        page = (ROOT / "docs/LATE_ANSWERS.md").read_text(encoding="utf-8")
        solved, of, left = re.search(r"^PASS: Sonnet 5\.6 solved (\d+) of (\d+), 0 pairs out\. That rules out a failure rate above ([\d.]+)%", said, re.M).groups()
        self.assertIn(f"Sonnet 5.6 solved {solved} of {of} ordinary prompts", page)
        self.assertIn(f"rules out a failure rate above {left}% (95%, one-sided)", page)
        self.assertIn(f"The {left}% counts them as {of} independent draws, but they are ten tasks, twice each, in two conversations. Counted by task, ten of ten rules out only a rate above {100 * (1 - .05 ** .1):.1f}%.", page)
        cost, made = re.search(r"\$([\d.]+) spent, \$([\d.]+) of it on making the conversations", said).groups()
        self.assertIn(f"the test cost ${cost}, ${made} of it for making the conversations", page)
        tasks = re.findall(r"^  ([\w-]+) +sonnet (\d+ of \d+), (\$[\d.]+) +opus (\d+ of \d+), (\$[\d.]+)$", said, re.M)
        self.assertEqual(len(tasks), 10)
        rows = re.findall(r"^\| `([\w-]+)` \| [^|]+ \| ([^|]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$", page, re.M)
        self.assertEqual([(t, a, c, b, d) for t, a, b, c, d in tasks], sorted(rows))
        solved, usd = zip(*re.findall(r"^(?:sonnet|opus): (\d+ of \d+) solved, (\$[\d.]+),", said, re.M))
        self.assertIn(f"\n| All | | {' | '.join(solved + usd)} |\n", page)

    @unittest.skipIf(sys.platform == "win32", "the bench runs on macOS, Linux and WSL2, where Claude Code has an OS sandbox")
    def test_a_reply_that_names_a_file_outside_its_work_is_refused_and_the_file_stays(self):
        with tempfile.TemporaryDirectory() as tmp:
            mine = Path(tmp) / "mine.txt"
            for change in ({"removed": [str(mine)]}, {"files": {str(mine): "taken"}}, {"task": tmp}):
                mine.write_text("mine", encoding="utf-8")
                grade = ("import json, sys; sys.path.insert(0, sys.argv[1]); import recount; one = {**recount.lines('replies.jsonl')[0], **json.loads(sys.argv[2])}; "
                         "recount.lines = lambda name: [one]; recount.grade([{**one, 'grade': {'verdict': 'pass', 'check_hash': ''}}], [])")
                done = subprocess.run([sys.executable, "-B", "-c", grade, str(ROOT / "bench/late"), json.dumps(change)], capture_output=True, text=True)
                with self.subTest(change=change):
                    self.assertEqual((done.returncode, mine.read_text(encoding="utf-8")), (1, "mine"))
                    self.assertIn("replies.jsonl can't be graded:", done.stderr)


if __name__ == "__main__":
    unittest.main()
