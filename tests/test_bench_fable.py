"""The page of the round in a Fable session says what the round's records give, and the records hold nothing private. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import sys
import unittest

from support import ROOT

ROUND = ROOT / "bench/fable"
PAGE = ROOT / "docs/BENCHMARK_FABLE_5.2.md"
SIDE, NUMBER, COUNT = r"(?:plain|plugin)-(?:medium|xhigh)", r"\d+(?:\.\d+)?", r"\d+"
# What each field may hold. A new field, or a path, a name, an id or a text in one of these, fails.
FIELDS = {
    "runs.csv": {
        "step": "gate|main|again", "task": "[a-z0-9-]+", "side": SIDE, "run": r"\d", "aside": "(?:limit|ceiling|stopped|no_result|network|agent_limit|killed)?", "usd": NUMBER, "usd_told": f"(?:{NUMBER})?",
        "sessions": "(?:(?:end|time|price|ceiling|stopped) ?)*", "session_seconds": r"(?:\d+ ?)*", "price_limit": NUMBER, "visible_ok": "[01]?", "grade": "(?:pass|fail)?", "found": r"\d*",
        "of": r"\d*", "stray": r"\d*", "solved": "[01]?", "agents": COUNT, "refused": COUNT, "refused_unseen": r"\d*", "thin": "[01]", "seconds": COUNT,
        "started_at": r"2026-12-\d\dT\d\d:\d\dZ", "order": f"(?:{SIDE} ?)*", "rules_hash": "[0-9a-f]{16}"},
    "conversations.csv": {
        "step": "gate|main|again", "task": "[a-z0-9-]+", "side": SIDE, "run": r"\d", "who": "main|agent", "kind": "(?:redo|check|review|cause|build|work out|read|other)?",
        "model": r"claude-(?:fable|opus|sonnet|haiku)-\d-\d", "effort": "medium|high|xhigh", "requests": COUNT, "input": COUNT, "cache_write_1h": COUNT, "cache_write_5m": COUNT,
        "cache_read": COUNT, "output": COUNT, "usd": NUMBER}}
# A home folder, this project's scratch folders, a mail address, a key or token, and a session's id.
PRIVATE = r"/Users/|/home/\w|/private/(?:tmp|var)/\w+-\d|[\w.+-]+@[\w-]+\.\w|sk-ant-|[0-9a-f]{8}-[0-9a-f]{4}-|\b[0-9a-f]{32}\b"


def table(name: str) -> list[dict]:
    with open(ROUND / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


class FableRound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # In a process of its own, since the round's files have names such as `read` and `rule`.
        cls.said = subprocess.run([sys.executable, "-B", str(ROUND / "recount.py")], capture_output=True, text=True, check=True).stdout
        cls.page = PAGE.read_text(encoding="utf-8")
        cls.words = " ".join(cls.page.split())

    def rows(self, heading: str) -> list[list[str]]:
        part = self.page.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
        return [[cell.strip() for cell in line.strip("|").split(" | ")] for line in part.splitlines() if line.startswith("| ")][2:]

    def test_the_page_has_each_sentence_of_the_rule_as_the_records_give_it(self):
        sentences = re.findall(r"^(?:COST|QUALITY|ALWAYS) +(.+)$", self.said, re.M)
        self.assertGreaterEqual(len(sentences), 7)
        self.assertEqual([one for one in sentences if one not in self.words], [])

    def test_the_page_has_each_tasks_cost_as_the_records_give_it(self):
        found = re.findall(r"^  ([\w-]+) +" + r" +".join([r"([\d.]+)([ x])[ +]"] * 4) + "$", self.said, re.M)
        self.assertEqual(len(found), 21)
        want = {task: [usd + (" (not solved)" if x == "x" else "") for usd, x in zip(rest[::2], rest[1::2])] for task, *rest in found}
        self.assertEqual({re.match(r"`([\w-]+)`", row[0])[1]: row[2:] for row in self.rows("Every task")}, want)

    def test_the_other_tables_and_figures_are_the_ones_recount_prints(self):
        kinds = {kind: [tasks, *costs.split(", ")] for kind, tasks, costs in re.findall(r"^  ([A-Z][\w ]+), (\d+) tasks: (\$.+)$", self.said, re.M)}
        self.assertEqual({row[0]: row[1:] for row in self.rows("By kind of work")}, kinds)
        who = {name[0].upper() + name[1:] if name.startswith("m") else name: list(rest)
               for name, *rest in re.findall(r"^  (\w+, with(?:out)?): main (\$[\d.]+), agents (\d+) for (\$[\d.]+):", self.said, re.M)}
        self.assertEqual({row[0]: row[1:4] for row in self.rows("Who did the work")}, who)
        self.assertEqual(len(who), 4)

        def cell(part: str, name: str) -> list[str]:
            got = re.search(rf"^{part}.*?^  {name}, \d+ tasks: ([\d.]+ times) \(95% range ([^)]+)\), in dollars a task ([-+])([\d.]+) \(([-+])([\d.]+) to ([-+])([\d.]+)\), by the rule: costs less$", self.said, re.M | re.S)
            return [f"{got[1]} ({got[2]})", f"{got[3]}${got[4]} ({got[5]}${got[6]} to {got[7]}${got[8]})"]
        shown = [row[1:] for row in self.rows("The same figures without the unsolved runs")]
        self.assertEqual(shown[1:], [cell(part, "medium") + cell(part, "xhigh") for part in ("Only what each run spent", "Without the tasks that a side never finished")])

    def test_the_head_of_the_page_has_the_records_sums_and_solved_runs(self):
        sums = dict(re.findall(r"^  (\w+, with(?:out)?): (\$[\d.]+), spent", self.said, re.M))
        solved = dict(re.findall(r"^  ((?:plain|plugin)-\w+): solved (\d+ of \d+)", self.said, re.M))
        saved = {effort: rest for effort, *rest in re.findall(r"^COST .+ session at (\w+), the work cost (\d+%) less .+ \(95% range (\d+%) to (\d+%) less\)\. In dollars a task: -([\d.]+) \(-([\d.]+) to -([\d.]+)\)", self.said, re.M)}
        self.assertIn(f"cost {saved['medium'][0]} less a task at medium effort, and {saved['xhigh'][0]} less at xhigh.**", self.page.split("\n| ", 1)[0])
        ruled = []
        for effort in ("medium", "xhigh"):
            row = re.search(rf"^\| At {effort} \| (.+) \|$", self.page, re.M)[1].split(" | ")
            less, low, high, usd, most, least = saved[effort]
            self.assertEqual(row, [sums[f"{effort}, without"], sums[f"{effort}, with"], f"{less} less ({low} to {high})", solved[f"plain-{effort}"], solved[f"plugin-{effort}"]])
            times, best, worst = (f"{1 - int(share[:-1]) / 100:.2f}" for share in (less, high, low))
            ruled += [f"{times} times ({best} to {worst})", f"-${usd} (-${most} to -${least})"]
        self.assertEqual(self.rows("The same figures without the unsolved runs")[0][1:], ruled)

    def test_the_page_says_nothing_that_the_rule_forbids(self):
        for page in (self.page, "\n".join(line for line in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines() if "BENCHMARK_FABLE_5.2.md" in line)):
            self.assertNotRegex(page, r"(?i)same quality|\bequal|\bup to\b")
            # The sentence on xhigh against medium stands wherever the round's cost does.
            self.assertIn("1.01 times as much as without it", " ".join(page.split()))

    def test_each_page_that_names_the_saving_says_what_speaks_against_it(self):
        said = json.loads((ROOT / "bench/headline.json").read_text(encoding="utf-8"))["said"]
        for name in ("README.md", "CHANGELOG.md", "docs/FAQ.md", "docs/STRATEGY.md", "docs/BENCHMARKS.md", "plugins/model-router/README.md", "site/index.html", "site/llms.txt"):
            page = (ROOT / name).read_text(encoding="utf-8")
            told = " ".join(re.sub(r"<!--.*?-->|<[^>]*>|[`*]", "", page, flags=re.S).split())
            with self.subTest(name):
                self.assertIn(f"{said['fable_cross']} as much as without it at medium ({'' if name == 'CHANGELOG.md' else '95% range '}{said['fable_cross_range']})", told)
                self.assertRegex(told, r"plain Opus 5\.6 (?:session solved the same (?:tasks|ones)|did the tasks) (?:\[?for less)|Opus 5\.6 alone solves these tasks too|[Pp]lain Opus 5\.6 solved them too, for \$\d")
                self.assertIn("BENCHMARK_FABLE_5.2.md", page)
        # Nothing fills the changelog's lines under Unreleased.
        line = next(line for line in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8").splitlines() if "BENCHMARK_FABLE_5.2.md" in line)
        self.assertEqual([said[name] for name in ("fable_tasks", "fable_medium", "fable_medium_range", "fable_xhigh", "fable_xhigh_range") if said[name] not in line], [])
        # One task's cost is in no comparison, and the table gives the solved runs of all 21 beside the saving.
        table = [line for line in (ROOT / "docs/BENCHMARKS.md").read_text(encoding="utf-8").splitlines() if line.startswith("| ")]
        for effort in ("fable_medium", "fable_xhigh"):
            self.assertEqual(sum(f"| **{said[effort]}** per task over {said['fable_tasks']} of them ({said[effort + '_range']}) |" in line for line in table), 1, effort)

    def test_the_repeats_stand_on_both_pages_as_the_records_have_them(self):
        runs = [row for row in table("runs.csv") if not row["aside"]]
        again = [row for row in runs if row["step"] == "again"]
        self.assertEqual(len(again), 12)
        plain, plugin = (sum(row["solved"] == "0" for row in again if row["side"].startswith(side)) or "none" for side in ("plain", "plugin"))
        for page in (PAGE, ROOT / "docs/BENCHMARKS.md"):
            self.assertIn(f"Of the 6 repeats on each side, {plain} failed without Model Router and {plugin} with it.", page.read_text(encoding="utf-8"), page.name)
        shown = [(*re.fullmatch(r"`([\w-]+)` at (\w+)", row[0]).groups(), ("First", "Second", "Third").index(row[1]), row[2]) for row in self.rows("The three tasks that one side alone solved")]
        kept = [(row["task"], row["side"].split("-")[1], int(row["run"]), "With" if row["side"].startswith("plugin") else "Without") for row in runs if row["solved"] == "0"]
        self.assertEqual(sorted(shown), sorted(kept))

    def test_the_rule_is_the_one_that_each_run_was_made_under(self):
        digest = hashlib.sha256(b"RULES.md\0" + (ROUND / "RULES.md").read_bytes() + b"\0").hexdigest()[:16]
        self.assertEqual({digest}, {json.loads((ROUND / "FROZEN.json").read_text(encoding="utf-8"))["rules_hash"], *(row["rules_hash"] for row in table("runs.csv") if row["aside"] != "killed")})

    def test_the_records_hold_only_what_each_field_may_and_no_file_has_anything_private(self):
        for name, fields in FIELDS.items():
            rows = table(name)
            self.assertEqual(list(rows[0]), list(fields), name)
            self.assertEqual({(field, row[field]) for row in rows for field, may in fields.items() if not re.fullmatch(may, row[field]) and (row[field] or row.get("aside") != "killed")}, set(), name)
        for path in [PAGE, *(p for p in ROUND.rglob("*") if p.is_file() and "__pycache__" not in p.parts)]:
            with self.subTest(path.name):
                self.assertEqual(re.findall(PRIVATE, path.read_text(encoding="utf-8")), [])

    def test_each_conversations_price_is_its_tokens_at_list_price_and_together_they_are_the_runs(self):
        prices, sums = json.loads((ROOT / "bench/prices.json").read_text(encoding="utf-8")), {}
        for row in table("conversations.csv"):
            usd = sum(int(row[kind]) * prices[row["model"]][price] / 1e6 for kind, price in
                      (("input", "input"), ("output", "output"), ("cache_read", "cache_read"), ("cache_write_5m", "cache_write"), ("cache_write_1h", "cache_write_1h")))
            self.assertAlmostEqual(usd, float(row["usd"]), places=4)
            key = tuple(row[k] for k in ("step", "task", "side", "run"))
            sums[key] = sums.get(key, 0) + float(row["usd"])
        runs = {tuple(row[k] for k in ("step", "task", "side", "run")): row for row in table("runs.csv") if not row["aside"]}
        self.assertEqual(set(sums), set(runs))
        # The page names the runs that the round priced under Claude Code's own total. The parts of all but one come to more as well.
        under = {key for key, row in runs.items() if float(row["usd_told"] or 0) - float(row["usd"]) > .01}
        more = {key for key, row in runs.items() if abs(float(row["usd"]) - sums[key]) > .001 and row["usd_told"]}
        self.assertEqual((more - under, under - more), (set(), {("again", "deadlock-three-modules", "plugin-xhigh", "1")}))  # the page names this one
        self.assertEqual({key[2] for key in under if key[0] == "main"}, {"plain-medium", "plain-xhigh"})


if __name__ == "__main__":
    unittest.main()
