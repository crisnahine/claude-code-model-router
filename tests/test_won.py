"""The record of what won the benchmark (bench/won.json) and the tool that keeps it. That each protected part still is what the record has, tests/mod/won.test.ts
checks. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

from support import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import won  # noqa: E402

RESULT = "**What was measured:** a build ([`abcdef12`](https://example.com)).\n**What this round judged:** session\nrouting.\n\nWith session_routing at auto, Model Router won\nthis benchmark: it cost less.\n\nThe records are in [`bench/second/`](../bench/second).\n"


class Record(unittest.TestCase):
    def test_each_part_on_record_has_the_round_it_won_or_says_what_it_waits_for(self):
        parts = won.read()["parts"]
        self.assertGreater(len(parts), 5)
        for name, part in parts.items():
            with self.subTest(name):
                self.assertRegex(part["fingerprint"], r"^[0-9a-f]{16}$")
                if part["round"] in (won.PENDING, won.DECIDED):
                    self.assertTrue(part["why"])
                    self.assertIn(name, parts if part["round"] == won.PENDING else [won.DEFAULTS])
                else:
                    self.assertEqual(won.build_of(part["round"]), part["build"])
                    self.assertTrue(won.judged(part["round"], name))

    def test_the_pages_tell_the_round_that_the_sorting_on_record_won(self):
        """They name no version of the plugin, so this and the release check below keep a later design off an earlier one's figures. That round can't judge the guide."""
        told = json.loads((ROOT / "bench/headline.json").read_text(encoding="utf-8"))["hand"]["round"]
        won_in = {part["round"] for name, part in won.read()["parts"].items() if not name.startswith("guide ")}
        if won.LOST in " ".join((ROOT / told["page"]).read_text(encoding="utf-8").split()):
            return  # a round that wasn't won is told as that, and what won before it stays on record
        self.assertLessEqual(won_in - {won.PENDING, won.DECIDED}, {told["page"]})
        if won.PENDING not in won_in:
            self.assertNotIn("an earlier version of the plugin", told["ran"], "bench/README.md says what `ran` in bench/headline.json has to be then")

    def test_the_strategy_page_has_a_row_for_each_protected_part(self):
        page = (ROOT / "docs/STRATEGY.md").read_text(encoding="utf-8").split("\n## What may not change without a new won round\n", 1)[1].split("\n## ", 1)[0]
        rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in page.splitlines() if line.startswith("| ")][2:]
        self.assertEqual([row[0] for row in rows], [f"**{name[0].upper()}{name[1:]}**" for name in won.read()["parts"]])
        # Each file it names is there. The paths begin at the plugin's folder.
        named = [path for row in rows for path in re.findall(r"`([\w./-]+\.(?:ts|json))`", row[1])]
        self.assertGreaterEqual(len(named), len(rows))
        self.assertEqual([path for path in named if not (ROOT / won.PLUGIN / path).is_file()], [])

    def test_the_testing_page_says_at_which_commit_ci_ran(self):
        """The release check compares the plugin with that one."""
        self.assertRegex((ROOT / won.TESTING).read_text(encoding="utf-8"), won.RAN_AT)

    def test_a_version_with_its_date_in_the_changelog_has_nothing_waiting(self):
        """docs/RELEASING.md turns `## Unreleased` into the version and its date first, so from there on this fails until all is there."""
        if "\n## Unreleased\n" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"):
            self.skipTest("the changelog has changes that aren't released")
        self.assertEqual(won.waiting(), [])


class Broken(unittest.TestCase):
    def test_a_broken_record_or_no_node_stops_with_one_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "bench").mkdir()
            for text in ("{", "[]"):
                (Path(tmp) / won.RECORD).write_text(text, encoding="utf-8")
                with self.subTest(text=text), self.assertRaisesRegex(SystemExit, "bench/won.json"):
                    won.read(Path(tmp))
            with unittest.mock.patch.dict("os.environ", {"PATH": tmp}), self.assertRaisesRegex(SystemExit, "no node on PATH"):
                won.fingerprints()


class Tool(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.write("docs/BENCHMARK_1.0.0.md", RESULT)
        for name, commit in (("first", "1234567"), ("second", f"abcdef12{'0' * 32}")):
            self.write(f"bench/{name}/FROZEN.json", json.dumps({"commit": commit}))
        self.now = {"sorting text": "a1", "who sorts": "b1"}
        self.then = dict(self.now)
        self.put({"sorting text": {"fingerprint": "a0", "round": "docs/BENCHMARK_0.9.0.md", "build": "1234567"}, "who sorts": {"fingerprint": "b1", "round": "docs/BENCHMARK_0.9.0.md", "build": "1234567"}})
        for name, answer in (("fingerprints", lambda root: self.now), ("measured", lambda build, root: self.then)):
            patch = unittest.mock.patch.object(won, name, answer)
            patch.start()
            self.addCleanup(patch.stop)

    def write(self, path: str, text: str) -> None:
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text, encoding="utf-8")

    def put(self, parts: dict) -> None:
        self.write(won.RECORD, json.dumps({"$comment": "x", "parts": parts}))

    def refuses(self, said: str, call) -> None:
        before = won.read(self.root)
        with self.assertRaises(SystemExit) as raised:
            call()
        self.assertIn(said, str(raised.exception))
        self.assertEqual(won.read(self.root), before)

    def test_the_record_is_renewed_only_with_the_page_of_a_round_that_was_won(self):
        self.write("docs/GUIDE.md", RESULT)
        self.write("BENCHMARK_1.0.0.md", RESULT)
        self.write("docs/BENCHMARK_1.0.1.md", RESULT.replace("won\nthis", "didn't win\nthis"))
        self.write("docs/BENCHMARK_1.0.2.md", "**What was measured:** `abcdef12`. It went well.\n")
        self.write("docs/BENCHMARK_1.0.3.md", RESULT.replace("`abcdef12`", "the last one"))
        self.write("docs/BENCHMARK_1.0.4.md", RESULT.replace("`abcdef12`", "`abcdef13`"))
        self.write("docs/BENCHMARK_1.0.5.md", RESULT.replace("session\nrouting.", "all of it."))
        self.write("docs/BENCHMARK_1.0.7.md", RESULT.replace("abcdef12", "1234567"))
        self.write("docs/BENCHMARK_1.0.6.md", f"{RESULT}**What this round judged:** the guide for agents.\n")
        for page, said in (("", "is no result page"), ("docs/BENCHMARK_1.0.9.md", "is no result page"), ("docs/GUIDE.md", "is no result page"), ("BENCHMARK_1.0.0.md", "is no result page"),
                           ("docs/../docs/BENCHMARK_1.0.0.md", "is no result page"), ("docs/BENCHMARK_1.0.1.md", "wasn't won"), ("docs/BENCHMARK_1.0.2.md", "names no verdict"),
                           ("docs/BENCHMARK_1.0.3.md", "doesn't say which build ran"), ("docs/BENCHMARK_1.0.4.md", "names abcdef13, and no round froze that build"),
                           ("docs/BENCHMARK_1.0.5.md", "doesn't say what the round judged"), ("docs/BENCHMARK_1.0.6.md", "doesn't say what the round judged"),
                           ("docs/BENCHMARK_1.0.7.md", "names 1234567, and no round froze that build")):  # another round did, whose folder it doesn't link
            with self.subTest(page):
                self.refuses(said, lambda: won.renew(page, self.root))
        with self.assertRaises(SystemExit), unittest.mock.patch("sys.stderr"):
            won.main(["--renew"])
        self.write("docs/BENCHMARK_1.0.4.md", RESULT.replace("abcdef12", f"1234567{'0' * 33}").replace("bench/second", "bench/first"))
        self.assertEqual(won.build_of("docs/BENCHMARK_1.0.4.md", self.root), f"1234567{'0' * 33}", "the whole hash of the same commit")

    def test_a_round_counts_only_for_what_its_page_says_it_judged_and_by_its_own_build(self):
        """A round of single requests starts no agent, so it says nothing about the guide, and one of work with agents says nothing about the sorting."""
        single, agents = "docs/BENCHMARK_1.0.0.md", "docs/BENCHMARK_AGENTS.md"
        waits = {name: {"fingerprint": print_, "round": "pending", "why": "x"} for name, print_ in (("sorting text", "a1"), ("who sorts", "b1"), ("guide text", "c1"), ("guide place", "d1"))}
        self.now = {name: part["fingerprint"] for name, part in waits.items()}
        self.write(agents, RESULT.replace("abcdef12", "1234567").replace("bench/second", "bench/first").replace("session\nrouting", "the guide for agents"))
        builds = {"abcdef12": self.now, "1234567": {**self.now, "sorting text": "a0"}}
        by = {page: {name: {"fingerprint": self.now[name], "round": page, "build": build} for name in names}
              for page, build, names in ((single, "abcdef12", ("sorting text", "who sorts")), (agents, "1234567", ("guide text", "guide place")))}
        self.git("init", "-q", "-b", "main")
        self.commit("1.0.0")
        with unittest.mock.patch.object(won, "measured", lambda build, root: builds[build]):
            for page, other in ((single, agents), (agents, single)):
                self.put(waits)
                said = won.renew(page, self.root)
                self.assertIn(f"on record as what won in {page}: {', '.join(by[page])}.", said)
                self.assertIn(f"these stay as they stand: {', '.join(by[other])}.", said)
                self.assertNotIn("differs", said, "nothing is said of what it didn't judge")
                self.assertEqual(won.read(self.root)["parts"], {**waits, **by[page]})
            won.renew(single, self.root)
            self.assertEqual(won.read(self.root)["parts"], {**by[single], **by[agents]})
            self.commit("1.0.1")
            self.assertIn("can go out", won.release("HEAD~1", self.root))
            for name, page, build in (("guide place", single, "abcdef12"), ("who sorts", agents, "1234567")):
                self.put({**by[single], **by[agents], name: {"fingerprint": self.now[name], "round": page, "build": build}})
                self.refuses(f'{page} didn\'t judge "{name}"', lambda: won.release("HEAD~1", self.root))

    def test_a_round_counts_only_for_the_parts_that_its_build_had(self):
        before = won.read(self.root)["parts"]
        self.then = {"sorting text": "a0", "who sorts": "b0"}
        self.refuses("measured abcdef12, which differs from this build in: sorting text, who sorts.", lambda: won.renew("docs/BENCHMARK_1.0.0.md", self.root))
        self.then["who sorts"] = "b1"
        self.assertIn("differs from this build in: sorting text. ", won.renew("docs/BENCHMARK_1.0.0.md", self.root))
        won_ = {name: {"fingerprint": print_, "round": "docs/BENCHMARK_1.0.0.md", "build": "abcdef12"} for name, print_ in self.now.items()}
        self.assertEqual(won.read(self.root)["parts"], {**won_, "sorting text": before["sorting text"]})
        self.then["sorting text"] = "a1"
        self.assertNotIn("differs", won.renew("docs/BENCHMARK_1.0.0.md", self.root))
        self.assertEqual(won.read(self.root)["parts"], won_)

    def test_a_part_that_was_changed_back_gets_its_won_round_back(self):
        self.now["who sorts"] = "b2"
        won.pend("a longer wait", self.root)
        self.now["who sorts"] = "b1"
        won.renew("docs/BENCHMARK_1.0.0.md", self.root)
        self.assertEqual(won.read(self.root)["parts"]["who sorts"]["round"], "docs/BENCHMARK_1.0.0.md")

    def test_only_a_part_that_changed_waits_and_it_says_for_what(self):
        self.refuses("Say what is tried", lambda: won.pend(" ", self.root))
        kept = won.read(self.root)["parts"]["who sorts"]
        self.assertIn("waiting for a round: sorting text.", won.pend("a new line", self.root))
        self.assertEqual(won.read(self.root)["parts"], {"sorting text": {"fingerprint": "a1", "round": "pending", "why": "a new line"}, "who sorts": kept})
        self.assertIn("No part changed", won.pend("once more", self.root))
        self.assertEqual(won.read(self.root)["parts"]["sorting text"]["why"], "a new line")
        # It still waits for the change before this one too.
        self.now["sorting text"] = "a2"
        won.pend("a shorter list", self.root)
        self.now["sorting text"] = "a3"
        won.pend("a shorter list", self.root)
        self.assertEqual(won.read(self.root)["parts"]["sorting text"], {"fingerprint": "a3", "round": "pending", "why": "a new line; a shorter list"})

    def test_the_maintainer_can_decide_the_option_defaults_without_a_round_and_nothing_else(self):
        self.now["option defaults"] = self.then["option defaults"] = "c1"
        self.git("init", "-q", "-b", "main")
        won.renew("docs/BENCHMARK_1.0.0.md", self.root)
        self.commit("1.0.0")
        self.assertIn("as on record", won.decide("why", self.root))
        self.now.update({"option defaults": "c2"})
        self.refuses("Say who decided", lambda: won.decide(" ", self.root))
        self.commit("1.0.1")
        self.refuses('"option defaults" isn\'t what is on record', lambda: won.release("HEAD~1", self.root))
        self.assertIn("decided, and not as won", won.decide("the owner wants it on", self.root))
        self.assertEqual(won.read(self.root)["parts"]["option defaults"], {"fingerprint": "c2", "round": "decided", "why": "the owner wants it on"})
        self.assertIn("which no round judged (the owner wants it on)", won.release("HEAD~1", self.root))
        self.assertIn("decided: the owner wants it on", won.state(self.root))
        # Another part that changed is still held up, also where somebody writes it into the record as decided.
        self.now["sorting text"] = "a2"
        self.assertIn("as on record", won.decide("this too", self.root))
        self.refuses('"sorting text" isn\'t what is on record', lambda: won.release("HEAD~1", self.root))
        self.put({**won.read(self.root)["parts"], "sorting text": {"fingerprint": "a2", "round": "decided", "why": "x"}})
        self.refuses('"sorting text" can\'t go out by a decision', lambda: won.release("HEAD~1", self.root))

    def test_a_part_that_is_no_longer_played_stays_on_record(self):
        """So it can't go unseen: tests/mod/won.test.ts fails while the record names another part than won.ts."""
        del self.now["who sorts"]
        won.pend("x", self.root)
        self.assertIn("who sorts", won.read(self.root)["parts"])
        won.renew("docs/BENCHMARK_1.0.0.md", self.root)
        self.assertIn("who sorts", won.read(self.root)["parts"])

    def test_a_place_left_to_fill_is_found_in_every_page_and_a_mark_in_backticks_is_none(self):
        self.write("README.md", "One.\n\nTwo `a` <!-- to fill: the round of `b` --> `c`\n")
        self.write("docs/A.md", "Mark it as `<!-- to fill: x -->`.\n<!--to fill the\n  second -->\n<!-- another comment -->\n")
        self.write("site/index.html", "<p>\n<!-- TO FILL: the figure -->")
        for page in (".github/A.md", "bench/round/RULES.md", "docs/more/A.md", "site/more/a.html"):
            self.write(page, "<!-- to fill: x -->")
        self.assertEqual(won.places(self.root), [(".github/A.md", 1, "x"), ("README.md", 3, "the round of `b`"), ("bench/round/RULES.md", 1, "x"), ("docs/A.md", 2, "the second"),
                                                 ("docs/more/A.md", 1, "x"), ("site/index.html", 2, "the figure"), ("site/more/a.html", 1, "x")])

    def git(self, *args: str) -> None:
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args], cwd=self.root, capture_output=True, check=True)

    def commit(self, version: str) -> None:
        self.write(won.MANIFEST, json.dumps({"version": version}))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", version)

    def test_a_release_with_a_part_that_waits_or_a_place_to_fill_fails_and_a_branch_passes(self):
        self.write("docs/BENCHMARK_0.9.0.md", RESULT.replace("abcdef12", "1234567").replace("bench/second", "bench/first"))
        self.git("init", "-q", "-b", "main")
        self.commit("1.0.0")
        self.git("checkout", "-q", "-b", "next")
        won.pend("a new line", self.root)
        self.write("docs/STRATEGY.md", "<!-- to fill: the result -->\n")
        self.commit("1.0.0")
        self.assertEqual(won.release("main", self.root), "No release: the version is still 1.0.0.")
        self.commit("1.0.1")
        waits, place = '"sorting text" waits for a won round: a new line', "docs/STRATEGY.md,line=1::a place is left to fill: the result"
        self.refuses(waits, lambda: won.release("main", self.root))
        self.refuses(place, lambda: won.release("main", self.root))
        won.renew("docs/BENCHMARK_1.0.0.md", self.root)
        self.assertEqual(len(won.waiting(self.root)), 1)
        self.refuses(place, lambda: won.release("main", self.root))
        self.write("docs/STRATEGY.md", "The result.\n")
        self.assertIn("Version 1.0.1 can go out", won.release("main", self.root))
        self.refuses("nosuch has no ", lambda: won.release("nosuch", self.root))

    def test_a_release_goes_by_what_the_plugin_and_the_build_of_the_round_do_and_not_by_the_record_alone(self):
        self.git("init", "-q", "-b", "main")
        self.commit("1.0.0")
        won.renew("docs/BENCHMARK_1.0.0.md", self.root)
        self.commit("1.0.1")
        self.assertIn("Version 1.0.1 can go out", won.release("HEAD~1", self.root))
        # Somebody changed the text, and then the record by hand.
        self.now["sorting text"] = "a2"
        self.refuses('"sorting text" isn\'t what is on record', lambda: won.release("HEAD~1", self.root))
        parts = won.read(self.root)["parts"]
        self.put({**parts, "sorting text": {**parts["sorting text"], "fingerprint": "a2"}})
        self.refuses('"sorting text" isn\'t what docs/BENCHMARK_1.0.0.md measured', lambda: won.release("HEAD~1", self.root))
        self.put({**parts, "sorting text": {"fingerprint": "a2", "round": "docs/BENCHMARK_1.0.0.md", "build": "7654321"}})
        self.refuses('"sorting text" isn\'t what docs/BENCHMARK_1.0.0.md measured', lambda: won.release("HEAD~1", self.root))
        self.put({"who sorts": parts["who sorts"]})
        self.refuses('"sorting text" isn\'t what is on record', lambda: won.release("HEAD~1", self.root))

    def test_a_record_changed_by_hand_fails_also_where_no_release_goes_out(self):
        """Later releases go by what `main` has on record."""
        self.git("init", "-q", "-b", "main")
        won.renew("docs/BENCHMARK_1.0.0.md", self.root)
        self.commit("1.0.0")
        self.now["sorting text"] = "a2"
        parts = won.read(self.root)["parts"]
        self.put({**parts, "sorting text": {**parts["sorting text"], "fingerprint": "a2"}})
        self.commit("1.0.0")
        self.refuses('"sorting text" isn\'t what docs/BENCHMARK_1.0.0.md measured', lambda: won.release("HEAD~1", self.root))

    def test_a_later_release_that_leaves_the_record_alone_does_not_play_the_old_build_again(self):
        """Its code may not run any more in the sessions that the tests play by then."""
        self.git("init", "-q", "-b", "main")
        won.renew("docs/BENCHMARK_1.0.0.md", self.root)
        self.commit("1.0.0")
        self.commit("1.0.1")
        self.then = {}
        self.assertIn("Version 1.0.1 can go out", won.release("HEAD~1", self.root))
        self.now["sorting text"] = "a2"
        self.refuses('"sorting text" isn\'t what is on record', lambda: won.release("HEAD~1", self.root))

    def test_a_release_whose_changelog_still_has_unreleased_changes_fails(self):
        self.git("init", "-q", "-b", "main")
        self.commit("1.0.0")
        won.renew("docs/BENCHMARK_1.0.0.md", self.root)
        self.write("CHANGELOG.md", "# Changelog\n\n## Unreleased\n\n- A line.\n\n## 1.0.1 - 2027-01-01\n")
        self.commit("1.0.1")
        self.refuses("CHANGELOG.md still has `## Unreleased`", lambda: won.release("HEAD~1", self.root))
        self.write("CHANGELOG.md", "# Changelog\n\n## 1.0.1 - 2027-01-01\n\n- A line.\n")
        self.assertIn("can go out", won.release("HEAD~1", self.root))

    def test_a_release_whose_latest_results_are_of_another_plugin_fails(self):
        self.git("init", "-q", "-b", "main")
        self.commit("1.0.0")
        won.renew("docs/BENCHMARK_1.0.0.md", self.root)
        self.commit("1.0.1")
        self.git("tag", "abcdef1")
        self.write("docs/TESTING.md", "Those of 1.0.1. CI ran at `abcdef1`.\n")
        self.write(f"{won.PLUGIN}/README.md", "Other words.\n")
        self.commit("1.0.1")
        self.assertIn("can go out", won.release("HEAD~2", self.root))
        self.write(f"{won.PLUGIN}/hooks/a.ts", "x\n")
        self.commit("1.0.1")
        self.refuses("the latest results are of abcdef1, and the plugin has changed since", lambda: won.release("HEAD~3", self.root))
        for text, said in (("Those of 1.0.1.\n", "doesn't say at which commit CI ran"), ("CI ran at `1234567`.\n", "1234567, where CI ran, isn't in this repository")):
            self.write("docs/TESTING.md", text)
            self.refuses(said, lambda: won.release("HEAD~3", self.root))


class Builds(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node") and shutil.which("git"), "needs Node.js and git")
    def test_the_build_that_was_measured_is_played_and_not_the_plugin_as_it_is_now(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            part, script = root / won.PLUGIN / "a.txt", root / "tests/mod/won.ts"
            for path in (part, script):
                path.parent.mkdir(parents=True)
            part.write_text("then", encoding="utf-8")
            script.write_text("the sessions of then", encoding="utf-8")
            for args in (["init", "-q"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", "commit", "-q", "-m", "x"]):
                subprocess.run(["git", *args], cwd=root, capture_output=True, check=True)
            part.write_text("now", encoding="utf-8")
            script.write_text(f"import {{ readFileSync }} from 'node:fs'\nconsole.log(JSON.stringify({{ part: readFileSync(new URL('../../{won.PLUGIN}/a.txt', import.meta.url), 'utf8') }}))\n", encoding="utf-8")
            self.assertEqual((won.fingerprints(root), won.measured("HEAD", root)), ({"part": "now"}, {"part": "then"}))

    def test_a_build_that_is_not_in_the_repository_is_named(self):
        with self.assertRaises(SystemExit) as raised:
            won.measured("0" * 40)
        self.assertIn("isn't in this repository", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
