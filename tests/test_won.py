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

RESULT = "**What was measured:** a build ([`abcdef12`](https://example.com)).\n\nWith session_routing at auto, Model Router won\nthis benchmark: it cost less.\n"


class Record(unittest.TestCase):
    def test_each_part_on_record_has_the_round_it_won_or_says_what_it_waits_for(self):
        parts = won.read()["parts"]
        self.assertGreater(len(parts), 5)
        for name, part in parts.items():
            with self.subTest(name):
                self.assertRegex(part["fingerprint"], r"^[0-9a-f]{16}$")
                if part["round"] == won.PENDING:
                    self.assertTrue(part["why"])
                else:
                    self.assertEqual(won.build_of(part["round"]), part["build"])

    def test_the_strategy_page_has_a_row_for_each_protected_part(self):
        page = (ROOT / "docs/STRATEGY.md").read_text(encoding="utf-8").split("\n## What may not change without a new won round\n", 1)[1].split("\n## ", 1)[0]
        rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in page.splitlines() if line.startswith("| ")][2:]
        self.assertEqual([row[0] for row in rows], [f"**{name[0].upper()}{name[1:]}**" for name in won.read()["parts"]])
        # Each file it names is there. The paths begin at the plugin's folder.
        named = [path for row in rows for path in re.findall(r"`([\w./-]+\.(?:ts|json))`", row[1])]
        self.assertGreaterEqual(len(named), len(rows))
        self.assertEqual([path for path in named if not (ROOT / won.PLUGIN / path).is_file()], [])

    def test_a_version_with_its_date_in_the_changelog_has_nothing_waiting(self):
        """docs/RELEASING.md turns `## Unreleased` into the version and its date first, so from there on this fails until all is there."""
        if "\n## Unreleased\n" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"):
            self.skipTest("the changelog has changes that aren't released")
        self.assertEqual(won.waiting(), [])


class Tool(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root, True)
        self.write("docs/BENCHMARK_1.0.0.md", RESULT)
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
        for page, said in (("", "is no result page"), ("docs/BENCHMARK_1.0.9.md", "is no result page"), ("docs/GUIDE.md", "is no result page"), ("BENCHMARK_1.0.0.md", "is no result page"),
                           ("docs/../docs/BENCHMARK_1.0.0.md", "is no result page"), ("docs/BENCHMARK_1.0.1.md", "wasn't won"), ("docs/BENCHMARK_1.0.2.md", "names no verdict"),
                           ("docs/BENCHMARK_1.0.3.md", "doesn't say which build ran")):
            with self.subTest(page):
                self.refuses(said, lambda: won.renew(page, self.root))
        with self.assertRaises(SystemExit), unittest.mock.patch("sys.stderr"):
            won.main(["--renew"])

    def test_a_round_counts_only_for_the_parts_that_its_build_had(self):
        self.then["sorting text"] = "a0"
        self.refuses("measured abcdef12, which differs from this build in: sorting text.", lambda: won.renew("docs/BENCHMARK_1.0.0.md", self.root))
        self.then["sorting text"] = "a1"
        won.renew("docs/BENCHMARK_1.0.0.md", self.root)
        self.assertEqual(won.read(self.root)["parts"], {name: {"fingerprint": print_, "round": "docs/BENCHMARK_1.0.0.md", "build": "abcdef12"} for name, print_ in self.now.items()})

    def test_only_a_part_that_changed_waits_and_it_says_for_what(self):
        self.refuses("Say what is tried", lambda: won.pend(" ", self.root))
        kept = won.read(self.root)["parts"]["who sorts"]
        self.assertIn("waiting for a round: sorting text.", won.pend("a new line", self.root))
        self.assertEqual(won.read(self.root)["parts"], {"sorting text": {"fingerprint": "a1", "round": "pending", "why": "a new line"}, "who sorts": kept})
        self.assertIn("No part changed", won.pend("once more", self.root))
        self.assertEqual(won.read(self.root)["parts"]["sorting text"]["why"], "a new line")

    def test_a_place_left_to_fill_is_found_in_every_page_and_a_mark_in_backticks_is_none(self):
        self.write("README.md", "One.\n\nTwo <!-- to fill: the round -->\n")
        self.write("docs/A.md", "Mark it as `<!-- to fill: x -->`.\n<!--to fill the\n  second -->\n<!-- another comment -->\n")
        self.write("site/index.html", "<p>\n<!-- TO FILL: the figure -->")
        self.assertEqual(won.places(self.root), [("README.md", 3, "the round"), ("docs/A.md", 2, "the second"), ("site/index.html", 2, "the figure")])

    def git(self, *args: str) -> None:
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *args], cwd=self.root, capture_output=True, check=True)

    def commit(self, version: str) -> None:
        self.write(won.MANIFEST, json.dumps({"version": version}))
        self.git("add", "-A")
        self.git("commit", "-q", "-m", version)

    def test_a_release_with_a_part_that_waits_or_a_place_to_fill_fails_and_a_branch_passes(self):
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


class Builds(unittest.TestCase):
    def test_a_build_that_is_not_in_the_repository_is_named(self):
        with self.assertRaises(SystemExit) as raised:
            won.measured("0" * 40)
        self.assertIn("isn't in this repository", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
