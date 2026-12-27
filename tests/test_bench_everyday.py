"""The pages of the everyday round and of the test of late answers say what their records give. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import re
import subprocess
import sys
import unittest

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


class LateAnswers(unittest.TestCase):
    def test_the_page_has_the_result_and_each_tasks_figures_as_the_rows_give_them(self):
        said = subprocess.run([sys.executable, "-B", str(ROOT / "bench/late/recount.py")], capture_output=True, text=True, check=True).stdout
        page = (ROOT / "docs/LATE_ANSWERS.md").read_text(encoding="utf-8")
        solved, of, left = re.search(r"^PASS: Sonnet 5\.6 solved (\d+) of (\d+), 0 pairs out\. That rules out a failure rate above ([\d.]+)%", said, re.M).groups()
        self.assertIn(f"Sonnet 5.6 solved {solved} of {of} ordinary prompts", page)
        self.assertIn(f"rules out a failure rate above {left}% (95%, one-sided)", page)
        cost, made = re.search(r"\$([\d.]+) spent, \$([\d.]+) of it on making the conversations", said).groups()
        self.assertIn(f"the test cost ${cost}, ${made} of it for making the conversations", page)
        tasks = re.findall(r"^  ([\w-]+) +sonnet (\d+ of \d+), (\$[\d.]+) +opus (\d+ of \d+), (\$[\d.]+)$", said, re.M)
        self.assertEqual(len(tasks), 10)
        rows = re.findall(r"^\| `([\w-]+)` \| [^|]+ \| ([^|]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$", page, re.M)
        self.assertEqual([(t, a, c, b, d) for t, a, b, c, d in tasks], sorted(rows))


if __name__ == "__main__":
    unittest.main()
