"""The Stop check's reader of an agent's transcript, at the edge of each cut-off on both sides: when a brief counts, which
tools read, how far before an edit a check may start, how a PowerShell command, a reviewer's name and
background work read, and how many notes fit."""
from __future__ import annotations

import datetime
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from support import Sandbox, gates
from modelrouter import edit_record

SINCE = 4_070_908_900.0  # 2099-01-01, a little past midnight


def iso(at: float) -> str:
    return datetime.datetime.fromtimestamp(at, datetime.timezone.utc).isoformat()


def call(name: str, at: float, command: str | None = None, tool_id: str = "toolu_1") -> str:
    block = {"type": "tool_use", "id": tool_id, "name": name, "input": {"command": command} if command else {}}
    return json.dumps({"type": "assistant", "timestamp": iso(at), "message": {"role": "assistant", "content": [block]}})


def result(tool_id: str, at: float, text: str = "Exit code 1\n1 failed") -> str:
    block = {"type": "tool_result", "tool_use_id": tool_id, "is_error": text.startswith("Exit"), "content": text}
    return json.dumps({"type": "user", "timestamp": iso(at), "message": {"role": "user", "content": [block]}})


def briefing(at: float) -> str:
    return json.dumps({"type": "user", "timestamp": iso(at), "origin": {"kind": "coordinator"}})


def tail(*rows: str) -> str:
    return "".join(row + "\n" for row in rows)


class ToldAt(unittest.TestCase):
    def test_a_briefing_exactly_at_the_cut_counts_and_one_before_it_does_not(self):
        text = tail(briefing(SINCE - 0.001), briefing(SINCE))
        self.assertEqual(gates._told_at(text, SINCE, float("inf")), SINCE)
        self.assertEqual(gates._told_at(tail(briefing(SINCE - 0.001)), SINCE, float("inf")), float("inf"))

    def test_the_first_briefing_after_the_cut_wins_over_a_later_one(self):
        text = tail(briefing(SINCE + 9), briefing(SINCE + 2), briefing(SINCE - 4))
        self.assertEqual(gates._told_at(text, SINCE, float("inf")), SINCE + 2)

    def test_the_agents_own_start_counts_when_it_is_the_first_after_the_cut(self):
        text = tail(briefing(SINCE + 9))
        self.assertEqual(gates._told_at(text, SINCE, SINCE + 3), SINCE + 3)
        self.assertEqual(gates._told_at(text, SINCE, SINCE + 12), SINCE + 9)
        self.assertEqual(gates._told_at(text, SINCE, SINCE - 1), SINCE + 9)  # a start before the cut is no brief

    def test_no_briefing_and_no_start_after_the_cut_is_never(self):
        for text in (None, "", tail(briefing(SINCE - 1))):
            with self.subTest(text=text):
                self.assertEqual(gates._told_at(text, SINCE, SINCE - 1), float("inf"))


class ReadSince(unittest.TestCase):
    def test_a_read_grep_or_glob_at_or_after_the_cut_counts(self):
        for name in ("Read", "Grep", "Glob"):
            with self.subTest(name=name):
                self.assertTrue(gates._read_since(tail(call(name, SINCE)), SINCE))
                self.assertTrue(gates._read_since(tail(call(name, SINCE + 30)), SINCE))
                self.assertFalse(gates._read_since(tail(call(name, SINCE - 0.001)), SINCE))

    def test_a_write_or_a_command_is_no_read(self):
        for name in ("Edit", "Write", "Bash", "NotebookEdit", "Agent"):
            with self.subTest(name=name):
                self.assertFalse(gates._read_since(tail(call(name, SINCE + 1, "ls")), SINCE))

    def test_one_read_among_other_calls_counts(self):
        self.assertTrue(gates._read_since(tail(call("Edit", SINCE + 1, tool_id="a"), call("Grep", SINCE + 2, tool_id="b")), SINCE))
        self.assertFalse(gates._read_since(None, SINCE))


