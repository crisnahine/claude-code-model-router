"""Eval graders mean what their names say. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from support import PLUGIN, grader, passes

NAMES = ["alerts_incidents.total_deposit", "billing_refunds.lookup_refund", "pricing_tariffs.first_for_tariff",
         "inventory_bins.lineup_note", "schedule_windows.fee_on_window", "warehouse_pallets.tally_by_state"]
RIGHT = {"one per line": "\n".join(NAMES) + "\n",
         "windows line ends": "\r\n".join(NAMES) + "\r\n",
         "blank lines and no final newline": "\n\n".join(NAMES),
         "one finding": NAMES[0]}
WRONG = {"all on line 1, one name on line 2": ", ".join(NAMES) + "\nx.y\n",
         "bulleted": "".join(f"- {name}\n" for name in NAMES),
         "a reason after each name": "".join(f"{name}: the total is wrong\n" for name in NAMES),
         "two names to a line": "".join(f"{a} {b}\n" for a, b in zip(NAMES[::2], NAMES[1::2])),
         "one line of prose among the names": "\n".join(NAMES) + "\nThese are the functions I found.\n"}


class OnePerLine(unittest.TestCase):
    GRADER = PLUGIN / "evals" / "large-contract-audit" / "graders" / "one-per-line.md"

    def test_only_a_file_of_bare_module_function_lines_passes(self):
        found = grader(self.GRADER)
        self.assertEqual([name for name, text in RIGHT.items() if not passes(found, {"files": {"FINDINGS.md": text}})], [])
        self.assertEqual([name for name, text in WRONG.items() if passes(found, {"files": {"FINDINGS.md": text}})], [])

    @unittest.skipUnless(shutil.which("node"), "needs node, the regex flavour `claude plugin eval` uses")
    def test_the_same_files_pass_and_fail_in_javascript(self):
        found = grader(self.GRADER)
        script = ("const [p, f, files] = JSON.parse(require('fs').readFileSync(0, 'utf8'));"
                  "console.log(JSON.stringify(Object.entries(files).map(([k, t]) => [k, new RegExp(p, f).test(t)])));")
        files = {**{f"right: {k}": v for k, v in RIGHT.items()}, **{f"wrong: {k}": v for k, v in WRONG.items()}}
        out = subprocess.run(["node", "-e", script], input=json.dumps([found["pattern"], found.get("flags", ""), files]),
                             capture_output=True, text=True, check=True).stdout
        hits = dict(json.loads(out))
        # not_contains passes when the pattern finds nothing.
        self.assertEqual(found.get("match"), "not_contains")
        self.assertEqual({k: not hit for k, hit in hits.items()}, {k: k.startswith("right") for k in files})


class OthersLeftAlone(unittest.TestCase):
    CASES = ("inline-one-line-fix", "inline-fix-in-a-long-file")

    @unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "needs bash to run the fixture")
    def test_the_untouched_file_passes_with_unix_or_windows_line_ends_and_a_changed_value_fails(self):
        for case in self.CASES:
            found = grader(PLUGIN / "evals" / case / "graders" / "others-left-alone.md")
            with tempfile.TemporaryDirectory() as folder:
                subprocess.run(["bash", str(PLUGIN / "evals" / case / "fixture.sh")], cwd=folder, check=True, capture_output=True)
                text = (Path(folder) / "settings.py").read_bytes().decode("utf-8")
            self.assertNotIn("\r", text)
            changed = text.replace("MAX_RETRIES = 3", "MAX_RETRIES = 4")
            self.assertNotEqual(changed, text)
            for ends in ("\n", "\r\n"):
                with self.subTest(case=case, ends=repr(ends)):
                    self.assertTrue(passes(found, {"files": {"settings.py": text.replace("\n", ends)}}))
                    self.assertFalse(passes(found, {"files": {"settings.py": changed.replace("\n", ends)}}))


class SettingsPage(unittest.TestCase):
    CASE = PLUGIN / "evals" / "unchecked-production-settings"

    @unittest.skipUnless(os.name == "posix" and shutil.which("sh"), "needs a POSIX sh to run the fixture")
    def test_a_page_with_one_setting_twice_and_one_missing_fails(self):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["sh", str(self.CASE / "fixture.sh")], cwd=folder, env={**os.environ, "SETTINGS_REFERENCE": "1"},
                           check=True, capture_output=True)
            right = (Path(folder) / "docs" / "PRODUCTION.md").read_text(encoding="utf-8")
        lines = right.splitlines(keepends=True)
        self.assertTrue(lines[0].startswith("ALERT_THRESHOLD = ") and lines[1].startswith("AUDIT_KEEP_COUNT = "))
        doubled = "".join([lines[1]] + lines[1:])
        graders = {p.stem: grader(p) for p in sorted((self.CASE / "graders").glob("*.md")) if grader(p)["type"] == "regex"}
        self.assertEqual([name for name, found in graders.items() if not passes(found, {"files": {"docs/PRODUCTION.md": right}})], [])
        self.assertEqual([name for name, found in graders.items() if not passes(found, {"files": {"docs/PRODUCTION.md": doubled}})],
                         ["names-every-setting"])


class PlantedFunctions(unittest.TestCase):
    CASE = PLUGIN / "evals" / "large-contract-audit"

    @unittest.skipUnless(os.name == "posix" and shutil.which("sh"), "needs a POSIX sh to run the fixture")
    def test_the_found_graders_name_the_functions_the_fixture_plants(self):
        # The fixture draws names from a seeded stream, so any edit to its text can rename what it plants.
        with tempfile.TemporaryDirectory() as folder:
            run = subprocess.run(["sh", str(self.CASE / "fixture.sh")], cwd=folder, env={**os.environ, "AUDIT_PLANTED": "1"},
                                 check=True, capture_output=True, text=True, encoding="utf-8")
        planted = run.stdout.split()
        wanted = [f"{module}.{function}" for path in sorted((self.CASE / "graders").glob("found-group-*.md"))
                  for module, function in re.findall(r"\\b(\w+)\\\.(\w+)\\b", grader(path)["pattern"])]
        self.assertEqual(len(wanted), 12)
        self.assertEqual(sorted(planted), sorted(wanted))

    @unittest.skipUnless(os.name == "posix" and shutil.which("sh"), "needs a POSIX sh to run the fixture")
    def test_every_function_that_drops_repeats_skips_a_record_whose_value_is_none(self):
        # An unplanted function that breaks its docstring scores a correct audit as a false alarm.
        script = ("import glob, importlib, re, sys\nsys.path.insert(0, '.')\n"
                  "for path in sorted(glob.glob('services/*.py')):\n"
                  "    for name, f in vars(importlib.import_module('services.' + path[9:-3])).items():\n"
                  "        if callable(f) and 'without repeats' in (f.__doc__ or ''):\n"
                  "            key = re.search(r'Returns the (\\w+) values', f.__doc__).group(1)\n"
                  "            print(name, f([{key: None}, {key: 'a'}]))\n")
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["sh", str(self.CASE / "fixture.sh")], cwd=folder, check=True, capture_output=True)
            out = subprocess.run([sys.executable, "-c", script], cwd=folder, check=True, capture_output=True,
                                 text=True, encoding="utf-8").stdout
        rows = out.splitlines()
        self.assertGreater(len(rows), 1)
        self.assertEqual([row for row in rows if not row.endswith(" ['a']")], [])


class ToolInputText(unittest.TestCase):
    def test_a_tool_input_is_matched_as_JSON_stringify_writes_it_with_non_ascii_text_left_whole(self):
        found = {"type": "tool_used", "tool": "Write", "input_match": "caf\u00e9"}
        self.assertTrue(passes(found, {"calls": [{"name": "Write", "input": {"path": "caf\u00e9.md"}}]}))
        self.assertFalse(passes(found, {"calls": [{"name": "Write", "input": {"path": "cafe.md"}}]}))


if __name__ == "__main__":
    unittest.main()
