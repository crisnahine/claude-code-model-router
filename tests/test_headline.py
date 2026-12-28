"""The figures of the newest benchmark round on the pages: each comes from its records, and none is typed by hand."""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import xml.dom.minidom
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOK = json.loads((ROOT / "bench/headline.json").read_text(encoding="utf-8"))
NEWEST, SAID, COUNTED = BOOK["hand"]["round"], BOOK["said"], BOOK["counted"]
UNTRUE = "no longer true, so rewrite it on the pages and in bench/headline.json: "
OURS = ("plugin", "router")  # the side with Model Router, as the rounds name it


def check(root: Path, *options: str) -> subprocess.CompletedProcess:
    """In a process of its own, since the round's modules have names such as `rule`, which other tests load from elsewhere."""
    if sys.platform == "win32":
        raise unittest.SkipTest("the pages take their figures through the bench, which runs on macOS, Linux and WSL2 alone")
    return subprocess.run([sys.executable, "-B", str(root / "tools/headline.py"), *options], capture_output=True, text=True, encoding="utf-8")


class Headline(unittest.TestCase):
    def test_the_pages_and_the_charts_are_what_the_records_give(self):
        done = check(ROOT, "--check")
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def test_each_chart_is_an_image_that_says_its_figures_in_words_too(self):
        charts = sorted((ROOT / "docs/assets").glob(f"bench-{Path(NEWEST['page']).stem.split('_', 1)[1]}-*.svg"))
        self.assertEqual(len(charts), 8)
        for path in charts:
            svg = xml.dom.minidom.parse(str(path)).documentElement
            self.assertRegex(svg.getAttribute("aria-label"), r"\d+% (?:less|more)", path.name)
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"<script|https?://(?!www\.w3\.org/2000/svg)", path.name)
            if "-saving-" in path.name:  # it is the one that gets passed on alone, and the rule allows no saving without its setting
                self.assertIn(f">Model Router with session_routing at {NEWEST['setting']}</text>", path.read_text(encoding="utf-8"))

    def test_the_table_of_all_rounds_has_each_round_that_has_a_page(self):
        table = "\n".join(line for line in (ROOT / "docs/BENCHMARKS.md").read_text(encoding="utf-8").splitlines() if line.startswith("| ["))
        self.assertEqual([page.name for page in (ROOT / "docs").glob("BENCHMARK_*.md") if f"]({page.name})" not in table], [])

    def test_a_verdict_names_the_models_and_no_version_of_the_plugin(self):
        first = {path.name: path.read_text(encoding="utf-8").split("\n# ", 1)[1].split("\n\n")[1] for path in (ROOT / "docs").glob("BENCHMARK_*.md") if not re.search(r"\d\.\d+\.\d", path.stem)}
        first["STRATEGY.md"] = (ROOT / "docs/STRATEGY.md").read_text(encoding="utf-8").split("\n## What won\n", 1)[1].split("\n## ", 1)[0]
        self.assertGreater(len(first), 3)
        self.assertEqual({name: found for name, text in first.items() if (found := re.findall(r"\b0\.\d+\.\d+\b", re.sub(r"\]\([^)]*\)", "]", text)))}, {})


