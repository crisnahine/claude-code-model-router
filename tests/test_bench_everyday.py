"""The page of the round of 0.3.2 says what the round's records give. Run: python3 -m unittest discover -s tests"""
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
        page = (ROOT / "docs/BENCHMARK_0.3.2.md").read_text(encoding="utf-8")
        sentences = re.findall(r"^(?:VERDICT|COST|QUALITY|ALWAYS) +(.+)$", said, re.M)
        self.assertGreaterEqual(len(sentences), 11)
        self.assertEqual([one for one in sentences if one not in " ".join(page.split())], [])
        tasks = re.findall(r"^  ([\w-]+) +" + r" +".join([r"([\d.]+) (\d+/\d+)[ +]"] * 3) + r" +(.+)$", said, re.M)
        self.assertGreaterEqual(len(tasks), 12)
        rows = {row[0]: row[1:] for row in re.findall(r"^\| `([\w-]+)` \| [^|]+ \| ([^|]+) \| ([^|]+) \| ([^|]+) \| ([^|]+) \|$", page, re.M)}
        self.assertEqual(rows, {t: (f"${a}, {b}", f"${c}, {d}", f"${e}, {f}", on) for t, a, b, c, d, e, f, on in tasks})


if __name__ == "__main__":
    unittest.main()
