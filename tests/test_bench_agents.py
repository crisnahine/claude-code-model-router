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

    def line(self, start: str) -> str:
        """What the recount says behind these words."""
        return re.search(rf"^  {re.escape(start)}(.+)$", self.said, re.M)[1]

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

    def test_the_pages_other_tables_and_counts_are_as_the_records_give_them(self):
        line, lines = self.line, []
        cost, solved = (re.findall(r"with(?:out)?: (\S+?)(?:,|$)", line(start)) for start in ("cost until solved, 20 tasks: ", "runs solved: "))
        for n, session in enumerate(("Fable 5.2", "Opus 5.6")):
            of = [f"{one} of 21" for one in solved[2 * n:2 * n + 2]]
            lines.append(" | ".join([f"| {session}", *cost[2 * n:2 * n + 2], *line(f"{session}, by what was spent alone: ").split(", "), *of]) + " |")
            for side in ("without", "with"):
                main, agents, usd, ran = re.match(r"main (\S+), (\d+) agents (\S+): (.+)", line(f"{session}, {side}: ")).groups()
                lines.append(f"| {session} {side} | {main} | {agents} | {usd} | {ran} |")
        for kind, tasks, usd in re.findall(r"^  ([A-Z][a-z ]+), (\d+) tasks: (\$.+)$", self.said, re.M):
            lines.append(f"| {kind} | {tasks} | {usd.replace(', ', ' | ')} |")
        self.assertEqual(len(lines), 10)
        lines += [f"{runs} runs of `{step}` cost {usd}" for step, runs, usd in re.findall(r"^  (gate|main): (\d+) runs that count, (\S+)$", self.said, re.M)]
        lines += [f"In the Fable session {line('Fable 5.2: ').split(' tasks')[0].replace('of', 'of the')} tasks", f"in the Opus session {line('Opus 5.6: ').split(' of')[0]}."]
        self.assertEqual([one for one in lines if one not in self.page], [])

    def test_the_pages_sentences_on_doubts_have_the_counts_of_the_records(self):
        want = []
        for start, words in (("with a session ended by its time: ", "By its time: "), ("refused tool calls: ", "Claude Code refused some: "),
                             ("begun or ended on an overloaded machine: ", "By session: ")):
            counts = re.findall(r"(\w+ [\d.]+), (with(?:out)?): (\d+)", self.line(start))
            self.assertEqual(len(counts), 4)
            want.append(words + ", ".join(f"{n} in {session} {side}" for session, side, n in counts if n != "0") + ".")
        aside, usd = re.match(r"(\d+) runs, (\S+)$", self.line("set aside, killed: ")).groups()
        ratio, low, high = (round(100 - 100 * float(x)) for x in re.match(r"(\S+) times \((\S+) to (\S+)\)", self.line("Opus 5.6, by what was spent alone: ")).groups())
        gap = self.line("the most by which a price differs from Claude Code's own total: ")
        want += [f"**{aside} runs were set aside as no result,**", f"The {usd} that was reserved for them", f"cost {ratio}% less with the plugin (95% range {high}% to {low}%)",
                 f"differs from it by {gap} at most"]
        self.assertEqual([one for one in want if one not in self.page], [])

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