class Words(unittest.TestCase):
    """How a figure is said, whichever way a round comes out."""

    def tool(self):
        spec = importlib.util.spec_from_file_location("headline_words", ROOT / "tools/headline.py")
        tool = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tool)
        return tool

    def test_the_chart_of_all_tasks_hides_no_dot_and_names_no_task_for_one_lost_run(self):
        tool, runs = self.tool(), 4
        near = lambda cost, n: [cost + .012 * (k % 9) for k in range(n)]  # noqa: E731
        for costs, lost in ((near(.6, 48), 2), (near(.5, 20) + near(1.1, 27) + [2.4], 1), (near(.45, 30) + near(1.05, 17) + [1.75], 2)):
            by = {f"task-{n}": {"opus": [1, runs], "router": [cost, runs - lost * (not n)], "sonnet": [.5, runs], "runs": runs, "ran_on": f"{'opus' if cost > 1 else 'sonnet'} {runs}"} for n, cost in enumerate(costs)}
            part = {"tasks": 1, "ratio": 1}
            chart, _ = tool.draw_tasks(BOOK["hand"], {**COUNTED, "tasks": len(by), "by_task": by, "worst": {"task": "task-0", "only_opus": lost}, "always": part, "never": part, "some": part})
            drawn = " ".join(chart.parts)
            dots = [(float(y), float(r)) for y, r in re.findall(r'cy="(-?[\d.]+)" r="([\d.]+)"', drawn)][2:]  # the first two are the key's
            self.assertEqual(len(dots), len(by))
            self.assertGreaterEqual(min(y - r for y, r in dots), 122)  # the label ends above it
            self.assertLessEqual(len(re.findall(r">(?:\d+% (?:less|more)|Opus alone)</text>", drawn)), 6)
            self.assertEqual("task-0: solved" in drawn, lost > 1)

    def test_a_range_says_on_which_side_of_nothing_its_ends_lie(self):
        tool = self.tool()
        for low, high, words in ((.71, .86, "14% to 29%"), (.88, 1.05, "5% more to 12% less"), (1.12, 1.45, "12% to 45%"), (.88, .998, "0.2% to 12%")):
            self.assertEqual(tool.spread({"low": low, "high": high}), words)
        for low, high, words in ((-.062, .015, "6.2 in 100 fewer to 1.5 in 100 more"), (-.063, -.012, "1.2 in 100 to 6.3 in 100 fewer"), (.004, .05, "0.4 in 100 to 5.0 in 100 more")):
            self.assertEqual(tool.apart_range(low, high), words)

    def test_the_table_of_requests_says_mostly_only_of_more_than_half_the_runs(self):
        tool, hand = self.tool(), BOOK["hand"]
        for went, words in (("sonnet 2, opus 2", "half on Sonnet"), ("opus 2, sonnet 2", "half on Sonnet"), ("opus 1, sonnet 3", "mostly on Sonnet"), ("opus 3, sonnet 1", "mostly on Opus"), ("opus 4", "on Opus"),
                            ("opus 2, sonnet 1, haiku 1", "half on Opus"), ("opus 1, sonnet 1, haiku 1", "partly on Sonnet")):
            c = {**COUNTED, "by_task": {t: {**one, "ran_on": went} for t, one in COUNTED["by_task"].items()}}
            self.assertEqual({re.sub(r"^\**\$[\d.]+\** ", "", row.split(" | ")[2]) for row in tool.requests_table(hand, c).splitlines()[2:]}, {words}, went)

    def test_a_shown_task_that_no_side_solved_is_named_with_what_a_run_there_cost(self):
        tool, hand = self.tool(), BOOK["hand"]
        first, second = [task for task, _ in tool.requests(hand, COUNTED)][:2]
        solved = {t: {k: v for k, v in one.items() if k != "a_run"} for t, one in COUNTED["by_task"].items()}
        say = lambda by: tool.said({**hand, "in_short": {first: "the first"}}, {**COUNTED, "by_task": {**solved, **by}})["requests_unsolved"]  # noqa: E731
        self.assertEqual(say({}), "")
        by = {first: {**solved[first], "a_run": [1.234, 2, .5]}}
        self.assertEqual(say(by), "No side solved the first. A run of it cost $1.23 on Opus alone, $2.00 with Model Router and $0.50 on plain Sonnet.")
        self.assertEqual(say({**by, second: {**solved[second], "a_run": [1, 1, 1]}}), f"No side solved the first. A run of it cost $1.23 on Opus alone, $2.00 with Model Router and $0.50 on plain Sonnet. No side solved \"{hand['requests'][second]}\". A run of it cost $1.00 on Opus alone, $1.00 with Model Router and $1.00 on plain Sonnet.")

    def test_what_sorting_costs_and_how_many_reviews_stayed_come_from_the_records(self):
        tool, hand = self.tool(), BOOK["hand"]
        for usd, words in ((.00206, "a fifth of a cent"), (.00246, "a quarter of a cent"), (.0049, "half a cent"), (.0123, "$0.0123")):
            self.assertEqual(tool.said(hand, {**COUNTED, "sort_usd": usd})["sort_usd"], words)
        kinds = [{**k, "runs": 24, "left": 8 if k["name"] == "Reviews" else 1} for k in COUNTED["kinds"]]
        self.assertEqual(tool.said(hand, {**COUNTED, "kinds": kinds})["reviews_stayed"], "16 of 24")
        self.assertEqual([tool.apart(share) for share in (-.0208, 0, .125)], ["2.1 runs in 100 fewer", "as many runs", "12.5 runs in 100 more"])
        for runs, words in (([4, 4], "4"), ([4, 3], "3 or 4"), ([2, 3, 4], "2 to 4")):
            self.assertEqual(tool.runs_each({"by_task": {str(n): {"runs": k} for n, k in enumerate(runs)}}), words)


