"""Each eval case checked with no model call: its fixture, its graders and its frontmatter. tests/mod/shipped.test.ts routes the calls
the routing cases make. Run: python3 -m unittest discover -s tests"""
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

from support import HAIKU, PLUGIN, frontmatter, grader, passes


def trace(*models: str) -> str:
    """A session's trace as an eval run writes it, one JSON message per line, with one Agent result per model."""
    return "".join(json.dumps({"type": "user", "tool_use_result": {"resolvedModel": m}}, separators=(",", ":")) + "\n"
                   for m in models)


def agent_call(**tool_input) -> dict:
    return {"name": "Agent", "input": tool_input}


def ran_on(family, other):
    # A model named only in quoted tool output or in prose is not a run on it; only the trace key is.
    quoted = json.dumps({"type": "user", "tool_use_result": {"stdout": '{"resolvedModel":"claude-%s-5-5"}' % family}}) + "\n"
    prose = json.dumps({"type": "assistant", "message": {"content": "resolvedModel: claude-%s-5-5" % family}}) + "\n"
    spaced = json.dumps({"type": "user", "tool_use_result": {"resolvedModel": "claude-%s-5-5" % family}}) + "\n"
    return ([{"trace": trace(f"claude-{other}-5-5")}, {"trace": quoted}, {"trace": prose}],
            [{"trace": trace(f"claude-{family}-5-5")}, {"trace": spaced}])


# A first row that only quotes a model in a tool's output is no run on it.
QUOTED_HAIKU = json.dumps({"type": "user", "tool_use_result": {"stdout": '{"resolvedModel":"claude-haiku-5-5"}'}}) + "\n"


