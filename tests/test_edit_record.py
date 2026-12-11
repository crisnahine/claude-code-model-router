"""The record of a session's agents' unchecked edits, through its own interface: each question on small records, junk
in any key, and each write."""
from __future__ import annotations

import unittest

from support import Sandbox, store
from modelrouter import edit_record
from modelrouter.edit_record import EditRecord

DAY = 86400


class Questions(unittest.TestCase):
    def test_unchecked_is_an_edit_after_the_last_check_or_ask(self):
        for entry, unchecked in (({}, False), ({"edited_at": 5}, True), ({"edited_at": 5, "verified_at": 5}, False),
                                 ({"edited_at": 5, "verified_at": 9}, False), ({"verified_at": 9}, False)):
            self.assertIs(EditRecord(entry).unchecked(), unchecked, entry)

    def test_an_older_record_marks_the_sessions_own_edit_with_by_agent_false_and_it_is_no_agent_edit(self):
        self.assertFalse(EditRecord({"edited_at": 5, "by_agent": False}).unchecked())
        self.assertEqual(EditRecord({"edited_at": 5, "by_agent": False}).edited_at, 0)
        self.assertTrue(EditRecord({"edited_at": 5, "by_agent": True}).unchecked())

    def test_agent_work_unwarned_also_waits_past_the_early_line(self):
        base = {"edited_at": 5, "verified_at": 1}
        for early, unwarned in ((None, True), (4, True), (5, False), (9, False), ("junk", True)):
            entry = base if early is None else {**base, "early_at": early}
            self.assertIs(EditRecord(entry).agent_work_unwarned(), unwarned, entry)

    def test_a_shell_write_counts_per_file_unless_checked_or_written_while_a_check_ran(self):
        record = EditRecord({"verified_at": 10})
        self.assertEqual(record.newest_shell_write(0.0, [5, 12, 20], lambda at: at == 20), 12)
        self.assertEqual(record.newest_shell_write(3.0, [5, 9], lambda at: False), 3.0)
        self.assertEqual(record.newest_shell_write(0.0, [], lambda at: False), 0.0)

    def test_a_scan_mark_is_found_for_the_same_agent_and_latest_call(self):
        record = EditRecord({"scanned": [["a1", 4.0, 7.5], ["a2", 4.0, 0.0], ["a1", 3.0, 1.0]]})
        self.assertEqual(record.scan_found("a1", 4.0), 7.5)
        self.assertEqual(record.scan_found("a1", 3.0), 1.0)
        self.assertEqual(record.scan_found("a2", 4.0), 0.0)
        self.assertIsNone(record.scan_found("a1", 5.0))
        self.assertIsNone(record.scan_found("a3", 4.0))


class Junk(unittest.TestCase):
    JUNK = (None, "x", 3, 2.5, True, {"a": 1}, [None, "x", 1])

    def test_junk_in_any_list_key_reads_as_empty_or_is_left_out(self):
        for value in self.JUNK:
            record = EditRecord({"tool_wrote": value, "scanned": value, "asked": value, "tell": value, "switched": value})
            self.assertEqual(record.tool_writes(), [])
            self.assertEqual(record.scans(), [])
            self.assertEqual(record.noted_agents(), ["x"] if isinstance(value, list) else [])
            self.assertEqual(record.waiting(), ["x"] if isinstance(value, list) else [])
            self.assertEqual(record.switches(), ["x"] if isinstance(value, list) else [])

    def test_only_well_formed_items_are_kept(self):
        record = EditRecord({"tool_wrote": [[1.5, 3], [1, "3"], [1], [1, 2, 3], "1,2"],
                             "scanned": [["a1", 1.0, 2.0], ["a1", 1.0, "2"], ["a1", 1.0], "a1"],
                             "asked": ["a1", 2, None], "tell": ["one", {"line": "two"}],
                             "switched": ["three", 4]})
        self.assertEqual(record.tool_writes(), [[1.5, 3]])
        self.assertEqual(record.scans(), [["a1", 1.0, 2.0]])
        self.assertEqual(record.noted_agents(), ["a1"])
        self.assertEqual((record.waiting(), record.switches()), (["one"], ["three"]))

    def test_a_time_that_is_junk_or_missing_reads_as_zero(self):
        for value in (None, "5", float("nan"), float("inf"), True, [5]):
            record = EditRecord({"edited_at": value, "verified_at": value, "early_at": value})
            self.assertEqual((record.edited_at, record.checked_or_asked_at), (0, 0))
            self.assertFalse(record.unchecked())
            self.assertFalse(record.agent_work_unwarned())
        self.assertTrue(EditRecord({"edited_at": 5, "verified_at": "9"}).unchecked())


