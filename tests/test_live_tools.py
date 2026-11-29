"""The live probe's scripted model, its exit check and the live check's event reader, with no claude binary.
Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import live_check  # noqa: E402
import live_probe  # noqa: E402


class ScriptedModel(unittest.TestCase):
    TOOLS = [{"name": "Agent"}, {"name": "Bash"}]

    def body(self, first: str, *, results: int = 0, tools=None) -> dict:
        messages = [{"role": "user", "content": first}]
        messages += [{"role": "user", "content": [{"type": "tool_result", "content": "ok"}]}] * results
        return {"stream": True, "tools": self.TOOLS if tools is None else tools, "messages": messages}

    def test_a_request_with_no_stream_or_no_shell_tool_is_a_side_call(self):
        self.assertEqual(live_probe.answer({"stream": False, "tools": self.TOOLS})[0], "side")
        self.assertEqual(live_probe.answer(self.body("hi", tools=[{"name": "Read"}]))[0], "side")

    def test_the_main_conversation_starts_one_agent_then_reports(self):
        who, block, stop = live_probe.answer(self.body("go"))
        self.assertEqual((who, block["name"], block["input"]["subagent_type"], stop),
                         ("main", "Agent", "model-router:implementer", "tool_use"))
        self.assertEqual(live_probe.answer(self.body("go", results=1))[1]["text"], "All done.")
        asked = live_probe.answer(self.body("go " + live_probe.ASKED_MAIN, results=1))[1]
        self.assertEqual(asked["text"], "Checked.")

    def test_the_agent_runs_the_shell_it_was_given_then_says_done(self):
        who, block, _ = live_probe.answer(self.body(live_probe.MARK))
        self.assertEqual((who, block["name"], block["input"]["command"]), ("agent", "Bash", live_probe.COMMANDS["Bash"]))
        _, block, _ = live_probe.answer(self.body(live_probe.MARK, tools=[{"name": "PowerShell"}]))
        self.assertEqual((block["name"], block["input"]["command"]), ("PowerShell", live_probe.COMMANDS["PowerShell"]))
        self.assertEqual(live_probe.answer(self.body(live_probe.MARK, results=1))[1]["text"], "Done.")

    def test_a_stream_is_a_message_start_to_a_message_stop(self):
        text = live_probe.events("m", {"type": "text", "text": "hi"}, "end_turn", 1).decode()
        names = [line[len("event: "):] for line in text.splitlines() if line.startswith("event: ")]
        self.assertEqual((names[0], names[-1]), ("message_start", "message_stop"))
        self.assertIn('"stop_reason": "end_turn"', text)

    def test_returned_is_the_last_tool_result_cut_to_400_characters(self):
        body = {"messages": [{"content": [{"type": "tool_result", "content": "first"}]},
                             {"content": [{"type": "tool_result", "content": "x" * 900}]},
                             {"content": "plain text"}]}
        self.assertEqual(live_probe.returned(body), json.dumps("x" * 900)[:400])
        self.assertIsNone(live_probe.returned({"messages": [{"content": "plain text"}]}))
        self.assertIsNone(live_probe.returned({}))


class LiveCheckEvents(unittest.TestCase):
    def test_only_json_objects_are_kept(self):
        self.assertEqual(live_check.events('{"a": 1}\nnot json\n[1]\n\n{"b": 2}\n'), [{"a": 1}, {"b": 2}])


class ProbeExit(unittest.TestCase):
    """run_pass with a fake claude that leaves what a passing session leaves, and exits with the given code."""

    def fake(self, code: int):
        def run(argv, **kwargs):
            if "--version" in argv:
                return subprocess.CompletedProcess(argv, 0, "2.1.332 (Claude Code)", "")
            data = Path(kwargs["env"]["CLAUDE_CONFIG_DIR"]) / "plugins" / "data"
            data.mkdir(parents=True)
            rows = [{"event": "spawn", "via": "mod", "model": "haiku"}] + [{"event": "gate", "kind": kind}
                                                                          for kind in ("report", "verify", "verify-early")]
            (data / "ledger.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
            Path(kwargs["cwd"], "made.txt").write_text("x\n", encoding="utf-8")
            base = {"model": "x", "effort": None, "asked": False, "told": False, "early": False, "numbered": False,
                    "hands_out": False, "shells": ["Bash"], "result": None}
            live_probe.seen += [
                dict(base, who="main", told=True, numbered=True, early=True, asked=True, hands_out=True),
                dict(base, who="agent", model="claude-haiku-4-5", effort="high"),
                dict(base, who="agent", model="claude-haiku-4-5", effort="high")]
            return subprocess.CompletedProcess(argv, code, "", "")
        return run

    def probe(self, code: int) -> tuple[int, str]:
        out = io.StringIO()
        with unittest.mock.patch.object(live_probe.subprocess, "run", self.fake(code)), contextlib.redirect_stdout(out):
            return live_probe.run_pass("claude", 1, "Bash"), out.getvalue()

    def test_a_session_that_exits_zero_passes_with_ten_pass_lines(self):
        code, out = self.probe(0)
        self.assertEqual((code, out.count("PASS "), out.count("FAIL ")), (0, 10, 0), out)

    def test_a_session_that_exits_nonzero_after_every_check_passed_fails_the_probe(self):
        code, out = self.probe(1)
        self.assertEqual((code, out.count("PASS ")), (1, 10), out)
        self.assertIn("FAIL claude exited with code 1", out)


if __name__ == "__main__":
    unittest.main()
