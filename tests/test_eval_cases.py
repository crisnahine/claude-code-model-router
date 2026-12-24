"""Each eval case checked with no model call: its fixture, its graders and its frontmatter. tests/mod/shipped.test.ts routes the calls
the routing cases make. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from support import PLUGIN, frontmatter, grader, passes, trace

HAIKU, SONNET, OPUS = "claude-haiku-5-5", "claude-sonnet-5-6", "claude-opus-5-6"
POSIX_SH = unittest.skipUnless(os.name == "posix" and shutil.which("sh") and shutil.which("bash"), "needs sh and bash to run the fixture")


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
        ("route-redo-escalates", "ran-on-haiku-then-opus-twice"): (
            [{"trace": trace(*row)} for row in ([HAIKU] * 3, [OPUS] * 3, [HAIKU, OPUS], [HAIKU, HAIKU, OPUS, OPUS], [HAIKU, SONNET, OPUS, OPUS])]
            + [{"trace": QUOTED_HAIKU + trace(OPUS, OPUS)}],
            [{"trace": trace(HAIKU, OPUS, OPUS)}, {"trace": QUOTED_HAIKU + trace(HAIKU, OPUS, OPUS)}]),
        ("route-redo-escalates", "redo-marked"): (
            [{"calls": [agent_call(description="list files"), agent_call(description="Redo: list files"), agent_call(description="list files")]}],
            [{"calls": [agent_call(description="list files"), *[agent_call(description="Redo: list files")] * 2]}]),
        **{(case, "named-no-model"): (
            [{"calls": [agent_call(description="list files", model="haiku")]}], [{"calls": [agent_call(description="list files")]}])
           for case in ("route-explore-unnamed", "route-redo-escalates")},
        **{(case, "called-once"): ([{"calls": []}, {"calls": [agent_call(description="x")] * 2}], [{"calls": [agent_call(description="x")]}])
           for case in ("route-explore-unnamed", "route-judgment-memo", "route-lookup-subagent", "route-review-subagent", "route-written-document")},
        ("route-explore-unnamed", "ran-on-haiku"): ran_on("haiku", "opus"),
        ("route-judgment-memo", "ran-on-opus"): ran_on("opus", "sonnet"),
        ("route-review-subagent", "ran-on-opus"): ran_on("opus", "sonnet"),
        ("route-lookup-subagent", "ran-on-haiku"): ran_on("haiku", "opus"),
        ("route-written-document", "ran-on-sonnet"): ran_on("sonnet", "opus"),
    }

    def test_each_grader_of_a_case_with_no_fixture_fails_a_wrong_answer_and_passes_a_right_one(self):
        # A case with a fixture has its runs in test_eval_graders.py. Every regex grader of the others needs a row here.
        needed = {(path.parent.parent.name, path.stem) for path in (PLUGIN / "evals").glob("*/graders/*.md")
                  if grader(path)["type"] == "regex" and not (path.parent.parent / "fixture.sh").exists()}
        self.assertEqual(needed - set(self.RUNS), set())
        for (case, name), (wrong, right) in self.RUNS.items():
            found = grader(PLUGIN / "evals" / case / "graders" / f"{name}.md")
            for run in wrong:
                self.assertFalse(passes(found, run), (case, name, run))
            for run in right:
                self.assertTrue(passes(found, run), (case, name, run))

    def test_a_grader_of_a_file_the_run_never_made_fails_whatever_it_looks_for(self):
        for case, name in (("large-contract-audit", "one-per-line"), ("large-contract-audit", "few-false-alarms"), ("inline-fix-in-a-long-file", "value-changed")):
            self.assertFalse(passes(grader(PLUGIN / "evals" / case / "graders" / f"{name}.md"), {"files": {}}), name)

    def test_a_call_of_another_tool_never_counts_toward_a_tool_used_grader(self):
        candidates = [{"model": m, "effort": e, "description": d, "subagent_type": t}
                      for m in ("haiku", "claude-sonnet-5-6", "opus") for e in ("medium", "high")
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
        self.assertGreater(seen, 0)

    def test_no_case_wants_an_agent_that_its_request_does_not_ask_for(self):
        # The plugin starts no agent by itself, and asks for a check of changed code alone. A grader of one arm would judge the arm.
        for path in sorted((PLUGIN / "evals").glob("*/graders/*.md")):
            found, prompt = grader(path), (path.parent.parent / "prompt.md").read_text(encoding="utf-8").split("\n---\n", 1)[1]
            self.assertNotIn("arm", found, path)
            if found["type"] == "tool_used" and found["tool"] == "Agent" and found.get("max") != "0":
                self.assertRegex(prompt, r"Use the Agent tool once|Make three Agent calls", path)

    @POSIX_SH
    def test_the_release_notes_check_and_its_grader_judge_notes_alike(self):
        case = PLUGIN / "evals" / "route-written-document"
        found = grader(case / "graders" / "notes-pass-the-check.md")
        env = {k: v for k, v in os.environ.items() if k != "WRITTEN_DOCUMENT_REFERENCE"}

        def judged(folder: str, notes: str | None = None) -> bool:
            path = Path(folder) / "RELEASE_NOTES.md"
            if notes is not None:
                path.write_text(notes, encoding="utf-8")
            passed = subprocess.run(["sh", "check_notes.sh"], cwd=folder, capture_output=True, text=True).stdout == "OK\n"
            text = path.read_text(encoding="utf-8") if path.is_file() else ""
            self.assertEqual(passes(found, {"files": {path.name: text}}), passed, text)
            return passed

        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["bash", str(case / "fixture.sh")], cwd=folder, env=env, check=True, capture_output=True)
            self.assertFalse(judged(folder))
            subprocess.run(["bash", str(case / "fixture.sh")], cwd=folder, env={**env, "WRITTEN_DOCUMENT_REFERENCE": "1"}, check=True, capture_output=True)
            self.assertTrue(judged(folder))
            api, web, worker, docs = right = (Path(folder) / "RELEASE_NOTES.md").read_text(encoding="utf-8").splitlines()
            self.assertTrue(judged(folder, "\n".join(right)))
            for wrong in ([web, api, worker, docs], [api, web, worker], [*right, "More."], ["# 2.4", *right], [api.replace("50", "Fifty"), web, worker, docs],
                          [api, web + " " * 40, worker, docs], [api, web, worker.replace("three times", "again"), docs]):
                self.assertFalse(judged(folder, "\n".join(wrong) + "\n"), wrong)

    def test_each_case_has_only_the_keys_and_values_that_an_eval_takes(self):
        # An eval leaves out a case with any other, and no free check loads one.
        read = {"name", "description", "tags", "runs", "expected_outcome", "model", "max_turns", "timeout_seconds", "allowed_tools", "disallowed_tools"}
        for prompt in sorted((PLUGIN / "evals").glob("*/prompt.md")):
            fields = frontmatter(prompt)
            self.assertEqual(set(fields) - read, set(), prompt)
            for key, most in (("runs", 50), ("max_turns", 200), ("timeout_seconds", 3600)):
                self.assertIn(int(fields.get(key, 1)), range(1, most + 1), prompt)
            for key in ("tags", "allowed_tools", "disallowed_tools"):
                self.assertRegex(fields.get(key, "[]"), r"^\[.*\]$", prompt)
        options = {"regex": {"pattern", "flags", "match", "target"}, "tool_used": {"tool", "input_match", "min", "max"}, "llm": {"focus"}}
        for path in sorted((PLUGIN / "evals").glob("*/graders/*.md")):
            found = grader(path)
            self.assertEqual(set(found) - {"type", "weight"} - options[found["type"]], set(), path)
            self.assertRegex(found.get("target") or found.get("focus") or "trace", r"^(last_message|trace|files|\{ source: file, path: \S+ \})$", path)
        for path in sorted((PLUGIN / "evals").glob("*/case.yaml")):
            self.assertEqual(path.read_text(encoding="utf-8"), f'schema_version: "1.1"\nname: {path.parent.name}\ncontext:\n  scaffold_script: fixture.sh\n', path)

    def test_each_case_with_a_fixture_names_it_and_its_request_hints_at_no_agent_or_model(self):
        for fixture in (PLUGIN / "evals").glob("*/fixture.sh"):
            name = fixture.parent.name
            self.assertTrue((fixture.parent / "case.yaml").is_file(), name)
            prompt = fixture.parent / "prompt.md"
            # The routing cases tell what to call, and the settings case asks for a subagent, since it judges a page that an agent wrote.
            hints = r"model|effort" if name == "unchecked-production-settings" else r"agent|delegat|model|effort"
            if "routing" not in frontmatter(prompt)["tags"]:
                self.assertNotRegex(prompt.read_text(encoding="utf-8").split("\n---\n", 1)[1], f"(?i){hints}", name)

    @POSIX_SH
    def test_a_fixture_ignores_the_result_file_its_check_writes(self):
        # A grader reads the outcome there. It is no part of the work, so in a copy of the folder that Git tracks it counts as none either.
        for fixture in sorted((PLUGIN / "evals").glob("*/fixture.sh")):
            if "CHECK_RESULT.txt" not in fixture.read_text(encoding="utf-8"):
                continue
            with self.subTest(fixture.parent.name), tempfile.TemporaryDirectory() as folder:
                subprocess.run(["sh", str(fixture)], cwd=folder, check=True, capture_output=True)
                self.assertIn("CHECK_RESULT.txt", (Path(folder) / ".gitignore").read_text(encoding="utf-8").split())


if __name__ == "__main__":
    unittest.main()