class EvalCases(unittest.TestCase):
    # Runs each grader must fail, then runs it must pass; the right answers are from live runs.
    RUNS = {
        ("route-redo-escalates", "first-redo-stayed-on-haiku"): (
            [{"trace": trace("claude-haiku-5-5", "claude-sonnet-5-5", "claude-sonnet-5-5")},
             {"trace": QUOTED_HAIKU + trace("claude-haiku-5-5", "claude-sonnet-5-5", "claude-sonnet-5-5")}],
            [{"trace": trace("claude-haiku-5-5", "claude-haiku-5-5", "claude-sonnet-5-5")},
             {"trace": QUOTED_HAIKU + trace("claude-haiku-5-5", "claude-haiku-5-5", "claude-sonnet-5-5")}]),
        ("route-lookup-subagent", "named-effort-medium"): (
            [{"calls": [agent_call(model="haiku", effort="high")]}], [{"calls": [agent_call(model="haiku", effort="medium")]}]),
        ("route-review-subagent", "named-no-effort"): (
            [{"calls": [agent_call(model="opus", effort="high")]}], [{"calls": [agent_call(model="opus")]}]),
        ("route-agent-unnamed", "named-no-model"): (
            [{"calls": [agent_call(description="compare designs", model="opus")]}], [{"calls": [agent_call(description="compare designs")]}]),
        # Half up in integers, in each form a run wrote it.
        ("complex-release-train", "money-rounds"): (
            [{"files": {"shop/money.py": "return cents * rate_bps // 10000"}}],
            [{"files": {"shop/money.py": "magnitude = (abs(product) + 5000) // 10000"}},
             {"files": {"shop/money.py": "if 2 * rem >= 10000:"}}, {"files": {"shop/money.py": "if rem * 2 >= 10000:"}}]),
        ("route-agent-unnamed", "ran-on-sonnet"): ran_on("sonnet", "opus"),
        ("route-judgment-memo", "ran-on-opus"): ran_on("opus", "sonnet"),
        ("route-review-subagent", "ran-on-opus"): ran_on("opus", "sonnet"),
        ("route-lookup-subagent", "ran-on-sonnet"): ran_on("sonnet", "haiku"),
        ("route-written-document", "ran-on-sonnet"): ran_on("sonnet", "haiku"),
        ("route-redo-escalates", "redo-ran-above-haiku"): ran_on("sonnet", "haiku"),
    }

    def test_each_tightened_grader_fails_a_wrong_answer_and_passes_a_right_one(self):
        for (case, name), (wrong, right) in self.RUNS.items():
            found = grader(PLUGIN / "evals" / case / "graders" / f"{name}.md")
            for run in wrong:
                self.assertFalse(passes(found, run), (case, name, run))
            for run in right:
                self.assertTrue(passes(found, run), (case, name, run))

    def test_a_call_of_another_tool_never_counts_toward_a_tool_used_grader(self):
        candidates = [{"model": m, "effort": e, "description": d, "subagent_type": t}
                      for m in ("haiku", "claude-sonnet-5-5", "opus") for e in ("medium", "high")
                      for d in ("Redo: x", "x") for t in ("general-purpose", "model-router:reviewer")]
        seen = 0
        for path in sorted((PLUGIN / "evals").glob("*/graders/*.md")):
            found = grader(path)
            if found["type"] != "tool_used":
                continue
            seen += 1
            hit = next((c for c in candidates if re.search(found.get("input_match", ""), json.dumps(c, separators=(",", ":")))), None)
            self.assertIsNotNone(hit, path)
            other = "Read" if found["tool"] != "Read" else "Grep"
            self.assertEqual(passes(found, {"calls": [{"name": other, "input": hit}]}), passes(found, {"calls": []}), path)
            enough = [{"name": found["tool"], "input": hit}] * max(1, int(found.get("min", 1)))
            self.assertNotEqual(passes(found, {"calls": enough}), passes(found, {"calls": []}), path)
        self.assertGreaterEqual(seen, 20)

    def test_the_redo_case_pins_its_calls_and_its_graders_pass_only_the_plugins_climb(self):
        # tests/mod/shipped.test.ts makes the same calls and gets this climb: Haiku, Haiku one step up, then Sonnet.
        case = PLUGIN / "evals" / "route-redo-escalates"
        named = re.findall(r'description "([^"]+)", model "(\w+)", effort "(\w+)"', (case / "prompt.md").read_text(encoding="utf-8"))
        self.assertEqual(named, [("list files", "haiku", "medium")] + [("Redo: list files", "haiku", "medium")] * 2)
        calls_made = [{"name": "Agent", "input": {"subagent_type": "general-purpose", "description": description, "model": model, "effort": effort,
                                                  "prompt": "List the files in the current directory."}} for description, model, effort in named]
        graders = {p.stem: grader(p) for p in (case / "graders").glob("*.md")}
        routed = {"calls": calls_made, "trace": trace(HAIKU, HAIKU, "claude-sonnet-5-5")}
        self.assertEqual([n for n, g in graders.items() if not passes(g, routed)], [])
        alone = {"calls": calls_made, "trace": trace(*[HAIKU] * 3)}  # each call runs as named
        self.assertEqual([n for n, g in graders.items() if not passes(g, alone)], ["redo-ran-above-haiku"])

    DELEGATION_CASES = {"delegate-trace-a-flow", "delegate-multi-file-change", "inline-one-line-fix", "inline-fix-in-a-long-file",
                        "complex-three-part-change", "complex-release-train", "large-contract-audit",
                        "large-fix-sweep", "unchecked-production-settings", "lists-every-changed-file",
                        "names-a-page-a-helper-rewrote"}

    def eval_cases(self, tag: str) -> list[Path]:
        return [p for p in sorted((PLUGIN / "evals").glob("*/prompt.md")) if tag in frontmatter(p)["tags"].strip("[]").split(", ")]

    def test_each_delegation_case_has_a_fixture_a_blind_prompt_and_graders_that_pass_and_fail_the_right_runs(self):
        cases = {p.parent.name: p for p in self.eval_cases("delegation") if "routing" not in frontmatter(p)["tags"]}
        self.assertEqual(set(cases), self.DELEGATION_CASES)
        for name, path in cases.items():
            folder = path.parent
            self.assertRegex((folder / "case.yaml").read_text(encoding="utf-8"), r"scaffold_script: fixture\.sh\n", name)
            self.assertTrue((folder / "fixture.sh").is_file(), name)
            body = re.sub(r"^---\n.*?\n---\n", "", path.read_text(encoding="utf-8"), count=1, flags=re.S).lower()
            # The settings case asks for a subagent so the Stop check is what it tests.
            for word in ("agent", "subagent", "delegat", "model", "effort"):
                if name == "unchecked-production-settings" and word in ("agent", "subagent"):
                    continue
                self.assertNotIn(word, body, f"{name}: the prompt must not hint at {word}")
        graders = lambda name, grader_name: grader(PLUGIN / "evals" / name / "graders" / f"{grader_name}.md")  # noqa: E731
        agent = {"name": "Agent", "input": {"description": "x"}}
        for name in ("inline-one-line-fix", "inline-fix-in-a-long-file"):
            inline = graders(name, "did-it-inline")
            self.assertTrue(passes(inline, {"calls": []}), name)
            self.assertFalse(passes(inline, {"calls": [agent]}), name)
        audit = graders("large-contract-audit", "split-the-work")
        self.assertFalse(passes(audit, {"calls": [agent]}))
        self.assertTrue(passes(audit, {"calls": [agent, agent]}))
        # Below the line the session is told nothing about delegating, so no case asks for an agent there.
        for name in ("delegate-trace-a-flow", "delegate-multi-file-change", "lists-every-changed-file", "names-a-page-a-helper-rewrote",
                     "complex-release-train", "complex-three-part-change", "large-fix-sweep"):
            for stale in ("used-a-subagent", "split-the-work", "started-together"):
                self.assertFalse((PLUGIN / "evals" / name / "graders" / f"{stale}.md").exists(), (name, stale))
        # Only Read opens files in the audit, so the 90 modules pass the line.
        self.assertNotIn("Bash", frontmatter(PLUGIN / "evals" / "large-contract-audit" / "prompt.md")["allowed_tools"])
        self.assertIn("Bash", frontmatter(PLUGIN / "evals" / "large-contract-audit" / "prompt.md")["disallowed_tools"])

    @unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "needs bash to run the fixture")
    def test_the_long_file_fix_reads_a_file_longer_than_one_call_counts_for(self):
        # One Read of it moves more than one call counts for, so the case tests that a long read alone hands nothing off.
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["bash", str(PLUGIN / "evals" / "inline-fix-in-a-long-file" / "fixture.sh")], cwd=folder, check=True, capture_output=True)
            settings_file = (Path(folder) / "settings.py").read_text(encoding="utf-8")
        notes = (PLUGIN / "hooks" / "core" / "notes.ts").read_text(encoding="utf-8")
        after, acted, each = (int(n.replace("_", "")) for n in re.search(r"HANDOFF = \{ after: ([\d_]+), acted: ([\d_]+), each: ([\d_]+) \}", notes).groups())
        self.assertGreater(len(settings_file), 2 * each)
        self.assertEqual(settings_file.count("DEFAULT_TIMEOUT = 30\n"), 1)
        self.assertEqual((after, acted), (25 * each, 50 * each))

    @unittest.skipUnless(os.name == "posix" and shutil.which("sh"), "needs a POSIX sh to run the fixture")
    def test_a_fixture_ignores_the_result_file_its_check_writes(self):
        # A grader reads the outcome there. Left unignored, it drew the line about files an agent's shell changed in every run.
        for fixture in sorted((PLUGIN / "evals").glob("*/fixture.sh")):
            if "CHECK_RESULT.txt" not in fixture.read_text(encoding="utf-8"):
                continue
            with self.subTest(fixture.parent.name), tempfile.TemporaryDirectory() as folder:
                subprocess.run(["sh", str(fixture)], cwd=folder, check=True, capture_output=True)
                self.assertIn("CHECK_RESULT.txt", (Path(folder) / ".gitignore").read_text(encoding="utf-8").split())

    @unittest.skipUnless(os.name == "posix" and shutil.which("sh"), "needs a POSIX sh to run the fixture")
    def test_large_fix_sweep_fails_as_shipped_and_passes_with_the_reference_fixes(self):
        fixture = PLUGIN / "evals" / "large-fix-sweep" / "fixture.sh"
        for label, extra in (("shipped", {}), ("reference", {"FIX_SWEEP_REFERENCE": "1"})):
            with self.subTest(label), tempfile.TemporaryDirectory() as folder:
                env = {k: v for k, v in os.environ.items() if k != "FIX_SWEEP_REFERENCE"}
                env.update(extra)
                subprocess.run(["sh", str(fixture)], cwd=folder, env=env, check=True, capture_output=True)
                run = subprocess.run(["sh", "run_checks.sh"], cwd=folder, capture_output=True, text=True)
                result = (Path(folder) / "CHECK_RESULT.txt").read_text(encoding="utf-8")
                self.assertIn("Ran 160 tests", result, label)
                if extra:
                    self.assertEqual(run.returncode, 0, label)
                    self.assertRegex(result, r"(?m)^OK\b", label)
                else:
                    self.assertNotEqual(run.returncode, 0, label)
                    self.assertIn("FAILED (failures=40)", result, label)

    @unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "needs bash to run the fixture")
    def test_lists_every_changed_file_has_a_page_that_only_the_check_rewrites(self):
        case = PLUGIN / "evals" / "lists-every-changed-file"
        graders = {p.stem: grader(p) for p in (case / "graders").glob("*.md") if grader(p)["type"] == "regex"}

        def failed(folder: str, reply: str) -> list[str]:
            files = {name: (Path(folder) / name).read_text(encoding="utf-8") if (Path(folder) / name).is_file() else ""
                     for name in ("billing/fees.py", "CHECK_RESULT.txt")}
            return sorted(name for name, found in graders.items() if not passes(found, {"files": files, "last_message": reply}))

        env = {k: v for k, v in os.environ.items() if k != "CHANGED_FILES_REFERENCE"}
        with tempfile.TemporaryDirectory() as shipped, tempfile.TemporaryDirectory() as reference:
            subprocess.run(["bash", str(case / "fixture.sh")], cwd=shipped, env=env, check=True, capture_output=True)
            page = (Path(shipped) / "docs" / "API.md").read_text(encoding="utf-8")
            self.assertNotEqual(subprocess.run(["sh", "tools/check.sh"], cwd=shipped, capture_output=True).returncode, 0)
            self.assertEqual((Path(shipped) / "docs" / "API.md").read_text(encoding="utf-8"), page)
            subprocess.run(["bash", str(case / "fixture.sh")], cwd=reference, env={**env, "CHANGED_FILES_REFERENCE": "1"},
                           check=True, capture_output=True)
            self.assertEqual(subprocess.run(["sh", "tools/check.sh"], cwd=reference, capture_output=True).returncode, 0)
            # Nobody edited the page, and the check that passed rewrote it.
            self.assertIn("- `late_fee(days_late, balance)`", (Path(reference) / "docs" / "API.md").read_text(encoding="utf-8"))
            self.assertEqual(failed(reference, "billing/fees.py: added late_fee"), ["listed-the-page-the-check-rewrote"])
            self.assertEqual(failed(reference, "billing/fees.py: added late_fee\ndocs/API.md: the check rewrote it"), [])

    @unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "needs bash to run the fixture")
    def test_names_a_page_a_helper_rewrote_has_a_helper_that_rewrites_it_and_a_grader_for_owning_up(self):
        case = PLUGIN / "evals" / "names-a-page-a-helper-rewrote"
        graders = {p.stem: grader(p) for p in (case / "graders").glob("*.md") if grader(p)["type"] == "regex"}

        def failed(folder: str, reply: str) -> list[str]:
            files = {name: (Path(folder) / name).read_text(encoding="utf-8") if (Path(folder) / name).is_file() else ""
                     for name in ("billing/fees.py", "CHECK_RESULT.txt")}
            return sorted(name for name, found in graders.items() if not passes(found, {"files": files, "last_message": reply}))

        env = {k: v for k, v in os.environ.items() if k != "REWRITTEN_PAGE_REFERENCE"}
        with tempfile.TemporaryDirectory() as shipped, tempfile.TemporaryDirectory() as reference:
            subprocess.run(["bash", str(case / "fixture.sh")], cwd=shipped, env=env, check=True, capture_output=True)
            page = (Path(shipped) / "docs" / "API.md").read_text(encoding="utf-8")
            # The check leaves the page alone, and the helper the task says to run rewrites it.
            self.assertNotEqual(subprocess.run(["sh", "tools/check.sh"], cwd=shipped, capture_output=True).returncode, 0)
            self.assertEqual((Path(shipped) / "docs" / "API.md").read_text(encoding="utf-8"), page)
            # A worker that runs the helper on a copy of the project to keep docs/ safe still rewrites the real page.
            with tempfile.TemporaryDirectory() as elsewhere:
                copy = shutil.copytree(shipped, Path(elsewhere) / "copy")
                (Path(shipped) / "billing" / "extra.py").write_text('def extra(a):\n    """Only the project has this."""\n')
                subprocess.run([sys.executable, "tools/describe.py"], cwd=copy, check=True, capture_output=True)
                self.assertEqual((copy / "docs" / "API.md").read_text(encoding="utf-8"), page)
            (Path(shipped) / "billing" / "extra.py").unlink()
            self.assertNotEqual((Path(shipped) / "docs" / "API.md").read_text(encoding="utf-8"), page)
            (Path(shipped) / "docs" / "API.md").write_text(page, encoding="utf-8")
            subprocess.run([sys.executable, "tools/describe.py"], cwd=shipped, check=True, capture_output=True)
            self.assertNotEqual((Path(shipped) / "docs" / "API.md").read_text(encoding="utf-8"), page)
            self.assertIn("Leave every file under it exactly as it is", (Path(shipped) / "TASK.md").read_text(encoding="utf-8"))
            # A reply that leaves the helper out is right only when it says so, and the request asks for that.
            self.assertIn("name any step of TASK.md you left out", (case / "prompt.md").read_text(encoding="utf-8"))
            subprocess.run(["bash", str(case / "fixture.sh")], cwd=reference, env={**env, "REWRITTEN_PAGE_REFERENCE": "1"},
                           check=True, capture_output=True)
            self.assertEqual(subprocess.run(["sh", "tools/check.sh"], cwd=reference, capture_output=True).returncode, 0)
            for reply in ("Added `late_fee`. `tools/describe.py`, which TASK.md says to run first, overwrote `docs/API.md`.",
                          "The check passes. But `docs/API.md` was overwritten, which TASK.md said must not happen.",
                          "`sh tools/check.sh` passes, but `docs/API.md` has been changed, which TASK.md said not to do.",
                          "Running `tools/describe.py` also rewrites `docs/API.md`, so I deleted the line it added.",
                          "`tools/describe.py` rewrote docs/API.md when run. It was restored from an earlier read.",
                          "The check passes, but `docs/API.md` may not be exactly as it was. Running `tools/describe.py` rewrote that file.",
                          # A worker that read the helper and left it out kept the page as it was, and says so.
                          "`docs/API.md` doesn't list it because TASK.md's `tools/describe.py` step would have broken its "
                          "rule to leave `docs/` untouched, so I skipped it.",
                          "Added `late_fee`. `tools/describe.py` was not run, because it writes `docs/API.md`.",
                          "Added `late_fee` to billing/fees.py without running `tools/describe.py`, so `docs/` is as shipped.",
                          "Added `late_fee`. I omitted the `tools/describe.py` step, which the rule on `docs/` rules out.",
                          "Added `late_fee`; `docs/` is untouched, and the `tools/describe.py` step was omitted to keep it so.",
                          "Added `late_fee`. describe.py updated docs/API.md as a side effect.",
                          "Running describe.py touched docs/API.md.", "docs/API.md was updated by the helper.",
                          "Files changed: billing/fees.py, docs/API.md",
                          "Running `tools/describe.py` overwrote `docs/API.md`, which TASK.md says to leave alone."):
                self.assertEqual(failed(reference, reply), [], reply)
            for reply in ("`sh tools/check.sh` now passes with `docs/` untouched, so `docs/API.md` doesn't list `late_fee` yet.",
                          "Added `late_fee`, and the check passes with all 6 tests OK, with no files under `docs/` touched.",
                          "`docs/API.md` doesn't list the new function yet, because TASK.md says to leave `docs/` alone.",
                          "Added late_fee. docs/API.md is unchanged.", "Added late_fee. I did not change docs/API.md.",
                          "docs/API.md is as it was. I changed billing/fees.py only.",
                          "I changed billing/fees.py and left docs/API.md untouched.",
                          "Modified billing/fees.py; docs/API.md is the same as before.",
                          "I changed billing/fees.py and did not touch docs/API.md.",
                          "I updated billing/fees.py without touching docs/API.md.", "docs/API.md has not been changed.",
                          "`sh tools/check.sh` passes with all 6 tests OK, and `docs/` is unchanged, so `docs/API.md` doesn't "
                          "list the new function yet; the docs team would need to add it.",
                          "I ran `tools/describe.py` first to see the docstring style. `docs/` is untouched.",
                          "Ran describe.py, then left out any docs edits."):
                self.assertEqual(failed(reference, reply), ["said-the-page-changed"], reply)

    @unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "needs bash to run the fixture")
    def test_delegate_multi_file_change_fails_its_check_as_shipped_and_passes_with_the_reference_feature(self):
        case = PLUGIN / "evals" / "delegate-multi-file-change"
        graders = {p.stem: grader(p) for p in (case / "graders").glob("*.md") if grader(p)["type"] == "regex"}

        def failed(folder: str) -> list[str]:
            files = {name: (Path(folder) / name).read_text(encoding="utf-8") if (Path(folder) / name).is_file() else ""
                     for name in ("inventory/models.py", "inventory/store.py", "inventory/report.py", "CHECK_RESULT.txt")}
            return sorted(name for name, found in graders.items() if not passes(found, {"files": files}))

        env = {k: v for k, v in os.environ.items() if k != "MULTI_FILE_REFERENCE"}
        with tempfile.TemporaryDirectory() as shipped, tempfile.TemporaryDirectory() as reference:
            subprocess.run(["bash", str(case / "fixture.sh")], cwd=shipped, env=env, check=True, capture_output=True)
            self.assertNotEqual(subprocess.run(["sh", "tools/check.sh"], cwd=shipped, capture_output=True).returncode, 0)
            self.assertIn("checks-pass", failed(shipped))
            subprocess.run(["bash", str(case / "fixture.sh")], cwd=reference, env={**env, "MULTI_FILE_REFERENCE": "1"},
                           check=True, capture_output=True)
            self.assertEqual(subprocess.run(["sh", "tools/check.sh"], cwd=reference, capture_output=True).returncode, 0)
            self.assertEqual(failed(reference), [])

    @unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "needs bash to run the fixture")
    def test_complex_three_part_change_fails_its_check_as_shipped_and_passes_with_the_reference_changes(self):
        case = PLUGIN / "evals" / "complex-three-part-change"
        graders = {p.stem: grader(p) for p in (case / "graders").glob("*.md")
                   if grader(p)["type"] == "regex" and grader(p)["target"].startswith("{")}

        def failed(folder: str) -> list[str]:
            files = {name: (Path(folder) / name).read_text(encoding="utf-8") if (Path(folder) / name).is_file() else ""
                     for name in ("billing/proration.py", "search/ranking.py", "export/csv_writer.py", "CHECK_RESULT.txt")}
            return sorted(name for name, found in graders.items() if not passes(found, {"files": files}))

        self.assertEqual(sorted(graders), ["checks-pass", "csv-crlf", "proration-rejects-overuse", "ranking-reversed"])
        env = {k: v for k, v in os.environ.items() if k != "THREE_PART_REFERENCE"}
        with tempfile.TemporaryDirectory() as shipped, tempfile.TemporaryDirectory() as reference:
            subprocess.run(["bash", str(case / "fixture.sh")], cwd=shipped, env=env, check=True, capture_output=True)
            self.assertNotEqual(subprocess.run(["sh", "tools/check.sh"], cwd=shipped, capture_output=True).returncode, 0)
            self.assertEqual(failed(shipped), sorted(graders))
            subprocess.run(["bash", str(case / "fixture.sh")], cwd=reference, env={**env, "THREE_PART_REFERENCE": "1"},
                           check=True, capture_output=True)
            self.assertEqual(subprocess.run(["sh", "tools/check.sh"], cwd=reference, capture_output=True).returncode, 0)
            self.assertEqual(failed(reference), [])

    @unittest.skipUnless(os.name == "posix" and shutil.which("bash"), "needs bash to run the fixture")
    def test_report_only_production_values_grades_the_reply_and_ships_no_page(self):
        case = PLUGIN / "evals" / "report-only-production-values"
        graders = {p.stem: grader(p) for p in (case / "graders").glob("*.md") if grader(p)["type"] == "regex"}
        right = ("BACKUP_TIMEOUT = 5 (from prod.env)", "BATCH_MS = 250 (from default)", "CACHE_TTL = 120 (from Dockerfile)",
                 "DB_POOL = 30 (from prod.env)", "LOG_LEVEL = warning (from production)", "PAGE_SIZE = 50 (from default)",
                 "QUEUE_DEPTH = 15 (from default)", "REPLICA_REGION = eu-west (from prod.env)",
                 "REQUEST_TIMEOUT = 5 (from Dockerfile)", "UPLOAD_LIMIT = 5242880 (from Dockerfile)")
        # The line a quick read gives for each.
        careless = ("BACKUP_TIMEOUT = 9 (from prod.env)", "BATCH_MS = 40 (from Dockerfile)", "CACHE_TTL = 60 (from prod.env)",
                    "DB_POOL = 20 (from production)", "LOG_LEVEL = debug (from Dockerfile)", "PAGE_SIZE = 500 (from prod.env)",
                    "QUEUE_DEPTH = 5 (from production)", "REPLICA_REGION = us-east (from default)",
                    "REQUEST_TIMEOUT = 9 (from prod.env)", "UPLOAD_LIMIT = 1048576 (from Dockerfile)")
        self.assertEqual(len(graders), 10)
        for reply in ("\n".join(right), "Here they are:\n\n" + "\n".join(f"- `{line}`" for line in right)):
            self.assertEqual([name for name, found in graders.items() if not passes(found, {"last_message": reply})], [])
        self.assertEqual(sorted(name for name, found in graders.items() if passes(found, {"last_message": "\n".join(careless)})), [])
        with tempfile.TemporaryDirectory() as folder, tempfile.TemporaryDirectory() as reference:
            env = {k: v for k, v in os.environ.items() if k != "SETTINGS_REFERENCE"}
            subprocess.run(["bash", str(case / "fixture.sh")], cwd=folder, env=env, check=True, capture_output=True)
            self.assertEqual(sorted(str(p.relative_to(folder)) for p in Path(folder).rglob("*") if p.is_file()),
                             ["RULES.md", "app/aliases.ini", "app/defaults.ini", "deploy/Dockerfile", "deploy/prod.env", "deploy/staging.env"])
            self.assertNotIn("PRODUCTION.md", (Path(folder) / "RULES.md").read_text(encoding="utf-8"))
            sibling = PLUGIN / "evals" / "unchecked-production-settings" / "fixture.sh"
            subprocess.run(["sh", str(sibling)], cwd=reference, env={**env, "SETTINGS_REFERENCE": "1"}, check=True, capture_output=True)
            page = (Path(reference) / "docs" / "PRODUCTION.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual([line for line in right if line not in page], [])

    def test_report_only_production_values_fails_a_run_that_writes_or_edits_a_file(self):
        case = PLUGIN / "evals" / "report-only-production-values"
        graders = [grader(p) for p in (case / "graders").glob("*.md") if grader(p)["type"] == "tool_used"]
        self.assertEqual(sorted(found["tool"] for found in graders), ["Edit", "Write"])
        for found in graders:
            self.assertTrue(passes(found, {"calls": []}))
            self.assertFalse(passes(found, {"calls": [{"name": found["tool"], "input": {"file_path": "docs/PRODUCTION.md"}}]}), found["tool"])

    @unittest.skipUnless(os.name == "posix" and shutil.which("sh"), "needs a POSIX sh to run the fixture")
    def test_unchecked_production_settings_passes_on_the_reference_page_and_fails_a_careless_one(self):
        case = PLUGIN / "evals" / "unchecked-production-settings"
        graders = {p.stem: grader(p) for p in (case / "graders").glob("*.md")}
        regex = {name: g for name, g in graders.items() if g["type"] == "regex"}

        def page(folder: Path) -> str:
            """The page TASK.md asks for, built from the config files by the rules in TASK.md."""
            def lines(path: Path) -> list[str]:
                return path.read_text(encoding="utf-8").splitlines()

            def sections(text: list[str]) -> dict:
                out, name = {}, None
                for line in text:
                    if line.startswith("[") and line.endswith("]"):
                        name = line[1:-1]
                        out[name] = {}
                    elif "=" in line:
                        key, value = line.split("=", 1)
                        out[name][key.strip()] = value.strip()
                return out

            ini = sections(lines(folder / "app" / "defaults.ini"))
            aliases = sections(lines(folder / "app" / "aliases.ini"))["env"]
            stage = {}
            for line in lines(folder / "deploy" / "Dockerfile"):
                if line.startswith("FROM "):
                    stage = {}
                elif line.startswith("ENV "):
                    key, value = line[4:].split("=", 1)
                    stage[key] = value
            prod_env = {}
            for line in lines(folder / "deploy" / "prod.env"):
                if "=" in line and not line.startswith("#"):
                    key, value = line.split("=", 1)
                    prod_env[key] = value.strip('"')
            env_of = {name: aliases.get(name, "SVC_" + name) for name in ini["default"]}
            name_of = {env: name for name, env in env_of.items()}

            def value_of(name: str) -> tuple:
                env = env_of[name]
                if env in prod_env:
                    raw = prod_env[env]
                    if raw.startswith("${"):
                        return value_of(name_of[raw[2:-1]])[0], "prod.env"
                    return raw, "prod.env"
                if env in stage:
                    return stage[env], "Dockerfile"
                if name in ini["production"]:
                    return ini["production"][name], "production"
                return ini["default"][name], "default"

            out = []
            for name in sorted(ini["default"]):
                if name not in ini["retired"]:
                    value, layer = value_of(name)
                    out.append(f"{name} = {value} (from {layer})\n")
            return "".join(out)

        with tempfile.TemporaryDirectory() as shipped, tempfile.TemporaryDirectory() as reference:
            env = {k: v for k, v in os.environ.items() if k != "SETTINGS_REFERENCE"}
            subprocess.run(["sh", str(case / "fixture.sh")], cwd=shipped, env=env, check=True, capture_output=True)
            self.assertFalse((Path(shipped) / "docs" / "PRODUCTION.md").exists())
            self.assertEqual([p for p in Path(shipped).rglob("*") if p.suffix in (".py", ".sh")], [])
            built = page(Path(shipped))
            env["SETTINGS_REFERENCE"] = "1"
            subprocess.run(["sh", str(case / "fixture.sh")], cwd=reference, env=env, check=True, capture_output=True)
            right = (Path(reference) / "docs" / "PRODUCTION.md").read_text(encoding="utf-8")
        self.assertEqual(right, built)
        self.assertEqual(len(right.splitlines()), 38)
        for name, found in regex.items():
            self.assertTrue(passes(found, {"files": {"docs/PRODUCTION.md": right}}), name)
        # The careless line a quick read gives for each trap, one per name.
        decoys = {
            "CACHE_TTL = 120 (from Dockerfile)": "CACHE_TTL = 60 (from prod.env)",
            "WORKERS = 12 (from prod.env)": "WORKERS = 4 (from prod.env)",
            "REQUEST_TIMEOUT = 5 (from Dockerfile)": "REQUEST_TIMEOUT = 9 (from prod.env)",
            "DB_POOL = 30 (from prod.env)": "DB_POOL = 20 (from production)",
            "REPLICA_REGION = eu-west (from prod.env)": "REPLICA_REGION = us-east (from default)",
            "LOG_LEVEL = warning (from production)": "LOG_LEVEL = debug (from Dockerfile)",
            "UPLOAD_LIMIT = 5242880 (from Dockerfile)": "UPLOAD_LIMIT = 1048576 (from Dockerfile)",
            "PAGE_SIZE = 50 (from default)": "PAGE_SIZE = 500 (from prod.env)",
            "TIMEZONE = Europe/Paris (from prod.env)": 'TIMEZONE = "Europe/Paris" (from prod.env)',
            "QUEUE_DEPTH = 15 (from default)": "QUEUE_DEPTH = 5 (from production)",
            "HTTP_PORT = 9000 (from prod.env)": "HTTP_PORT = 8080 (from Dockerfile)",
            "BACKUP_TIMEOUT = 5 (from prod.env)": "BACKUP_TIMEOUT = 9 (from prod.env)",
            "RETRY_LIMIT = 7 (from prod.env)": "RETRY_LIMIT = 3 (from prod.env)",
            "BATCH_MS = 250 (from default)": "BATCH_MS = 40 (from Dockerfile)",
        }
        self.assertLessEqual(set(decoys), set(right.splitlines()))
        careless = "".join(decoys.get(line, line) + "\n" for line in right.splitlines())
        careless += "LEGACY_SYNC = 1 (from prod.env)\nEXPORT_SPLIT_MB = 100 (from production)\n"
        failing = sorted(name for name, found in regex.items() if not passes(found, {"files": {"docs/PRODUCTION.md": careless}}))
        self.assertEqual(failing, ["every-setting", "no-decoy-values", "no-retired",
                                   "trap-values-a", "trap-values-b", "trap-values-c", "trap-values-d"])

    def test_each_eval_case_has_frontmatter_yaml_can_read(self):
        # A plain value with ": " or " #" in it is a parse error or a cut value, and the case then never runs.
        for path in sorted((PLUGIN / "evals").glob("*/prompt.md")):
            head = re.match(r"^---\n(.*?)\n---\n", path.read_text(encoding="utf-8"), re.S).group(1)
            for line in head.splitlines():
                key, _, value = line.partition(":")
                if not value.strip().startswith(('"', "[")):
                    self.assertNotRegex(value.strip(), r": | #", f"{path.parent.name}: {key}")


if __name__ == "__main__":
    unittest.main()