class Copies(unittest.TestCase):
    """What a change to a copy of the repository does."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "copy"
        shutil.copytree(ROOT, self.root, ignore=shutil.ignore_patterns(".git", "node_modules", "__pycache__", "repo", "solution", "site-packages"))

    def change(self, path: str, old: str, new: str, times: int = 1) -> None:
        text = (self.root / path).read_text(encoding="utf-8")
        self.assertIn(old, text)
        (self.root / path).write_text(text.replace(old, new, times), encoding="utf-8")

    def test_a_figure_typed_by_hand_is_found_on_the_first_page_and_on_the_others(self):
        self.change("README.md", "## Requirements\n", "It costs 31% less, or $5.10 in place of 32%.\n\n## Requirements\n")
        self.change("docs/GUIDE.md", "\n### The routing pane\n", f"\nIt solved {SAID['solved']} runs.\n\n### The routing pane\n")
        done = check(self.root, "--check")
        self.assertEqual(done.returncode, 1)
        for figure in ("31% less", "$5.10", "32%"):
            self.assertIn(f"README.md: typed by hand, so put it between marks: {figure}\n", done.stderr)
        self.assertIn(f"docs/GUIDE.md: typed by hand, so put it between marks: {SAID['solved']}", done.stderr)

    def test_a_broken_number_in_a_record_is_said_in_one_line(self):
        records = self.root / NEWEST["records"]
        lines = records.read_text(encoding="utf-8").splitlines(keepends=True)
        cells = lines[1].split(",")
        cells[lines[0].strip().split(",").index("usd")] = "twelve"
        records.write_text("".join([lines[0], ",".join(cells), *lines[2:]]), encoding="utf-8")
        done = check(self.root, "--check")
        self.assertEqual((done.returncode, done.stderr.count("\n")), (1, 1), done.stderr)
        self.assertIn("twelve", done.stderr)

    def test_a_line_that_starts_with_a_mark_is_refused(self):
        line = re.search(r"^.*(?=<!--f requests_saved-->)", (self.root / "README.md").read_text(encoding="utf-8"), re.M)[0]
        self.change("README.md", line + "<!--f requests_saved-->", "<!--f requests_saved-->")
        self.assertIn("a line starts with a mark", check(self.root, "--check").stderr)

    def times(self, path: str, factor: float) -> None:
        """Makes each run with the plugin cost so many times as much."""
        rows = (self.root / path).read_text(encoding="utf-8").splitlines(keepends=True)
        names = rows[0].strip().split(",")
        side, usd = names.index("side"), names.index("usd")
        dearer = []
        for row in rows[1:]:
            cells = row.split(",")
            if cells[side].startswith(OURS):
                cells[usd] = f"{factor * float(cells[usd]):.6f}"
            dearer.append(",".join(cells))
        (self.root / path).write_text(rows[0] + "".join(dearer), encoding="utf-8")

    def test_new_records_of_the_round_on_fable_are_seen_on_every_page_that_quotes_it(self):
        self.times("bench/fable/runs.csv", 2)
        told = check(self.root, "--check").stderr
        for page in ("README.md", "docs/FAQ.md", "docs/STRATEGY.md", "plugins/model-router/README.md", "site/index.html", "site/llms.txt"):
            self.assertIn(f"\n{page}: out of date", told)
        self.assertIn(f"{UNTRUE}In a Fable session work with agents cost less with Model Router", told)

    def test_new_records_of_the_round_on_work_with_agents_are_seen_on_every_page_that_quotes_it(self):
        self.times("bench/agents/runs.csv", 3 if COUNTED["agents"]["fable"]["word"] == "costs less" else .2)
        told = check(self.root, "--check").stderr
        for page in ("README.md", "CHANGELOG.md", "docs/FAQ.md", "docs/STRATEGY.md", "plugins/model-router/README.md", "site/index.html", "site/llms.txt"):
            self.assertRegex(told, rf"(?m)^{page}: out of date")
        self.assertIn(f"{UNTRUE}The round on work with agents came out as the pages say, in the Fable and in the Opus session", told)

    def test_new_records_renew_every_page_and_say_which_sentence_is_no_longer_true(self):
        dearer = COUNTED["router"]["word"] == "costs less"  # whatever came out, the records are made to say the other thing
        self.times(NEWEST["records"], 2 if dearer else .2)
        self.assertIn("README.md: out of date", check(self.root, "--check").stderr)
        done = check(self.root)
        self.assertEqual(done.returncode, 1)
        self.assertIn(UNTRUE, done.stderr)
        saved = json.loads((self.root / "bench/headline.json").read_text(encoding="utf-8"))["said"]["saved"]
        self.assertRegex(saved, rf"^\d+% {'more' if dearer else 'less'}$")
        for page in ("README.md", "docs/BENCHMARKS.md", NEWEST["page"], "docs/FAQ.md", "docs/GUIDE.md", "plugins/model-router/README.md", "bench/README.md", "site/index.html", "site/llms.txt", "CHANGELOG.md"):
            text = (self.root / page).read_text(encoding="utf-8")
            self.assertIn(saved, re.sub(r"<!--.*?-->", "", text), page)
            self.assertNotRegex(text, rf"(?i)(?:<!--f saved-->|a task cost ){re.escape(SAID['saved'])}", page)

    def test_what_ran_is_said_in_one_place_and_every_page_takes_it_from_there(self):
        now = "What ran is told here."
        self.change("bench/headline.json", NEWEST["ran"], now)
        check(self.root)
        for page in ("README.md", "docs/BENCHMARKS.md", "docs/FAQ.md", "docs/GUIDE.md", "plugins/model-router/README.md", "bench/README.md", "site/index.html", "site/llms.txt", "CHANGELOG.md"):
            text = re.sub(r"<!--.*?-->", "", (self.root / page).read_text(encoding="utf-8"))
            self.assertNotIn(NEWEST["ran"], text, page)
            self.assertIn(now, text, page)

    def test_the_place_where_the_rule_stood_belongs_to_the_round(self):
        public, now = NEWEST["rule_public"], "https://github.com/somebody/else/pull/1"
        for words in (public["url"], public["since"].split()[0]):
            self.assertIn(words, (self.root / NEWEST["page"]).read_text(encoding="utf-8"))
        self.change("bench/headline.json", public["url"], now)
        check(self.root)
        text = (self.root / "README.md").read_text(encoding="utf-8")
        self.assertNotIn(public["url"], text)
        self.assertIn(f"[stood on GitHub]({now}) since {public['since']}", text)

    def test_a_round_that_solves_far_more_or_far_fewer_runs_has_its_sentences_written_anew(self):
        path, now = self.root / NEWEST["records"], "1" if COUNTED["quality"]["word"] == "solves fewer" else "0"
        head, *rows = path.read_text(encoding="utf-8").splitlines(keepends=True)
        side, solved = (head.strip().split(",").index(name) for name in ("side", "solved"))
        path.write_text(head + "".join(",".join([now if n == solved and cells[side] in OURS else cell for n, cell in enumerate(cells)]) for cells in (row.split(",") for row in rows)), encoding="utf-8")
        self.assertIn(UNTRUE, check(self.root).stderr)

    def test_the_setting_that_ran_stands_beside_the_saving_on_every_page_and_is_the_one_in_the_rule(self):
        """The rule allows no saving without it, and `on` can be either of two."""
        other = {"auto": "always", "always": "auto"}[NEWEST["setting"]]
        self.change("bench/headline.json", f'"setting": "{NEWEST["setting"]}"', f'"setting": "{other}"')
        done = check(self.root)
        self.assertIn(f"{UNTRUE}The setting that ran is the one that the round's rule names", done.stderr)
        for page in ("README.md", "docs/BENCHMARKS.md", "docs/FAQ.md", "docs/STRATEGY.md", "plugins/model-router/README.md", "bench/README.md", "CHANGELOG.md"):
            self.assertRegex(re.sub(r"<!--.*?-->", "", (self.root / page).read_text(encoding="utf-8")), rf"(?i)(session_routing`(\]\([^)]*\))?|the option) at `{other}`", page)
        self.assertRegex((self.root / "site/index.html").read_text(encoding="utf-8"), rf"<code>session_routing</code> at <!--f setting--><code>{other}</code><!--/f-->")
        self.assertIn(f"Model Router with session_routing at {other} ", (self.root / "site/llms.txt").read_text(encoding="utf-8"))

    def test_a_block_that_lacks_a_run_is_left_out_as_the_rule_has_it_and_its_money_stays_in_the_sum(self):
        counted, records = COUNTED, self.root / NEWEST["records"]
        head, *rows = records.read_text(encoding="utf-8").splitlines(keepends=True)
        names = head.strip().split(",")
        at = next(n for n, row in enumerate(rows) if not row.split(",")[names.index("aside")] and counted["by_task"][row.split(",")[names.index("task")]]["runs"] == counted["each"])
        cells = rows[at].split(",")
        cells[names.index("aside")] = "limit"
        records.write_text(head + "".join([*rows[:at], ",".join(cells), *rows[at + 1:]]), encoding="utf-8")
        check(self.root)
        task = cells[names.index("task")]
        now = json.loads((self.root / "bench/headline.json").read_text(encoding="utf-8"))["counted"]
        self.assertEqual((now["runs"], now["aside"], now["spent"]), (counted["runs"] - 1, counted["aside"] + 1, counted["spent"]))
        solved = re.search(rf"^\| `{task}` \|.*$", (self.root / NEWEST["page"]).read_text(encoding="utf-8"), re.M)[0]
        self.assertEqual(re.findall(r"/(\d+)", solved), [str(counted["by_task"][task]["runs"] - 1)] * 3)
        self.assertRegex((self.root / "README.md").read_text(encoding="utf-8"), rf"{counted['each'] - 1} (?:or|to) \d runs each")

    def test_a_new_round_takes_the_links_the_charts_and_the_command_and_leaves_the_page_before_it_alone(self):
        """Also where both rounds are of one version."""
        page, folder = NEWEST["page"].replace(".md", "_NEXT.md"), Path(NEWEST["records"]).parent
        shutil.copytree(self.root / folder, self.root / "bench/next")
        shutil.copy(self.root / NEWEST["page"], self.root / page)
        self.change("tools/docs_pages.py", f'    ("{NEWEST["page"]}"', f'    ("{page}", "The next round", "What did it cost?", 3),\n    ("{NEWEST["page"]}"')
        self.change("bench/headline.json", f'"page": "{NEWEST["page"]}"', f'"page": "{page}"')
        self.change("bench/headline.json", f'"records": "{NEWEST["records"]}"', '"records": "bench/next/runs.csv"')
        self.times("bench/next/runs.csv", 2)
        self.change("docs/GUIDE.md", "\n### The routing pane\n", f"\nA task cost <!--f saved-->less<!--/f--> in [the round]({Path(NEWEST['page']).name}).\n\n### The routing pane\n")
        before = {path: path.read_bytes() for path in (self.root / "docs/assets").glob("bench-*.svg")}
        told = (self.root / NEWEST["page"]).read_text(encoding="utf-8").split("\n# ", 1)[1]
        done = check(self.root)
        self.assertIn(f"docs/GUIDE.md: a line has the newest round's figures and a link to {Path(NEWEST['page']).name}, the page of a round before it", done.stderr)
        self.assertIn("README.md: its command counts a round before the newest, so write python3 bench/next/recount.py", done.stderr)
        self.assertEqual(before, {path: path.read_bytes() for path in before})
        self.assertEqual(told, (self.root / NEWEST["page"]).read_text(encoding="utf-8").split("\n# ", 1)[1])
        self.assertEqual(len(list((self.root / "docs/assets").glob("bench-*_NEXT-*.svg"))), 8)
        for name in ("README.md", "docs/BENCHMARKS.md"):
            self.assertIn(Path(page).name, (self.root / name).read_text(encoding="utf-8"), name)
        for name in ("bench/README.md", page):
            self.assertIn("\npython3 bench/next/recount.py\n", (self.root / name).read_text(encoding="utf-8"), name)


if __name__ == "__main__":
    unittest.main()
