"""The figures of the newest benchmark round on the pages: each comes from its records, and none is typed by hand."""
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
NEWEST, SAID = BOOK["hand"]["round"], BOOK["said"]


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
            self.assertRegex(svg.getAttribute("aria-label"), r"\d+% less", path.name)
            self.assertNotRegex(path.read_text(encoding="utf-8"), r"<script|https?://(?!www\.w3\.org/2000/svg)", path.name)
            if "-saving-" in path.name:  # it is the one that gets passed on alone, and the rule allows no saving without its setting
                self.assertIn(f">Model Router with session_routing at {NEWEST['setting']}</text>", path.read_text(encoding="utf-8"))

    def test_the_table_of_all_rounds_has_each_round_that_has_a_page(self):
        table = "\n".join(line for line in (ROOT / "docs/BENCHMARKS.md").read_text(encoding="utf-8").splitlines() if line.startswith("| ["))
        self.assertEqual([page.name for page in (ROOT / "docs").glob("BENCHMARK_*.md") if f"]({page.name})" not in table], [])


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

    def test_a_line_that_starts_with_a_mark_is_refused(self):
        self.change("README.md", "These ten together cost <!--f requests_saved-->", "<!--f requests_saved-->")
        self.assertIn("a line starts with a mark", check(self.root, "--check").stderr)

    def double(self, path: str) -> None:
        """Makes each run with the plugin cost twice as much."""
        rows = (self.root / path).read_text(encoding="utf-8").splitlines(keepends=True)
        names = rows[0].strip().split(",")
        side, usd = names.index("side"), names.index("usd")
        dearer = []
        for row in rows[1:]:
            cells = row.split(",")
            if cells[side].startswith("plugin"):
                cells[usd] = f"{2 * float(cells[usd]):.6f}"
            dearer.append(",".join(cells))
        (self.root / path).write_text(rows[0] + "".join(dearer), encoding="utf-8")

    def test_new_records_of_the_round_on_fable_are_seen_on_every_page_that_quotes_it(self):
        self.double("bench/fable/runs.csv")
        told = check(self.root, "--check").stderr
        for page in ("README.md", "docs/FAQ.md", "docs/STRATEGY.md", "plugins/model-router/README.md", "site/index.html", "site/llms.txt"):
            self.assertIn(f"\n{page}: out of date", told)
        self.assertIn("no longer true, so rewrite it on the pages and in claims(): In a Fable session work with agents cost less with Model Router", told)

    def test_new_records_renew_every_page_and_say_which_sentence_is_no_longer_true(self):
        self.double(NEWEST["records"])
        self.assertIn("README.md: out of date", check(self.root, "--check").stderr)
        done = check(self.root)
        self.assertEqual(done.returncode, 1)
        self.assertIn("no longer true, so rewrite it on the pages and in claims(): Model Router won against Opus alone", done.stderr)
        saved = json.loads((self.root / "bench/headline.json").read_text(encoding="utf-8"))["said"]["saved"]
        self.assertRegex(saved, r"^\d+% more$")
        for page in ("README.md", "docs/BENCHMARKS.md", NEWEST["page"], "docs/FAQ.md", "docs/GUIDE.md", "plugins/model-router/README.md", "bench/README.md", "site/index.html", "site/llms.txt", "CHANGELOG.md"):
            text = (self.root / page).read_text(encoding="utf-8")
            self.assertIn(saved, re.sub(r"<!--.*?-->", "", text), page)
            self.assertNotIn(SAID["saved"], text, page)

    def test_what_ran_is_said_in_one_place_and_every_page_takes_it_from_there(self):
        now = "What ran sorted prompts as this version does."
        self.change("bench/headline.json", NEWEST["ran"], now)
        done = check(self.root)
        self.assertIn("in claims(): What ran left all reviews on Opus", done.stderr)  # by the records it did
        for page in ("README.md", "docs/BENCHMARKS.md", "docs/FAQ.md", "docs/GUIDE.md", "plugins/model-router/README.md", "bench/README.md", "site/index.html", "site/llms.txt", "CHANGELOG.md"):
            text = re.sub(r"<!--.*?-->", "", (self.root / page).read_text(encoding="utf-8"))
            self.assertNotIn("left all reviews on Opus", text, page)
            self.assertIn(now, text, page)

    def test_a_round_that_solves_no_fewer_runs_than_opus_alone_has_what_won_means_written_anew(self):
        self.assertEqual(SAID["fewer"], f"{int(SAID['solved_opus']) - int(SAID['solved'].split()[0])} runs")
        path = self.root / NEWEST["records"]
        head, *rows = path.read_text(encoding="utf-8").splitlines(keepends=True)
        side, solved = (head.strip().split(",").index(name) for name in ("side", "solved"))
        path.write_text(head + "".join(",".join(["1" if n == solved and cells[side] == "plugin" else cell for n, cell in enumerate(cells)]) for cells in (row.split(",") for row in rows)), encoding="utf-8")
        self.assertIn("in claims(): Model Router solved fewer runs than Opus alone", check(self.root).stderr)

    def test_the_setting_that_ran_stands_beside_the_saving_on_every_page_and_is_the_one_in_the_rule(self):
        """The rule allows no saving without it, and `on` can be either of two."""
        self.change("bench/headline.json", '"setting": "auto"', '"setting": "always"')
        done = check(self.root)
        self.assertIn("in claims(): The setting that ran is the one that the round's rule names", done.stderr)
        for page in ("README.md", "docs/BENCHMARKS.md", "docs/FAQ.md", "docs/STRATEGY.md", "plugins/model-router/README.md", "bench/README.md", "CHANGELOG.md"):
            self.assertRegex(re.sub(r"<!--.*?-->", "", (self.root / page).read_text(encoding="utf-8")), r"(?i)(session_routing`(\]\([^)]*\))?|the option) at `always`", page)
        self.assertRegex((self.root / "site/index.html").read_text(encoding="utf-8"), r"<code>session_routing</code> at <!--f setting--><code>always</code><!--/f-->")
        self.assertIn("with session_routing at always won", (self.root / "site/llms.txt").read_text(encoding="utf-8"))

    def test_a_block_that_lacks_a_run_is_left_out_as_the_rule_has_it_and_its_money_stays_in_the_sum(self):
        counted, records = BOOK["counted"], self.root / NEWEST["records"]
        head, first, *rest = records.read_text(encoding="utf-8").splitlines(keepends=True)
        names, cells = head.strip().split(","), first.split(",")
        cells[names.index("aside")] = "limit"
        records.write_text(head + ",".join(cells) + "".join(rest), encoding="utf-8")
        done, task = check(self.root), cells[names.index("task")]
        now = json.loads((self.root / "bench/headline.json").read_text(encoding="utf-8"))["counted"]
        self.assertEqual((now["runs"], now["aside"], now["spent"]), (counted["runs"] - 1, counted["aside"] + 1, counted["spent"]))
        solved = re.search(rf"^\| `{task}` \|.*$", (self.root / NEWEST["page"]).read_text(encoding="utf-8"), re.M)[0]
        self.assertEqual(re.findall(r"/(\d+)", solved), [str(counted["by_task"][task]["runs"] - 1)] * 3)
        self.assertIn("in claims(): Every task ran equally often", done.stderr)

    def test_a_new_round_takes_the_links_the_charts_and_the_command_and_leaves_the_page_before_it_alone(self):
        """Also where both rounds are of one version."""
        page, folder = NEWEST["page"].replace(".md", "_NEXT.md"), Path(NEWEST["records"]).parent
        shutil.copytree(self.root / folder, self.root / "bench/next")
        shutil.copy(self.root / NEWEST["page"], self.root / page)
        self.change("tools/docs_pages.py", f'    ("{NEWEST["page"]}"', f'    ("{page}", "The next round", "What did it cost?", 3),\n    ("{NEWEST["page"]}"')
        self.change("bench/headline.json", f'"page": "{NEWEST["page"]}"', f'"page": "{page}"')
        self.change("bench/headline.json", f'"records": "{NEWEST["records"]}"', '"records": "bench/next/runs.csv"')
        self.double("bench/next/runs.csv")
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
