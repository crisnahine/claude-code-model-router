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

if sys.platform == "win32":
    raise unittest.SkipTest("the bench runs on macOS, Linux and WSL2, where Claude Code has an OS sandbox")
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
        self.task = {"id": "t", "dir": self.tmp / "tasks" / "t", "revision": 2, "brief": "Write a.txt."}
        (self.task["dir"] / "repo").mkdir(parents=True)
        (self.task["dir"] / "repo" / "old.txt").write_text("shipped", encoding="utf-8")
        (self.task["dir"] / "check.py").write_text(CHECK, encoding="utf-8")

    def row(self, text="right", **extra):
        final = {"reply": "done", "files": {"a.txt": text}, "removed": ["old.txt"], "omitted": []}
        return {"schema": rowfile.SCHEMA, "task": "t", "config": "x", "run": 0, "stopped_by": None, "task_revision": 1, "task_hash": run.task_hash(self.task),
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

    def test_a_run_that_fails_todays_check_is_a_silent_failure_where_the_briefs_tests_passed(self):
        for text, visible, was, want in (("wrong", True, False, True), ("right", True, True, False), ("wrong", False, False, False),
                                         ("wrong", None, None, None)):
            with self.subTest(text=text, visible=visible):
                new, _ = regrade.regrade(self.row(text, visible_pass=visible, silent_wrong=was), self.task)
                self.assertEqual(new["silent_wrong"], want)

    def test_a_row_graded_by_todays_check_is_left_and_a_later_check_keeps_the_first_grade(self):
        new, _ = regrade.regrade(self.row(), self.task)
        self.assertIs(regrade.regrade(new, self.task)[0], new)
        (self.task["dir"] / "check.py").write_text(CHECK + "# mended again\n", encoding="utf-8")
        again, _ = regrade.regrade(new, dict(self.task, revision=3))
        self.assertEqual((again["task_revision"], again["graded_before"]), (3, new["graded_before"]))

    def test_a_row_whose_check_broke_is_graded_again_by_the_same_check(self):
        full = dict(OLD, verdict="broken", reason="No space left on device", check_hash=run.check_hash(self.task["dir"] / "check.py"))
        new, why = regrade.regrade(self.row(grade=full, task_revision=2), self.task)
        self.assertEqual((why, new["passed"], new["graded_before"]["grade"]), (None, True, full))
        row = self.row(grade=full, final_answer={"reply": "", "files": {"broken.txt": ""}, "removed": [], "omitted": []})
        self.assertEqual(regrade.regrade(row, self.task), (row, "the check broke on it: ValueError: a bug in the check"))

    def test_a_run_the_harness_stopped_stays_failed_and_says_when_its_files_pass(self):
        for text, said in (("right", OLD["reason"] + rowfile.STOPPED_PASSES), ("wrong", OLD["reason"])):
            with self.subTest(text=text):
                new, _ = regrade.regrade(self.row(text, stopped_by="timeout"), self.task)
                self.assertEqual((new["passed"], new["grade"]["verdict"], new["grade"]["reason"]), (False, "fail", said))
        (self.task["dir"] / "check.py").write_text(CHECK + "# mended again\n", encoding="utf-8")
        first, _ = regrade.regrade(self.row(stopped_by="timeout"), self.task)
        (self.task["dir"] / "check.py").write_text(CHECK, encoding="utf-8")
        self.assertEqual(regrade.regrade(first, self.task)[0]["grade"]["reason"], OLD["reason"] + rowfile.STOPPED_PASSES)

    def test_a_folder_that_a_run_put_in_place_of_a_shipped_file_is_laid_out(self):
        (self.task["dir"] / "repo" / "notes").write_text("shipped", encoding="utf-8")
        row = self.row()
        row["final_answer"]["files"]["notes/one.txt"] = "x"
        new, why = regrade.regrade(row, self.task)
        self.assertEqual((why, new["passed"]), (None, True))

    def test_a_file_that_a_run_put_in_place_of_a_shipped_folder_is_laid_out(self):
        repo, work = self.task["dir"] / "repo", self.tmp / "left"
        (repo / "notes" / "deep").mkdir(parents=True)
        for name in ("notes/one.txt", "notes/deep/two.txt"):
            (repo / name).write_text("shipped", encoding="utf-8")
        work.mkdir()
        for name, text in (("a.txt", "right"), ("notes", "x")):
            (work / name).write_text(text, encoding="utf-8")
        new, why = regrade.regrade(self.row(final_answer=run.final_answer(repo, work, "done")), self.task)
        self.assertEqual((why, new["passed"]), (None, True))

    def test_a_row_that_ran_on_another_brief_or_other_files_is_left_on_its_revision(self):
        def file(name, text):
            (self.task["dir"] / "repo" / name).write_text(text, encoding="utf-8")
        for change in (lambda: self.task.update(brief="Write b.txt."), lambda: file("old.txt", "another text"), lambda: file("new.txt", "")):
            for revision in (1, self.task["revision"]):
                row = self.row(task_revision=revision)
                change()
                with self.subTest(task=self.task, revision=revision):
                    new, why = regrade.regrade(row, self.task)
                    self.assertIs(new, row)
                    self.assertIn("its task's brief or files have changed since it ran", why)
                self.setUp()

    def test_a_row_that_keeps_no_hash_of_its_task_is_graded_on_its_own_revision_alone(self):
        row = self.row()
        del row["task_hash"]
        new, why = regrade.regrade(row, self.task)
        self.assertIs(new, row)
        self.assertIn("nothing says whether its task's brief or files have changed", why)
        new, why = regrade.regrade(dict(row, task_revision=2), self.task)
        self.assertEqual((why, new["passed"], new["task_revision"]), (None, True, 2))

    def test_a_row_that_names_a_file_outside_its_work_is_left_and_the_file_stays(self):
        mine = self.tmp / "mine.txt"
        mine.write_text("mine", encoding="utf-8")
        final = self.row()["final_answer"]
        for kept in (dict(final, removed=[str(mine)]), dict(final, files={str(mine): "taken"}), dict(final, files={"../../mine.txt": "taken"})):
            with self.subTest(kept=kept):
                row = self.row(final_answer=kept)
                new, why = regrade.regrade(row, self.task)
                self.assertIs(new, row)
                self.assertIn("no path inside its folder", why)
                self.assertEqual(mine.read_text(encoding="utf-8"), "mine")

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
        self.assertEqual(sorted(p.name for p in self.tmp.glob("r.*")), ["r.jsonl", "r.jsonl.lock"])
        said = out.getvalue().splitlines()
        self.assertEqual(said[-3:], ["x: 1 graded again, 1 failed to solved, 0 solved to failed",
                                     "y: 1 graded again, 0 failed to solved, 0 solved to failed", "rows left as they were: 1"])
        self.assertEqual(len(said), 5)

    def test_a_file_that_a_round_is_still_writing_is_refused_before_any_file_is_graded(self):
        paths = [self.tmp / "r.jsonl", self.tmp / "busy.jsonl"]
        for path in paths:
            rowfile.append(path, self.row())
        before = [path.read_bytes() for path in paths]
        argv = [*map(str, paths), "--tasks", "t"]
        with unittest.mock.patch.object(run, "load_tasks", lambda: [self.task]), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            with rowfile.lock(paths[1]), self.assertRaises(SystemExit) as refused:
                regrade.main(argv)
            self.assertEqual((refused.exception.code, [path.read_bytes() for path in paths]), (2, before))
            self.assertIn("busy.jsonl: grade its rows again once it has ended", err.getvalue())
            grade = regrade.grade_files

            def held(files, tasks):
                for path in files:
                    self.assertRaises(BlockingIOError, rowfile.lock, path)
                return grade(files, tasks)
            with unittest.mock.patch.object(regrade, "grade_files", held):
                self.assertEqual(regrade.main(argv), 0)
        self.assertTrue(all(rowfile.read(path)[0]["passed"] for path in paths))

    def test_the_command_counts_the_rows_that_have_todays_grade_already(self):
        path = self.tmp / "r.jsonl"
        full = dict(OLD, verdict="stopped", check_hash=run.check_hash(self.task["dir"] / "check.py"))
        for row in (self.row(), self.row("wrong", run=1), self.row(run=2, grade=full)):  # a stopped run has no grade of the check
            rowfile.append(path, row)
        said = []
        for _ in range(2):
            with unittest.mock.patch.object(run, "load_tasks", lambda: [self.task]), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(regrade.main([str(path), "--tasks", "t"]), 0)
            said.append([line for line in out.getvalue().splitlines() if "today's grade" in line])
        self.assertEqual(said, [[], ["rows that have today's grade already: 2"]])

    def test_a_wrong_path_or_a_broken_line_ends_in_one_sentence_and_no_lock_is_left_for_a_path(self):
        broken = self.tmp / "r.jsonl"
        broken.write_text("{\n", encoding="utf-8")
        for path, said in ((self.tmp / "none.jsonl", "no such results file"), (broken, "r.jsonl:1: not a JSON line")):
            with self.subTest(said=said), unittest.mock.patch.object(run, "load_tasks", lambda: [self.task]), \
                    contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as refused:
                regrade.main([str(path), "--tasks", "t"])
            self.assertEqual(refused.exception.code, 2)
            self.assertIn(said, err.getvalue())
        self.assertFalse((self.tmp / "none.jsonl.lock").exists())

    def test_a_stop_as_the_new_rows_go_in_leaves_the_paid_ones_whole(self):
        path = self.tmp / "r.jsonl"
        rowfile.append(path, self.row())
        before = path.read_bytes()
        with unittest.mock.patch.object(run, "load_tasks", lambda: [self.task]), contextlib.redirect_stdout(io.StringIO()), \
                unittest.mock.patch.object(regrade.os, "replace", side_effect=OSError("stopped")), self.assertRaisesRegex(OSError, "stopped"):
            regrade.main([str(path), "--tasks", "t"])
        self.assertEqual(path.read_bytes(), before)

    def test_the_rows_are_written_without_the_secrets_of_this_process(self):
        path = self.tmp / "r.jsonl"
        rowfile.append(path, self.row("planted/value+42"))
        with unittest.mock.patch.dict("os.environ", {"PLANTED_TOKEN": "planted/value+42"}), \
                unittest.mock.patch.object(run, "load_tasks", lambda: [self.task]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(regrade.main([str(path), "--tasks", "t"]), 0)
        self.assertNotIn("planted/value+42", path.read_text(encoding="utf-8"))
        self.assertIn("graded_before", path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
