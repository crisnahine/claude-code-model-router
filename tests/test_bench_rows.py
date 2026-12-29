"""Tests for bench/rowfile.py. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))
import rowfile  # noqa: E402


def row(task="a", verdict="pass", **extra):
    return {"task": task, "task_revision": 1, "config": "x", "grade": {"verdict": verdict}, "schema": rowfile.SCHEMA, **extra}


class Files(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "results" / "r.jsonl"

    def write(self, *lines: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")

    def refused(self, said: str) -> None:
        with self.assertRaises(rowfile.RowError) as caught:
            rowfile.read(self.path)
        self.assertTrue(str(caught.exception).startswith(f"{self.path}:{said}"), caught.exception)

    def test_appended_rows_read_back_in_order_one_line_each_with_sorted_keys(self):
        rows = [row("b", config="é"), row()]
        for one in rows:
            rowfile.append(self.path, one)
        self.assertEqual(self.path.read_text(encoding="ascii"), "".join(json.dumps(one, sort_keys=True) + "\n" for one in rows))
        self.assertEqual(rowfile.read(self.path), rows)

    def test_a_name_that_leads_out_of_its_folder_is_refused(self):
        work = self.path.parent / "work"
        (work / "sub").mkdir(parents=True)
        (self.path.parent / "mine.txt").write_text("mine", encoding="utf-8")
        names = [str(self.path.parent / "mine.txt"), "../mine.txt", "sub/../../mine.txt", "sub/..", "/etc/hosts", "C:/mine.txt", "C:mine.txt",
                 "..\\mine.txt", "sub\\mine.txt", "\\\\host\\share\\mine.txt", "//host/share/mine.txt", "", ".", "a\0b", None, 3]
        for name in names:
            for kept in ({"removed": [name], "files": {}}, {"removed": [], "files": {name: "taken"}}):
                with self.subTest(kept=kept), self.assertRaisesRegex(rowfile.RowError, "no path inside its folder"):
                    rowfile.lay_out(kept, work)
        self.assertEqual((self.path.parent / "mine.txt").read_text(encoding="utf-8"), "mine")
        self.assertEqual([p.name for p in work.rglob("*")], ["sub"])
        self.assertEqual(rowfile.inside(work, "./sub//a b.txt"), work / "sub" / "a b.txt")

    @unittest.skipIf(sys.platform == "win32", "a link needs a right of its own there")
    def test_a_name_that_goes_through_a_link_is_refused(self):
        work, out = self.path.parent / "work", self.path.parent / "out"
        for folder in (work, out):
            folder.mkdir(parents=True)
        (out / "mine.txt").write_text("mine", encoding="utf-8")
        (work / "folder").symlink_to(out)
        (work / "file.txt").symlink_to(out / "mine.txt")
        for name in ("folder/mine.txt", "folder", "file.txt"):
            for kept in ({"removed": [name], "files": {}}, {"removed": [], "files": {name: "taken"}}):
                with self.subTest(kept=kept), self.assertRaises(rowfile.RowError):
                    rowfile.lay_out(kept, work)
        self.assertEqual((out / "mine.txt").read_text(encoding="utf-8"), "mine")

    def test_a_blank_line_holds_no_row(self):
        self.write("", "  ", json.dumps(row()), "")
        self.assertEqual(rowfile.read(self.path), [row()])

    def test_a_line_that_is_not_json_is_refused_with_its_file_and_line(self):
        self.write(json.dumps(row()), "", "{torn")
        self.refused("3: not a JSON line (")

    def test_a_row_of_another_format_is_refused_with_its_file_and_line(self):
        for bad in (row(schema=3), row(schema=5), row(schema=None), {}, [1]):
            with self.subTest(bad=bad):
                self.write(json.dumps(row()), json.dumps(bad))
                self.refused(f"2: not a row of format {rowfile.SCHEMA}")

    def test_a_row_appended_after_a_torn_line_starts_its_own_line(self):
        good = json.dumps(row(), sort_keys=True)
        self.path.parent.mkdir(parents=True)
        self.path.write_text(good + '\n{"task": "a", "con', encoding="utf-8")
        rowfile.append(self.path, row())
        self.assertEqual(self.path.read_text(encoding="utf-8").splitlines(), [good, '{"task": "a", "con', good])

    @unittest.skipIf(sys.platform == "win32", "the bench runs on macOS, Linux and WSL2 alone")
    def test_one_process_at_a_time_holds_a_file_and_its_end_of_any_kind_frees_it(self):
        self.path.parent.mkdir(parents=True)
        code = ("import sys, time; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import rowfile; "
                "held = rowfile.lock(Path(sys.argv[2])); print('held', flush=True); time.sleep(600)")
        other = subprocess.Popen([sys.executable, "-c", code, str(ROOT / "bench"), str(self.path)], stdout=subprocess.PIPE, text=True)
        self.addCleanup(other.stdout.close)
        self.assertEqual(other.stdout.readline(), "held\n")
        self.assertRaises(BlockingIOError, rowfile.lock, self.path)
        rowfile.lock(self.path.with_name("other.jsonl")).close()
        other.kill()
        other.wait()
        with rowfile.lock(self.path):
            self.assertRaises(BlockingIOError, rowfile.lock, self.path)
        rowfile.lock(self.path).close()


class Split(unittest.TestCase):
    def test_each_row_lands_in_one_list_in_order(self):
        tasks = [{"id": "a", "revision": 2}, {"id": "b", "revision": 1}]
        current, other, unlisted = row(task_revision=2), row("b", "fail"), row("z")
        stale, stale_broken = row(), row(verdict="broken")
        broken, stopped = row(verdict="broken", task_revision=2), row(verdict="stopped", task_revision=2)
        self.assertEqual(rowfile.split([stale, current, broken, stale_broken, other, stopped, unlisted], tasks),
                         ([current, other, unlisted], [stale, stale_broken], [broken, stopped]))


if __name__ == "__main__":
    unittest.main()