class Writes(Sandbox):
    def stored(self, session_id: str = "s1") -> dict:
        entry = store.load_entry("edits", session_id)
        entry.pop("_at", None)
        return entry

    def test_only_an_agents_tool_edit_is_timed_and_every_tool_write_is_kept(self):
        edit_record.note_tool_edit("s1", True, [[1.0, 2]])
        self.advance(1)
        edit_record.note_tool_edit("s1", False, [[3.0, 4]])
        self.assertEqual(self.stored(), {"edited_at": self.clock - 1, "tool_wrote": [[1.0, 2], [3.0, 4]]})
        edit_record.note_tool_edit("s2", False, [])
        self.assertFalse(edit_record.load("s2").unchecked())

    def test_an_agents_write_clears_a_by_agent_false_left_by_an_older_record(self):
        store.save_entry("edits", "s1", {"edited_at": 5.0, "by_agent": False})
        edit_record.note_shell_edit("s1", 9.0)
        self.assertEqual(self.stored("s1"), {"edited_at": 9.0})
        self.assertTrue(edit_record.load("s1").unchecked())
        store.save_entry("edits", "s2", {"edited_at": 5.0, "by_agent": False})
        edit_record.note_tool_edit("s2", True, [])
        self.assertTrue(edit_record.load("s2").unchecked())
        self.assertNotIn("by_agent", self.stored("s2"))

    def test_tool_writes_keep_the_latest_hundred(self):
        for n in range(105):
            edit_record.note_tool_edit("s1", False, [[float(n), n]])
        writes = self.stored()["tool_wrote"]
        self.assertEqual((len(writes), writes[0], writes[-1]), (100, [5.0, 5], [104.0, 104]))

    def test_shell_edits_and_reviewer_checks_never_move_a_time_back(self):
        edit_record.note_shell_edit("s1", 50.0)
        edit_record.note_shell_edit("s1", 40.0)
        edit_record.note_checked_up_to("s1", 45.0)
        edit_record.note_checked_up_to("s1", 30.0)
        self.assertEqual(self.stored(), {"edited_at": 50.0, "verified_at": 45.0})

    def test_a_scan_mark_replaces_the_agents_last_one(self):
        edit_record.keep_scan("s1", "a1", 1.0, 0.0)
        edit_record.keep_scan("s1", "a2", 1.0, 5.0)
        edit_record.keep_scan("s1", "a1", 2.0, 3.0)
        self.assertEqual(self.stored()["scanned"], [["a2", 1.0, 5.0], ["a1", 2.0, 3.0]])
        self.assertEqual(edit_record.load("s1").scan_found("a1", 2.0), 3.0)

    def test_a_note_is_told_once(self):
        self.assertTrue(edit_record.keep_note("s1", "a1", "first"))
        self.assertTrue(edit_record.keep_note("s1", "a2", "second"))
        self.assertEqual(edit_record.load("s1").noted_agents(), ["a1", "a2"])
        self.assertEqual(edit_record.take_notes("s1"), "first second")
        self.assertIsNone(edit_record.take_notes("s1"))
        self.assertEqual(edit_record.load("s1").noted_agents(), ["a1", "a2"])

    def test_a_line_about_a_switch_is_kept_apart_and_told_once_whatever_the_shell_notes_do(self):
        edit_record.keep_note("s1", "a1", "shell")
        self.assertTrue(edit_record.keep_line("s1", "switch"))
        self.assertTrue(edit_record.keep_line("s1", "switch"))
        self.assertEqual((edit_record.load("s1").waiting(), edit_record.load("s1").switches()), (["shell"], ["switch"]))
        self.assertEqual(edit_record.take_notes("s1", shell=False), "switch")
        self.assertEqual(edit_record.load("s1").waiting(), ["shell"])
        self.assertIsNone(edit_record.take_notes("s1", shell=False))
        self.assertEqual(edit_record.take_notes("s1"), "shell")
        edit_record.keep_line("s1", "again")
        edit_record.keep_note("s1", "a2", "later")
        self.assertEqual(edit_record.take_notes("s1"), "later again")

    def test_waiting_notes_keep_the_newest_that_fit(self):
        long = "x" * (edit_record.TELL_CHARS - 10)
        self.assertEqual(edit_record.newest_that_fit(["a" * 20, long, "b" * 5]), [long, "b" * 5])

    def test_the_shell_notes_and_the_switch_lines_fit_in_one_budget_together(self):
        half = "x" * (edit_record.TELL_CHARS // 2 + 100)
        edit_record.keep_note("s1", "a1", half)
        edit_record.keep_line("s1", "y" * len(half))
        self.assertEqual(edit_record.take_notes("s1"), "y" * len(half))
        edit_record.keep_line("s1", "y" * len(half))
        edit_record.keep_note("s1", "a2", half)
        self.assertEqual(edit_record.take_notes("s1"), "y" * len(half))
        edit_record.keep_line("s1", "s" * 330)
        for n in range(11):
            edit_record.keep_note("s1", f"b{n}", "z" * 540)
        told = edit_record.take_notes("s1")
        self.assertIn("s" * 330, told)
        self.assertLessEqual(len(told), edit_record.TELL_CHARS + 20)
        edit_record.keep_note("s1", "a3", "shell")
        edit_record.keep_line("s1", "switch")
        self.assertEqual(edit_record.take_notes("s1"), "shell switch")

    def test_the_early_line_is_marked_no_earlier_than_now(self):
        self.assertTrue(edit_record.note_early_line("s1", self.clock + 5))
        self.assertEqual(self.stored()["early_at"], self.clock + 5)
        self.assertTrue(edit_record.note_early_line("s1", 1.0))
        self.assertEqual(self.stored()["early_at"], self.clock)

    def test_a_write_without_a_session_saves_nothing(self):
        self.assertFalse(edit_record.keep_note(None, "a1", "note"))
        self.assertFalse(edit_record.note_early_line(None, 1.0))
        self.assertIsNone(edit_record.take_notes(None))

    def test_every_write_drops_a_session_a_month_unwritten(self):
        writes = (lambda: edit_record.note_tool_edit("s1", False, []), lambda: edit_record.note_shell_edit("s1", 1.0),
                  lambda: edit_record.note_checked_up_to("s1", 1.0), lambda: edit_record.note_checked_or_asked("s1"),
                  lambda: edit_record.keep_scan("s1", "a1", 1.0, 0.0), lambda: edit_record.keep_note("s1", "a1", "n"),
                  lambda: edit_record.keep_line("s1", "switch"), lambda: edit_record.take_notes("s1"),
                  lambda: edit_record.note_early_line("s1", 1.0))
        for n, write in enumerate(writes):
            with self.subTest(n=n):
                with self.clock_at(self.clock - 31 * DAY):
                    edit_record.note_tool_edit("old", False, [])
                    edit_record.keep_note("s1", "a0", "waiting")  # so taking the notes writes
                write()
                self.assertEqual(store.load_entry("edits", "old"), {})
                self.assertTrue(store.load_entry("edits", "s1"))
                store.drop_entry("edits", "s1")


if __name__ == "__main__":
    unittest.main()
