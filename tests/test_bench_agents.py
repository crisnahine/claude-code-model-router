"""The page of the round on work with agents says what the round's records give, and the records hold nothing private. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import sys
import unittest

from support import ROOT

ROUND = ROOT / "bench/agents"
PAGE = next(iter(sorted((ROOT / "docs").glob("BENCHMARK_FABLE_5.2_AND_OPUS_5.6_*.md"))))
SIDE, NUMBER, COUNT = r"(?:plain|plugin)-(?:fable|opus)", r"\d+(?:\.\d+)?(?:e-\d+)?", r"\d+"
LOAD, MODEL = rf"(?:{NUMBER}/{NUMBER})?", r"claude-(?:fable|opus|sonnet|haiku)-\d-\d"
# What each field may hold. A new field, or a path, a name, an id or a text in one of these, fails.
FIELDS = {
    "runs.csv": {
        "step": "gate|main|again", "task": "[a-z0-9-]+", "side": f"(?:{SIDE})?", "run": r"\d?", "aside": "[a-z_]*", "usd": NUMBER, "usd_gap": f"(?:{NUMBER})?", "sessions": "(?:(?:end|time|price|ceiling|stopped) ?)*",
        "session_seconds": r"(?:\d+ ?)*", "left": r"(?:\d+ ?)*", "price_limit": NUMBER, "visible_ok": "[01]?", "grade": "(?:pass|fail|broken)?", "found": r"\d*", "of": r"\d*", "stray": r"\d*", "solved": "[01]?", "agents": r"\d*",
        "refused": r"\d*", "thin": "[01]", "seconds": r"\d*", "load_start": LOAD, "load_end": LOAD, "started_at": r"(?:20\d\d-\d\d-\d\dT\d\d:\d\dZ)?", "order": f"(?:{SIDE} ?)*", "rules_hash": "(?:[0-9a-f]{16})?"},
    "conversations.csv": {
        "step": "gate|main|again", "task": "[a-z0-9-]+", "side": SIDE, "run": r"\d", "who": "main|agent", "kind": "(?:redo|check|review|cause|build|work out|read|other)?", "model": rf"(?:{MODEL}(?:\+{MODEL})*)?",
        "effort": r"(?:\w+(?:\+\w+)*)?", "requests": COUNT, "input": COUNT, "cache_write_1h": COUNT, "cache_write_5m": COUNT, "cache_read": COUNT, "output": COUNT, "usd": NUMBER}}


def table(name: str) -> list[dict]:
    with open(ROUND / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class RoundOnAgents(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # In a process of its own, since the round's files have names such as `read` and `rule`.
        cls.said = subprocess.run([sys.executable, "-B", str(ROUND / "recount.py")], capture_output=True, text=True, encoding="utf-8", check=True).stdout
        cls.page = PAGE.read_text(encoding="utf-8")

    def test_the_page_has_each_sentence_of_the_rule_as_the_records_give_it(self):
        sentences = re.findall(r"^(?:VERDICT|QUALITY|COST|SOLVED|ALWAYS) +(.+)$", self.said, re.M)
        self.assertGreaterEqual(len(sentences), 8)
        self.assertEqual([one for one in sentences if one not in " ".join(self.page.split())], [])
        self.assertIn(f"\n**{sentences[0]}**\n", self.page.split("\n## ", 1)[0])

    def test_the_page_has_each_tasks_cost_as_the_records_give_it(self):
        found = re.findall(r"^  ([\w-]+) +" + r" +".join([r"([\d.]+)([ x])[ +]"] * 4) + "$", self.said, re.M)
        want = {task: [usd + (" (not solved)" if x == "x" else "") for usd, x in zip(rest[::2], rest[1::2])] for task, *rest in found}
        part = self.page.split("\n## Every task\n", 1)[1].split("\n## ", 1)[0]
        self.assertEqual({m[1]: m[2].split(" | ") for m in re.finditer(r"^\| `([\w-]+)`[^|]* \| [^|]+ \| (.+) \|$", part, re.M)}, want)

    def test_the_page_says_nothing_that_the_rule_forbids(self):
        self.assertNotRegex(self.page, r"(?i)same quality|\bequal|\bup to\b")

    def test_the_rule_is_the_one_that_each_run_was_made_under(self):
        digest = hashlib.sha256(b"RULES.md\0" + (ROUND / "RULES.md").read_bytes() + b"\0").hexdigest()[:16]
        self.assertEqual({digest}, {json.loads((ROUND / "FROZEN.json").read_text(encoding="utf-8"))["rules_hash"], *(row["rules_hash"] for row in table("runs.csv") if row["rules_hash"])})

    def test_the_records_hold_only_what_each_field_may(self):
        for name, fields in FIELDS.items():
            rows = table(name)
            self.assertEqual(list(rows[0]), list(fields), name)
            self.assertEqual({(field, row[field]) for row in rows for field, may in fields.items() if not re.fullmatch(may, row[field])}, set(), name)

    def test_each_conversations_price_is_its_tokens_at_list_price(self):
        prices = json.loads((ROOT / "bench/prices.json").read_text(encoding="utf-8"))
        for row in table("conversations.csv"):
            if row["model"] and "+" not in row["model"]:
                usd = sum(int(row[kind]) * prices[row["model"]][price] / 1e6 for kind, price in
                          (("input", "input"), ("output", "output"), ("cache_read", "cache_read"), ("cache_write_5m", "cache_write"), ("cache_write_1h", "cache_write_1h")))
                self.assertAlmostEqual(usd, float(row["usd"]), places=4)


if __name__ == "__main__":
    unittest.main()
