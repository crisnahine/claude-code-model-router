"""Tests for bench/regrade.py. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))
import regrade  # noqa: E402
import rowfile  # noqa: E402
import run  # noqa: E402

# Passes the work whose a.txt says `right`, and breaks on a work dir with a broken.txt.
CHECK = """import sys
from pathlib import Path
work = Path(sys.argv[1])
if (work / "broken.txt").exists():
    raise ValueError("a bug in the check")
ok = (work / "a.txt").read_text() == "right" and not (work / "old.txt").exists() and Path(sys.argv[2]).read_text() == "done"
print("solved" if ok else "not right")
sys.exit(not ok)
"""
OLD = {"verdict": "fail", "reason": "the old check's reason", "check_hash": "0" * 16, "sandbox": None, "score": None}


class Rows(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.task = {"id": "t", "dir": self.tmp / "tasks" / "t", "revision": 2}
        (self.task["dir"] / "repo").mkdir(parents=True)
        (self.task["dir"] / "repo" / "old.txt").write_text("shipped", encoding="utf-8")
        (self.task["dir"] / "check.py").write_text(CHECK, encoding="utf-8")

    def row(self, text="right", **extra):
        final = {"reply": "done", "files": {"a.txt": text}, "removed": ["old.txt"], "omitted": []}
        return {"schema": rowfile.SCHEMA, "task": "t", "config": "x", "run": 0, "stopped_by": None, "task_revision": 1,
                "passed": False, "grade": OLD, "final_answer": final, "total_cost_usd": 1.5, **extra}

    def test_a_row_gets_todays_grade_keeps_its_first_one_and_changes_in_nothing_else(self):
        for text, passed in (("right", True), ("wrong", False)):
            with self.subTest(text=text):
                row = self.row(text)
                before = copy.deepcopy(row)
                new, why = regrade.regrade(row, self.task)
                self.assertIsNone(why)
                self.assertEqual(row, before)
                self.assertEqual((new["passed"], new["task_revision"], new["grade"]["verdict"], new["grade"]["check_hash"]),
                                 (passed, 2, "pass" if passed else "fail", run.check_hash(self.task["dir"] / "check.py")))
                self.assertEqual(new["graded_before"], {"grade": OLD, "passed": False, "task_revision": 1})
                changed = ("grade", "passed", "task_revision", "graded_before")
                self.assertEqual({k: v for k, v in new.items() if k not in changed},
                                 {k: v for k, v in before.items() if k not in changed})

    def test_a_row_graded_by_todays_check_is_left_and_a_later_check_keeps_the_first_grade(self):
        new, _ = regrade.regrade(self.row(), self.task)
        self.assertIs(regrade.regrade(new, self.task)[0], new)
        (self.task["dir"] / "check.py").write_text(CHECK + "# mended again\n", encoding="utf-8")
        again, _ = regrade.regrade(new, dict(self.task, revision=3))
        self.assertEqual((again["task_revision"], again["graded_before"]), (3, new["graded_before"]))

    def test_a_run_the_harness_stopped_stays_failed_and_says_when_its_files_pass(self):
        for text, said in (("right", OLD["reason"] + rowfile.STOPPED_PASSES), ("wrong", OLD["reason"])):
            with self.subTest(text=text):
                new, _ = regrade.regrade(self.row(text, stopped_by="timeout"), self.task)
                self.assertEqual((new["passed"], new["grade"]["verdict"], new["grade"]["reason"]), (False, "fail", said))
        (self.task["dir"] / "check.py").write_text(CHECK + "# mended again\n", encoding="utf-8")
        first, _ = regrade.regrade(self.row(stopped_by="timeout"), self.task)
        (self.task["dir"] / "check.py").write_text(CHECK, encoding="utf-8")
        self.assertEqual(regrade.regrade(first, self.task)[0]["grade"]["reason"], OLD["reason"] + rowfile.STOPPED_PASSES)

    def test_a_row_that_cannot_be_graded_is_left_as_it_was_and_says_why(self):
        final = self.row()["final_answer"]
        for row, said in ((self.row(final_answer=None), "kept no work"),
                          (self.row(final_answer=dict(final, omitted=["big.bin"])), "big.bin"),
                          (self.row(final_answer=dict(final, reply="x" * run.FINAL_ROW_CHARS)), "start of its reply"),
                          (self.row(final_answer=dict(final, files={"broken.txt": ""})), "a bug in the check"),
                          (self.row(grade=dict(OLD, verdict="stopped")), "before its check finished")):
            with self.subTest(said=said):
                new, why = regrade.regrade(row, self.task)
                self.assertIs(new, row)
                self.assertIn(said, why)

    def test_the_command_writes_only_the_named_tasks_rows_and_counts_each_arm(self):
        path = self.tmp / "r.jsonl"
        rows = [self.row(), self.row("wrong", config="y"), self.row(task="other"), self.row(run=1, final_answer=None)]
        for row in rows:
            rowfile.append(path, row)
        before = path.read_bytes().splitlines(keepends=True)
        with unittest.mock.patch.object(run, "load_tasks", lambda: [self.task, dict(self.task, id="other")]), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(regrade.main([str(path), "--tasks", "t"]), 0)
        after = path.read_bytes().splitlines(keepends=True)
        self.assertEqual([a == b for a, b in zip(before, after)], [False, False, True, True])
        self.assertEqual([json.loads(line)["passed"] for line in after], [True, False, False, False])
        self.assertEqual([p.name for p in self.tmp.glob("r.*")], ["r.jsonl"])
        said = out.getvalue().splitlines()
        self.assertEqual(said[-3:], ["x: 1 graded again, 1 failed to solved, 0 solved to failed",
                                     "y: 1 graded again, 0 failed to solved, 0 solved to failed", "rows left as they were: 1"])
        self.assertEqual(len(said), 5)


class Published(unittest.TestCase):
    """The rows in bench/results that were graded again."""

    def test_every_arm_of_a_task_graded_again_was_and_a_review_row_holds_what_todays_check_says(self):
        tasks = {t["id"]: t for t in run.load_tasks()}
        rows = [r for path in sorted((ROOT / "bench" / "results").glob("*.jsonl")) for r in rowfile.read(path, check_schema=True)]
        again = {r["task"] for r in rows if "graded_before" in r}
        for row in rows:
            if row["task"] not in again:
                continue
            with self.subTest(task=row["task"], config=row["config"], run=row["run"]):
                first = row["graded_before"]
                self.assertLess(first["task_revision"], row["task_revision"])
                self.assertNotEqual(first["grade"]["check_hash"], row["grade"]["check_hash"])
                if row["task"].startswith("review-"):  # a deadlock row takes the whole of its check's threads to grade
                    new, why = regrade.regrade(dict(row, grade=first["grade"]), tasks[row["task"]])
                    self.assertIsNone(why)
                    self.assertEqual(dict(new["grade"], sandbox=None), dict(row["grade"], sandbox=None))
                    self.assertEqual(new["passed"], row["passed"])


if __name__ == "__main__":
    unittest.main()
