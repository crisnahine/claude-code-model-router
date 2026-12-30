"""The page of the round on settings says what its records give. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import sys
import unittest

from support import ROOT

ROUND, PAGE = ROOT / "bench/settings", "BENCHMARK_SETTINGS_2026-12.md"
RULES = {part: hashlib.sha256(b"RULES.md\0" + (ROUND / f"RULES-{part}.md").read_bytes() + b"\0").hexdigest()[:16] for part in ("tasks", "conversations", "quality", "agents")}


def plain(name: str) -> str:
    return " ".join(re.sub(r"<!--.*?-->", "", (ROOT / name).read_text(encoding="utf-8")).split())


class SettingsRound(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.said = subprocess.run([sys.executable, "-B", str(ROUND / "recount.py")], capture_output=True, text=True, encoding="utf-8", check=True).stdout
        with open(ROUND / "runs.csv", newline="", encoding="utf-8") as f:
            cls.rows = list(csv.DictReader(f))
        cls.page = (ROOT / "docs" / PAGE).read_text(encoding="utf-8")

    def cost(self, part: str, setting: str) -> list:
        """How many times as much this setting cost in this part, and its range."""
        row = re.search(rf"^\| {re.escape(setting)} \|.*? times \(.*$", self.said.split(f"## {part}\n", 1)[1], re.M).group()
        return [float(x) for x in re.search(r"([\d.]+) times \(([\d.]+) to ([\d.]+)\)", row).groups()]

    def test_the_page_has_every_table_as_the_records_give_it(self):
        tables = [re.findall(r"(?:^\|.*\n)+", text, re.M) for text in (self.said, self.page)]
        self.assertEqual(len(tables[0]), 10)
        self.assertEqual([one for one in tables[0] if one not in tables[1]], [])

    def test_the_sentences_on_cost_say_what_the_tables_do(self):
        less = lambda x: f"{round(100 * (1 - x))}%"  # noqa: E731
        talk, talks_low, talks_high = self.cost("conversations", "`prompt_effort: on`")
        task, low, high = self.cost("tasks", "`prompt_effort: on`")
        self.assertIn("`session_routing: always` against no plugin at `medium`: 0.82 times (0.67 to 0.99)", self.said)
        medium, always = self.cost("tasks", "No plugin, at `medium`")[0], self.cost("tasks", "`session_routing: always`")[0]
        both, routing = self.cost("conversations", "Both")[0], self.cost("conversations", "`session_routing: always`")
        page = " ".join(self.page.split())
        over, low_over, high_over = (round(100 * float(x) - 100) for x in re.search(r"`prompt_effort: on` against no plugin at `medium`: ([\d.]+) times \(([\d.]+) to ([\d.]+)\)", self.said).groups())
        self.assertIn(f"With `prompt_effort` at `on` a task cost {over}% more than there.", page)
        self.assertIn(f"a task cost {over}% more (95% range {low_over}% to {high_over}%) than at `medium` without the plugin", plain("docs/GUIDE.md"))
        self.assertIn(f"against that a task cost {over}% more", plain("docs/STRATEGY.md"))
        self.assertIn(f"prompt_effort at on cost {over}% more per task", plain("site/llms.txt"))
        for words in (f"`on` cost {less(talk)} less in conversations and {less(task)} less on single tasks", f"`always` cost {less(always)} less on single tasks", f"On the single tasks it cost {less(medium)} less than `xhigh`", "0.82 times that of plain `medium` (0.67 to 0.99)",
                      f"The first two together: {less(both)} less in conversations"):
            self.assertIn(words, page)
        for name, words in (("docs/GUIDE.md", f"a conversation of six prompts cost {less(talk)} less (98.3% range {less(talks_high)} to {less(talks_low)})"), ("docs/GUIDE.md", f"a task cost {less(task)} less (97.5% range {less(high)} to {less(low)})"),
                            ("docs/GUIDE.md", f"a task cost {less(medium)} less there than at `xhigh`, and about as many were solved (46 or 47 of 48,"), ("docs/GUIDE.md", "they cost {:.2f} times as much, but that isn't proven (98.3% range {:.2f} to {:.2f})".format(*routing)),
                            ("docs/STRATEGY.md", f"Conversations cost {less(talk)} less"), ("README.md", f"conversations cost {less(talk)} less in [our benchmark](docs/{PAGE})"), ("README.md", f"cost {routing[0]:.2f} times as much with `always`, [which isn't proven](docs/{PAGE}#conversations)"),
                            ("docs/FAQ.md", f"conversations cost {less(talk)} less in [our benchmark]({PAGE})"), ("site/llms.txt", f"cost {less(talk)} less in conversations of six prompts (98.3% range {less(talks_high)} to {less(talks_low)}) and {less(task)} less per task on 48 single requests"),
                            ("docs/BENCHMARKS.md", f"**{less(talk)} less** per conversation (98.3% range {less(talks_high)} to {less(talks_low)})")):
            self.assertIn(words, plain(name), name)

    def test_the_sentences_on_quality_say_what_the_records_do(self):
        lowered, tasks, left = re.search(r"^Of (\d+) prompts, from (\d+) tasks, that `prompt_effort` alone lowered, (\d+) left a real mistake$", self.said, re.M).groups()
        self.assertIn(f"The {lowered} prompts named at the top are those that `prompt_effort` alone lowered in the first three parts, and come from {tasks} tasks.", self.page)
        ran = [(r["arm"], r["solved_either"]) for r in self.rows if r["part"] == "quality" and not r["aside"] and r["ran_on"] != "opus-xhigh"]
        for arm, words in (("effort", "`prompt_effort` lowered {} of its 112 runs, and {} of those failed."), ("routing", "`always` sent {} of its 112 to Sonnet, and {} of those failed.")):
            self.assertIn(words.format(sum(a == arm for a, _ in ran), ran.count((arm, "0"))), self.page)
        self.assertEqual(self.page.count(f"Of {lowered} prompts that it lowered, {left} left a real mistake"), 1)
        self.assertIn(f"Of {lowered} prompts that it lowered there, {left} left one.", plain("docs/GUIDE.md"))
        fair, checks = self.said.split("### either reading\n", 1)[1].split("### as the checks were\n", 1)
        solved = lambda text, setting: re.search(rf"^\| {re.escape(setting)} \| (\d+) of 112 \|", text, re.M).group(1)  # noqa: E731
        off, on, always = (solved(fair, name) for name in ("`off`", "`prompt_effort: on`", "`session_routing: always`"))
        self.assertIn(f"`always` alone solved {always} of 112 in the part on quality", self.page)
        self.assertIn(f"[{always} of 112 runs, against {off}]({PAGE}#quality)", plain("docs/STRATEGY.md"))
        self.assertIn(f"it solved {on} of 112 runs, against {off}, by either fair reading of two tasks", plain("site/llms.txt"))
        self.assertIn(f"{on} of 112 by either fair reading of two tasks, against {off}. As the checks were: {solved(checks, '`prompt_effort: on`')}, against {solved(checks, '`off`')}", plain("docs/BENCHMARKS.md"))
        argued, mean, low, high = re.search(r"`always` solves (\d+) of 112: -([\d.]+) in 100 \(-([\d.]+) to -([\d.]+)\)", self.said).groups()
        self.assertIn(f"`always` solves {argued} of 112, and by the rule its work then suffers: {mean} in 100 fewer ({high} to {low} fewer).", self.page)

    def test_the_page_names_as_installed_what_the_plugin_ships(self):
        options = json.loads((ROOT / "plugins/model-router/.claude-plugin/plugin.json").read_text(encoding="utf-8"))["userConfig"]
        shipped = {name: str(options[name]["default"]).lower() for name in ("prompt_effort", "session_routing", "verify_gate")}
        rows = dict(re.findall(r"^\| `(\w+)` \| [^|]+ \| [^|]+ \| `(\w+)` \|$", self.page, re.M))
        self.assertEqual(rows, {**shipped, "agent_effort": "high"})

    def test_the_records_hold_only_what_each_field_may_and_were_made_under_the_rules(self):
        word, ran = r"[a-z0-9]+(?:-[a-z0-9]+)*", "(?:opus-(?:xhigh|medium)|sonnet-medium)"
        may = {"part": "|".join(RULES), "task": word, "kind": "(?:easy|medium|hard|new)?", "arm": word, "run": "[0-7]", "aside": "(?:ceiling)?", "usd": r"\d+\.\d+", "solved": "[01]?", "solved_either": "[01]?", "seconds": r"\d+", "agents": r"\d+",
               "ran_on": f"(?:{ran})?", "started_at": r"2026-12-(?:29|30)T\d\d:\d\dZ", "rules_hash": "|".join(RULES.values())}
        prompts = {"conversation": "day-[1-8]", "arm": "today|effort|routing|both", "place": "[1-6]", "task": word, "usd": r"\d+\.\d+", "solved": "[01]", "ran_on": ran}
        for name, count, fields in (("runs.csv", 637, may), ("prompts.csv", 192, prompts)):
            with open(ROUND / name, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            self.assertEqual((len(rows), list(rows[0])), (count, list(fields)), name)
            self.assertEqual({(field, row[field]) for row in rows for field, one in fields.items() if not re.fullmatch(one, row[field])}, set(), name)
            if name == "runs.csv":
                self.assertEqual({(row["part"], row["rules_hash"]) for row in rows}, set(RULES.items()))
                self.assertEqual([row for row in rows if row["solved"] == "1" and row["solved_either"] != "1"], [])


if __name__ == "__main__":
    unittest.main()
