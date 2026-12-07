"""Tests for bench/rowfile.py. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))
import rowfile  # noqa: E402


def row(task="a", verdict="pass", **extra):
    return {"task": task, "config": "x", "grade": {"verdict": verdict}, "schema": rowfile.SCHEMA, **extra}


class Files(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "results" / "r.jsonl"

    def write(self, *lines: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes("".join(line + "\n" for line in lines).encode("utf-8"))

    def test_appended_rows_read_back_in_order_one_line_each_with_sorted_keys(self):
        rowfile.append(self.path, {"task": "b", "config": "é", "schema": 3})
        rowfile.append(self.path, row())
        self.assertEqual(self.path.read_bytes(),
                         b'{"config": "\\u00e9", "schema": 3, "task": "b"}\n'
                         b'{"config": "x", "grade": {"verdict": "pass"}, "schema": 3, "task": "a"}\n')
        self.assertEqual(rowfile.read(self.path, check_schema=True), [{"task": "b", "config": "é", "schema": 3}, row()])

    def test_a_file_with_crlf_line_ends_reads_back_the_same_rows_with_the_same_line_numbers(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lf = b'{"config": "x", "schema": 3, "task": "a"}\n\n{"config": "x", "schema": 3, "task": "b"}\n'
        self.path.write_bytes(lf)
        rows = rowfile.read(self.path, check_schema=True)
        self.path.write_bytes(lf.replace(b"\n", b"\r\n"))
        self.assertEqual(rowfile.read(self.path, check_schema=True), rows)
        self.path.write_bytes(b'{"config": "x", "schema": 3, "task": "a"}\r\n\r\n{torn\r\n')
        with self.assertRaises(rowfile.RowError) as caught:
            rowfile.read(self.path, check_schema=True)
        self.assertTrue(str(caught.exception).startswith(f"{self.path}:3: not a JSON line ("))

    def test_an_empty_file_or_blank_lines_hold_no_rows(self):
        self.write()
        self.assertEqual(rowfile.read(self.path, check_schema=True), [])
        self.write("", "  ", json.dumps(row()), "")
        self.assertEqual(rowfile.read(self.path, check_schema=True), [row()])

    def test_a_line_that_is_not_json_is_refused_with_its_file_and_line(self):
        self.write(json.dumps(row()), "", "{torn")
        for check in (True, False):
            with self.assertRaises(rowfile.RowError) as caught:
                rowfile.read(self.path, check_schema=check)
            self.assertTrue(str(caught.exception).startswith(f"{self.path}:3: not a JSON line ("))
            self.assertIsInstance(caught.exception, ValueError)

    def test_a_row_with_no_or_an_older_schema_is_refused_only_when_checked(self):
        for name, bad in (("missing", {"task": "a"}), ("2", dict(row(), schema=2)), ("3", dict(row(), schema="3")),
                          ("missing", dict(row(), schema=None))):
            with self.subTest(bad=bad):
                self.write(json.dumps(row()), json.dumps(bad))
                with self.assertRaises(rowfile.RowError) as caught:
                    rowfile.read(self.path, check_schema=True)
                self.assertIn(f"{self.path}:2: row schema {name}, below {rowfile.SCHEMA}", str(caught.exception))
                self.assertEqual(rowfile.read(self.path, check_schema=False), [row(), bad])

    def test_a_line_that_is_not_a_json_object_is_refused_with_its_file_and_line(self):
        for bad in ("[1]", '"text"', "3", "null"):
            with self.subTest(bad=bad):
                self.write(json.dumps(row()), bad)
                for check in (True, False):
                    with self.assertRaises(rowfile.RowError) as caught:
                        rowfile.read(self.path, check_schema=check)
                    self.assertEqual(str(caught.exception), f"{self.path}:2: not a JSON object")

    def test_a_task_revision_that_is_not_an_integer_is_refused_with_its_file_and_line(self):
        for bad in (b"null", b'"2"', b"1.5", b"2.0", b"true", b"false"):
            with self.subTest(bad=bad):
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.path.write_bytes(json.dumps(row()).encode("utf-8") + b'\n{"task": "a", "schema": 3, '
                                      b'"task_revision": ' + bad + b"}\n")
                for check in (True, False):
                    with self.assertRaises(rowfile.RowError) as caught:
                        rowfile.read(self.path, check_schema=check)
                    self.assertEqual(str(caught.exception),
                                     f"{self.path}:2: task_revision {bad.decode()} is not an integer")

    def test_a_row_with_no_task_name_or_a_task_that_is_not_a_string_is_refused_with_its_file_and_line(self):
        for bad, message in ((b"{}", "no task name"), (b'{"task": ""}', "no task name"),
                             (b'{"task": null}', "task is not a string"),
                             (b'{"task": 3}', "task is not a string"), (b'{"task": ["a"]}', "task is not a string")):
            with self.subTest(bad=bad):
                self.path.parent.mkdir(parents=True, exist_ok=True)
                self.path.write_bytes(json.dumps(row()).encode("utf-8") + b"\n" + bad + b"\n")
                for check in (True, False):
                    with self.assertRaises(rowfile.RowError) as caught:
                        rowfile.read(self.path, check_schema=check)
                    self.assertEqual(str(caught.exception), f"{self.path}:2: {message}")

    def test_a_file_that_is_not_utf8_is_refused_with_its_file_and_line(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(json.dumps(row()).encode("utf-8") + b"\n{\"task\": \"\xff\"}\n")
        for check in (True, False):
            with self.assertRaises(rowfile.RowError) as caught:
                rowfile.read(self.path, check_schema=check)
            self.assertEqual(str(caught.exception), f"{self.path}:2: not UTF-8 text")

    def test_a_row_appended_after_a_torn_line_starts_its_own_line(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(b"")
        rowfile.append(self.path, row())
        self.assertEqual(self.path.read_bytes(), json.dumps(row(), sort_keys=True).encode("utf-8") + b"\n")
        good = json.dumps(row()).encode("utf-8") + b"\n"
        self.path.write_bytes(good + b'{"task": "a", "con')
        rowfile.append(self.path, row())
        self.assertEqual(self.path.read_bytes(),
                         good + b'{"task": "a", "con\n' + json.dumps(row(), sort_keys=True).encode("utf-8") + b"\n")
        with self.assertRaises(rowfile.RowError) as caught:
            rowfile.read(self.path, check_schema=True)
        self.assertTrue(str(caught.exception).startswith(f"{self.path}:2: not a JSON line ("))

    def test_a_leading_byte_order_mark_is_read_past(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_bytes(b"\xef\xbb\xbf" + json.dumps(row()).encode("utf-8") + b"\n")
        self.assertEqual(rowfile.read(self.path, check_schema=True), [row()])
        self.path.write_bytes(b"\xef\xbb\xbf" + json.dumps(row()).encode("utf-8") + b"\n{\"task\": \"\xff\"}\n")
        with self.assertRaises(rowfile.RowError) as caught:
            rowfile.read(self.path, check_schema=True)
        self.assertEqual(str(caught.exception), f"{self.path}:2: not UTF-8 text")

    def test_a_missing_file_raises(self):
        with self.assertRaises(OSError):
            rowfile.read(self.path, check_schema=False)


class Split(unittest.TestCase):
    tasks = [{"id": "a", "revision": 2}, {"id": "b"}]

    def test_each_row_lands_in_one_list_in_order(self):
        current, other = row(task_revision=2), row(task="b", verdict="fail", task_revision=1)
        stale, stale_broken = row(task_revision=1), row(verdict="broken", task_revision=1)
        broken, stopped = row(verdict="broken", task_revision=2), row(verdict="stopped", task_revision=2)
        every = [stale, current, broken, stale_broken, other, stopped]
        counted, old, aside = rowfile.split(every, self.tasks)
        self.assertEqual(counted, [current, other])
        self.assertEqual(old, [stale, stale_broken])
        self.assertEqual(aside, [broken, stopped])
        self.assertTrue(all(a is b for a, b in zip(counted + old + aside, [current, other, stale, stale_broken,
                                                                            broken, stopped])))

    def test_a_row_with_no_task_revision_is_on_revision_1(self):
        bare = row()
        self.assertEqual(rowfile.split([bare], self.tasks), ([], [bare], []))
        self.assertEqual(rowfile.split([dict(bare, task="b")], self.tasks), ([dict(bare, task="b")], [], []))

    def test_a_task_not_listed_or_a_row_with_no_grade_counts(self):
        unknown, ungraded = row(task="z", task_revision=1), {"task": "a", "task_revision": 2}
        self.assertEqual(rowfile.split([unknown, ungraded], self.tasks), ([unknown, ungraded], [], []))

    def test_no_rows_split_into_three_empty_lists(self):
        self.assertEqual(rowfile.split([], self.tasks), ([], [], []))


if __name__ == "__main__":
    unittest.main()
