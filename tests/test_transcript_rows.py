"""The rows of a transcript's tail: each parsed once, only when asked for, with Claude Code's row format read in one place."""
from __future__ import annotations

import json
from unittest import mock

from support import Sandbox, gates, store
from modelrouter import transcript

AT = "2099-01-01T00:00:00Z"
LATER = "2099-01-01T00:00:05Z"


def bash(command: str, call: str | None = "toolu_1", at: str = AT) -> dict:
    block = {"type": "tool_use", "name": "Bash", "input": {"command": command}, **({"id": call} if call else {})}
    return {"type": "assistant", "timestamp": at, "message": {"role": "assistant", "content": [block]}}


def result(text: object, call: str = "toolu_1", error: bool = True, at: str = LATER) -> dict:
    return {"type": "user", "timestamp": at, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": call, "is_error": error, "content": text}]}}


def notice(call: str, at: str = LATER) -> dict:
    return {"type": "user", "timestamp": at, "message": {"role": "user", "content": (
        f"<task-notification>\n<tool-use-id>{call}</tool-use-id>\n<status>completed</status>")}}


def tail(*rows: object) -> str:
    return "".join((row if isinstance(row, str) else json.dumps(row)) + "\n" for row in rows)


def stamp(text: str) -> float:
    return transcript.time_of(text)


class TranscriptRows(Sandbox):
    def parses(self):
        return mock.patch.object(store, "loads", wraps=store.loads)

    def test_each_row_is_parsed_once_however_many_ask(self):
        text = tail(bash("pytest -q"), result("1 passed", error=False), notice("toolu_1"),
                    {"type": "user", "timestamp": AT, "origin": {"kind": "coordinator"}})
        with self.parses() as loads:
            rows = transcript.Rows(text)
            for _ in range(3):
                list(rows.tool_uses('"command"'))
                list(rows.tool_uses('"tool_use"'))
                list(rows.stamped('"command"'))
                rows.ended({"toolu_1": 0.0})
                rows.refused({"toolu_1"})
                rows.notified({"toolu_1"})
                rows.briefed()
        self.assertEqual(loads.call_count, 4)

    def test_nothing_is_parsed_until_asked_and_then_only_rows_with_the_marker(self):
        handback = {"type": "assistant", "timestamp": AT, "message": {"content": [
            {"type": "tool_use", "id": "toolu_9", "name": "SubagentHandback", "input": {"message": "done"}}]}}
        with self.parses() as loads:
            rows = transcript.Rows(tail(*(bash(f"echo {n}", f"toolu_{n}") for n in range(50)), handback))
            self.assertEqual(loads.call_count, 0)
            self.assertEqual([block["name"] for _, block in rows.tool_uses('"SubagentHandback"')], ["SubagentHandback"])
            self.assertEqual(loads.call_count, 1)

    def test_one_tails_rows_are_kept_for_the_next_ask_about_the_same_text(self):
        text, other = tail(bash("ls")), tail(bash("pwd"))
        first = transcript.rows(text)
        self.assertIs(transcript.rows(text), first)
        transcript.rows(other)
        self.assertIsNot(transcript.rows(text), first)  # only the last tail asked about is kept
        self.assertEqual(list(transcript.rows(None).tool_uses('"tool_use"')), [])

    def test_broken_and_cut_rows_are_skipped_and_a_crlf_row_still_reads(self):
        cut = json.dumps(bash("pytest", "toolu_2"))[40:]  # the start of a row the 4 MiB read cut off
        text = tail("{not json", cut, json.dumps(bash("pytest", "toolu_3")) + "\r", "[1, 2]", '"tool_use" "command"')
        self.assertEqual([block["id"] for _, block in transcript.Rows(text).stamped('"command"')], ["toolu_3"])

    def test_a_row_that_is_a_list_holding_the_markers_is_skipped(self):
        rows = transcript.Rows(tail(["tool_use", "command"], ["tool_result", "toolu_1"]))
        with self.parses() as loads:
            self.assertEqual(list(rows.tool_uses('"command"')), [])
            self.assertEqual(rows.ended({"toolu_1": 0.0}), {})
            self.assertEqual(rows.refused({"toolu_1"}), set())
        self.assertEqual(loads.call_count, 2)

    def test_a_row_with_no_readable_time_is_skipped_by_the_calls_it_holds(self):
        text = tail(bash("pytest", "toolu_1", at="soon"), bash("pytest", "toolu_2"))
        rows = transcript.Rows(text)
        self.assertEqual([block["id"] for _, block in rows.tool_uses('"command"')], ["toolu_1", "toolu_2"])
        self.assertEqual([block["id"] for _, block in rows.stamped('"command"')], ["toolu_2"])

    def test_a_call_with_no_id_is_still_a_call(self):
        self.assertEqual([("id" in block) for _, block in transcript.Rows(tail(bash("pytest", None))).tool_uses('"command"')],
                         [False])

    def test_when_each_result_came_back(self):
        text = tail(bash("pytest"), result("ok", "toolu_1", at=LATER), result("ok", "toolu_2", at="soon"))
        self.assertEqual(transcript.Rows(text).ended({"toolu_1": 0.0, "toolu_2": 0.0}), {"toolu_1": stamp(LATER)})
        self.assertEqual(transcript.Rows(text).ended({}), {})

    def test_a_result_whose_id_is_a_list_is_skipped(self):
        text = tail(result("ok", ["toolu_1"]), result("ok", "toolu_1", at=LATER))
        self.assertEqual(transcript.Rows(text).ended({"toolu_1": 0.0}), {"toolu_1": stamp(LATER)})

    def test_a_call_whose_result_is_an_error_other_than_an_exit_code_never_ran(self):
        text = tail(result("Exit code 1\nfailed", "toolu_1"), result([{"type": "text", "text": "denied"}], "toolu_2"),
                    result("refused", "toolu_3", error=False), result("refused", "toolu_4", at="soon"))
        self.assertEqual(transcript.Rows(text).refused({"toolu_1", "toolu_2", "toolu_3", "toolu_4"}), {"toolu_2", "toolu_4"})

    def test_the_results_left_when_the_time_is_up_count_as_refused(self):
        text = tail(*(result("ok", f"toolu_{n}", error=False) for n in range(1, 5)))
        ids = {f"toolu_{n}" for n in range(1, 5)}
        left = [2]

        def charge(names: int) -> bool:
            left[0] -= 1
            return left[0] >= 0
        self.assertEqual(len(transcript.Rows(text).refused(ids, charge=charge)), 2)
        self.assertEqual(transcript.Rows(text).refused(ids, charge=lambda names: True), set())
        self.assertEqual(transcript.Rows(text).refused(ids, charge=lambda names: False), ids)

    def test_the_stop_check_hands_its_time_budget_to_the_results_it_scans(self):
        seen = []
        real = transcript.Rows.refused

        def spy(rows, ids, ran=None, charge=None):
            seen.append(charge)
            return real(rows, ids, ran, charge)
        text = tail(bash("pytest -q"), result("ok", "toolu_1", error=False))
        with mock.patch.object(transcript.Rows, "refused", spy):
            gates._check_started_in({"cwd": str(self.project)}, text, 0.0, {})
        self.assertEqual(seen, [gates._charge])

    def test_a_runner_ended_on_exit_code_126_or_127_in_the_shells_header_or_the_runners_own_line(self):
        for code in (126, 127):
            for text in (f"Exit code {code}\nsh: x: not found", f"yarn run v1\nerror Command failed with exit code {code}.",
                         f" ELIFECYCLE  Command failed with exit code {code}.", f"error: Recipe `t` failed on line 2 with exit code {code}",
                         f"make: *** [Makefile:3: t] Error {code}", f"make[1]: *** [t] Error {code}"):
                with self.subTest(text=text):
                    self.assertTrue(transcript.runner_ended(text))
        for text in ("Exit code 125\nx", "Exit code 1260\nx", "Exit code 1\nsh: x: Permission denied", "make: *** [t] Error 1260",
                     "saw Exit code 126 in a line", "error Command failed with exit code 12."):
            with self.subTest(text=text):
                self.assertFalse(transcript.runner_ended(text))

    def test_a_not_recognized_line_of_powershell_or_cmd_is_a_runner_that_did_not_start_whatever_the_exit_code(self):
        for text in ("Exit code 1\nThe term 'x' is not recognized as the name of a cmdlet", "Exit code 1\n.\\x.bat : The term '.\\x.bat' is not recognized as the name of a cmdlet",
                     "Exit code 1\n'x' is not recognized as an internal or external command,\noperable program or batch file."):
            with self.subTest(text=text):
                self.assertTrue(transcript.runner_ended(text))
        for text in ("Exit code 1\nthe term is not recognized", "Exit code 1\nsaw 'x' is not recognized as an internal or external command"):
            with self.subTest(text=text):
                self.assertFalse(transcript.runner_ended(text))

    def test_a_notice_counts_only_as_claude_codes_own_row(self):
        quoted = bash("echo '<task-notification><tool-use-id>toolu_1</tool-use-id>'", "toolu_5")
        listed = ["<task-notification><tool-use-id>toolu_1</tool-use-id>"]
        for rows, found in (((quoted,), {}), ((json.dumps(listed),), {}), ((notice("toolu_1", at="soon"),), {}),
                            ((notice("toolu_1"), notice("toolu_1", AT)), {"toolu_1": stamp(LATER)})):
            with self.subTest(rows=rows):
                self.assertEqual(transcript.Rows(tail(*rows)).notified({"toolu_1"}), found)

    def test_a_brief_from_the_main_conversation_and_one_whose_origin_cant_be_read(self):
        sent = {"type": "user", "timestamp": AT, "origin": {"kind": "coordinator"}}
        attached = {"type": "attachment", "timestamp": LATER, "attachment": {"origin": {"kind": "coordinator"}}}
        odd = {"type": "attachment", "timestamp": LATER, "origin": "coordinator", "attachment": {"origin": {"kind": "coordinator"}}}
        self.assertEqual(transcript.Rows(tail(sent, attached, odd)).briefed(), [stamp(AT), stamp(LATER)])

    def test_the_gates_key_a_call_with_no_id_two_ways(self):
        hook = {"session_id": "s1", "cwd": str(self.project)}
        text = tail(bash("pytest -q", None))
        shell = gates._shell(hook, text)
        self.assertEqual((list(shell.ran), shell.checks), (["#0"], []))
        self.assertEqual(gates._check_started_in(hook, text, 0.0), stamp(AT))