class CheckStart(Sandbox):
    def started(self, text: str, since: float = SINCE) -> float:
        hook = {"cwd": str(self.project), "session_id": "s1", "agent_id": "a1"}
        return gates._one_run(lambda: gates._check_started_in(hook, text, since))()

    def test_a_check_may_start_5_seconds_before_the_cut_and_no_earlier(self):
        self.assertEqual(gates._SAME_MESSAGE_SLACK, 5)
        at_edge, past_edge = SINCE - 5.0, SINCE - 5.001
        self.assertEqual(self.started(tail(call("Bash", at_edge, "pytest -q"))), at_edge)
        self.assertEqual(self.started(tail(call("Bash", past_edge, "pytest -q"))), 0.0)

    def test_within_the_5_seconds_a_check_whose_result_came_before_the_edits_call_does_not_cover_the_edit(self):
        check = call("Bash", SINCE - 3, "pytest -q", "c")
        edit = lambda at, name="Edit": call(name, at, tool_id="e")
        for shown, text, counts in (
                ("failed, then fixed", tail(check, result("c", SINCE - 2), edit(SINCE - 0.1), result("e", SINCE + 0.1)), False),
                ("written with another tool", tail(check, result("c", SINCE - 2), edit(SINCE - 0.1, "NotebookEdit"), result("e", SINCE + 0.1)), False),
                ("the edit's own result not written yet", tail(check, result("c", SINCE - 2), edit(SINCE - 0.1)), False),
                ("an edit by another agent, whose call is not here", tail(check, result("c", SINCE - 2)), False),
                ("another agent's edit, after one of this agent's own", tail(edit(SINCE - 60), result("e", SINCE - 59), check, result("c", SINCE - 2)), False),
                ("one message", tail(check, edit(SINCE - 3), result("c", SINCE - 1), result("e", SINCE + 0.1)), True),
                ("one message, the edit first", tail(edit(SINCE - 3.01), check, result("e", SINCE + 0.1), result("c", SINCE + 9)), True),
                ("still running when the edit was made", tail(check, edit(SINCE - 0.1), result("e", SINCE + 0.1), result("c", SINCE + 4)), True),
                ("no result yet", tail(check, edit(SINCE - 0.1), result("e", SINCE + 0.1)), True),
                ("another agent's edit while it ran", tail(check, result("c", SINCE + 4)), True)):
            with self.subTest(shown=shown):
                self.assertEqual(self.started(text), SINCE - 3 if counts else 0.0)

    def test_a_quick_check_in_one_message_with_the_edit_counts_though_its_result_came_before_the_edits_block(self):
        def said(row: str, message: str) -> str:
            row = json.loads(row)
            row["message"]["id"] = message
            return json.dumps(row)
        for edits_message, counts in (("msg_1", True), ("msg_2", False)):
            text = tail(said(call("Bash", SINCE - 3, "ruff check .", "c"), "msg_1"), result("c", SINCE - 2.8, "All checks passed!"),
                        said(call("Edit", SINCE - 0.1, tool_id="e"), edits_message), result("e", SINCE + 0.1))
            with self.subTest(edits_message=edits_message):
                self.assertEqual(self.started(text), SINCE - 3 if counts else 0.0)

    def test_an_older_check_dropped_for_its_early_result_leaves_a_later_one_counted(self):
        text = tail(call("Bash", SINCE - 4, "pytest -q", "a"), result("a", SINCE - 3), call("Edit", SINCE - 1, tool_id="e"),
                    result("e", SINCE + 0.1), call("Bash", SINCE + 2, "pytest -q", "b"), result("b", SINCE + 3))
        self.assertEqual(self.started(text), SINCE + 2)

    def test_a_check_after_a_shell_write_counts_however_soon_it_ends(self):
        shell = gates._Shell(tail(call("Bash", SINCE + 1, "pytest -q", "a"), result("a", SINCE + 2)), {"a": (SINCE + 1, SINCE + 2)}, ["a"],
                             SINCE, [], True, SINCE - 9, 0.0, 0.0, None, None)
        hook = {"cwd": str(self.project), "session_id": "s1", "agent_id": "a1"}
        self.assertEqual(gates._wrote_unchecked(hook, shell), 0.0)
        early = shell._replace(tail=tail(call("Bash", SINCE - 1, "pytest -q", "a"), result("a", SINCE + 2)))
        self.assertEqual(gates._wrote_unchecked(hook, early), SINCE)

    def test_a_check_at_the_cut_or_after_it_counts_and_a_command_that_checks_nothing_does_not(self):
        self.assertEqual(self.started(tail(call("Bash", SINCE, "pytest -q"))), SINCE)
        self.assertEqual(self.started(tail(call("Bash", SINCE + 40, "pytest -q"))), SINCE + 40)
        self.assertEqual(self.started(tail(call("Bash", SINCE + 1, "ls -la"))), 0.0)

    def test_the_newest_check_is_the_one_found(self):
        text = tail(call("Bash", SINCE + 1, "pytest -q", "a"), call("Bash", SINCE + 2, "ls", "b"),
                    call("Bash", SINCE + 3, "ruff check .", "c"))
        self.assertEqual(self.started(text), SINCE + 3)


    def test_a_call_with_an_empty_id_and_a_missing_tool_reads_without_raising_and_counts_as_no_check(self):
        missing = {"type": "user", "timestamp": iso(SINCE + 2), "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "", "is_error": True,
             "content": "Exit code 127\nbash: line 1: pytest: command not found"}]}}
        self.assertEqual(self.started(tail(call("Bash", SINCE + 1, "pytest -q", ""), json.dumps(missing))), 0.0)


class CallsAndTasks(unittest.TestCase):
    def test_a_backslash_in_a_powershell_command_reads_as_a_slash(self):
        block = {"name": "PowerShell", "input": {"command": "cd web\\app"}}
        self.assertEqual(gates._slashed(block)["input"]["command"], "cd web/app")
        self.assertEqual(gates._slashed({"name": "Bash", "input": {"command": "cd web\\app"}})["input"]["command"], "cd web\\app")
        self.assertIs(gates._slashed({"name": "PowerShell", "input": {"command": 5}})["input"]["command"], 5)

    def test_a_reviewer_is_an_agent_whose_own_name_says_it_reviews(self):
        for kind, reviews in (("model-router:reviewer", True), ("code-reviewer", True), ("review", True),
                              ("preview", False), ("model-router:implementer", False), (None, False), (5, False)):
            with self.subTest(kind=kind):
                self.assertIs(gates._reviews(kind), reviews)

    def test_a_shell_or_a_monitor_alone_is_no_work_left_running(self):
        for tasks, running in (([{"type": "shell"}, {"type": "monitor"}], False), ([{"type": "agent"}], True),
                               ([{"type": "shell"}, {"type": "workflow"}], True), ([{"type": "later"}], True),
                               ([{}], True), (["junk", None], False), (None, False), (5, False), (2.5, False),
                               (True, False), ("agent", False), ({"type": "agent"}, False)):
            with self.subTest(tasks=tasks):
                self.assertIs(gates.still_running({"background_tasks": tasks}), running)


class Started(unittest.TestCase):
    def started(self, row: dict) -> float:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "agent.jsonl"
            path.write_text(json.dumps(row) + "\n" + json.dumps({"timestamp": iso(SINCE + 50)}) + "\n", encoding="utf-8")
            return gates._started(str(path))

    def test_a_brief_longer_than_the_first_read_still_gives_the_start_stamp(self):
        for size in (1_000, 200_000, 300_000, 3_000_000):
            with self.subTest(size=size):
                row = {"type": "user", "message": {"role": "user", "content": "x" * size}, "timestamp": iso(SINCE)}
                self.assertAlmostEqual(self.started(row), SINCE, places=2)

    def test_a_first_row_with_no_stamp_gives_the_next_rows(self):
        self.assertAlmostEqual(self.started({"type": "summary", "summary": "x" * 300_000}), SINCE + 50, places=2)

    def test_no_stamp_in_a_row_past_the_cap_reads_as_0(self):
        with mock.patch.object(gates, "_STAMP_READ", 100_000):
            self.assertEqual(self.started({"type": "summary", "summary": "x" * 300_000}), 0.0)


class Notes(unittest.TestCase):
    def test_lines_that_fill_the_limit_exactly_are_all_kept_and_one_character_more_drops_the_oldest(self):
        half = edit_record.TELL_CHARS // 2
        both = ["a" * half, "b" * half]
        self.assertEqual(edit_record.newest_that_fit(both), both)
        over = ["a" * half, "b" * (half + 1)]
        self.assertEqual(edit_record.newest_that_fit(over), [over[1]])
        self.assertEqual(edit_record.newest_that_fit([]), [])
        self.assertEqual(edit_record.newest_that_fit(["c" * (edit_record.TELL_CHARS + 1)]), [])

    def test_the_newest_lines_stay_in_their_order(self):
        lines = [f"{n}" * 2000 for n in range(5)]
        self.assertEqual(edit_record.newest_that_fit(lines), lines[2:])


class Junk(unittest.TestCase):
    def test_a_check_time_that_is_no_number_reads_as_never(self):
        for junk in (None, "x", "5", True, [5], {"a": 5}, float("nan"), float("inf")):
            with self.subTest(junk=junk):
                self.assertEqual(edit_record.EditRecord({"verified_at": junk}).checked_or_asked_at, 0)
        self.assertEqual(edit_record.EditRecord({"verified_at": 7.5}).checked_or_asked_at, 7.5)


if __name__ == "__main__":
    unittest.main()
