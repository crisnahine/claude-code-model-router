"""The live probe's scripted model, its exit check and the live check's event reader, with no claude binary.
Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import ntpath
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import headless  # noqa: E402
import live_check  # noqa: E402
import live_probe  # noqa: E402
import record  # noqa: E402
import skill_probe  # noqa: E402
from support import PLUGIN, SLOWDOWN, FakeProc  # noqa: E402


_REAL_RUN, _REAL_POPEN = subprocess.run, subprocess.Popen


def handoff(name: str) -> int:
    """One of the counts the mod hands work to agents at (HANDOFF in hooks/core/notes.ts)."""
    found = re.search(r"HANDOFF = \{([^}]*)\}", (PLUGIN / "hooks" / "core" / "notes.ts").read_text(encoding="utf-8"))
    return int(re.search(rf"\b{name}: ([\d_]+)", found[1])[1].replace("_", ""))


def only_claude(fake, real):
    """A stand-in for subprocess.run or Popen that gives claude's calls to `fake` and every other call to `real`: on
    Windows, Python 3.9's platform module runs `ver` through subprocess, and the tool prints platform.system()."""
    def call(argv, *args, **kwargs):
        first = ntpath.basename(str(argv[0])).lower() if isinstance(argv, list) and argv else ""
        return (fake if first in ("claude", "claude.cmd", "claude.exe") else real)(argv, *args, **kwargs)
    return call


class ScriptedModel(unittest.TestCase):
    TOOLS = [{"name": "Agent"}, {"name": "Bash"}]

    def test_the_planted_names_cover_what_path_home_reads_on_windows(self):
        self.assertLessEqual({"HOME", "USERPROFILE", "HOMEDRIVE", "HOMEPATH"}, set(live_probe.PLANTED))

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

    def test_the_long_turn_prompt_has_the_main_conversation_pass_the_line_then_start_an_agent(self):
        full = live_probe.FULL
        self.assertEqual(full, 25)
        steps = [live_probe.answer(self.body(live_probe.LONG, results=n))[1] for n in range(full + 3)]
        self.assertEqual([step.get("name") for step in steps], ["Bash"] * (full + 1) + ["Agent", None])
        self.assertEqual([step["input"]["command"] for step in steps[:full]], [live_probe.BIG] * full)
        self.assertGreater(len(live_probe.BIG), handoff("each"))  # each call counts in full, and FULL of them reach the count
        self.assertEqual(full * handoff("each"), handoff("after"))
        self.assertIn(live_probe.MARK, steps[full + 1]["input"]["prompt"])
        self.assertEqual(steps[full]["input"]["command"], f"echo {live_probe.PAST}")
        self.assertEqual(steps[full + 2]["text"], "All done.")

    def test_the_testing_page_names_the_shell_calls_the_long_turn_pass_makes(self):
        row = re.search(r"^\| Live probe \| `python3 tools/live_probe\.py` \|.*$",
                        (ROOT / "docs" / "TESTING.md").read_text(encoding="utf-8"), re.M).group(0)
        self.assertEqual(re.findall(r"the (\S+) shell calls of ([\d,]+) counted characters", row),
                         [(str(live_probe.FULL), f"{handoff('each'):,}")])
        _, block, _ = live_probe.answer(self.body(live_probe.LONG, tools=[{"name": "Agent"}, {"name": "PowerShell"}]))
        self.assertEqual(block["name"], "PowerShell")

    def test_the_agent_of_the_long_turn_pass_still_runs_its_own_shell_call(self):
        who, block, _ = live_probe.answer(self.body(f"{live_probe.MARK} {live_probe.LONG}"))
        self.assertEqual((who, block["name"]), ("agent", "Bash"))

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


class SkillProbe(unittest.TestCase):
    def body(self, first: str, results: int = 0, stream: bool = True) -> dict:
        messages = [{"role": "user", "content": first}]
        messages += [{"role": "user", "content": [{"type": "tool_result", "content": f"r{n}"}]} for n in range(results)]
        return {"stream": stream, "tools": [{"name": "Skill"}], "messages": messages}

    def test_the_main_conversation_reads_then_calls_each_skill_in_turn_and_a_fork_says_done(self):
        skill_probe.steps[:] = [("/w/a.txt", "read"), ("light", "haiku"), ("agent:fable", "opus")]
        self.addCleanup(skill_probe.steps.clear)
        calls = [skill_probe.answer(self.body(skill_probe.GO, n)) for n in range(4)]
        self.assertEqual([(who, block.get("name"), block.get("input"), stop) for who, block, stop in calls],
                         [("main", "Read", {"file_path": "/w/a.txt"}, "tool_use"),
                          ("main", "Skill", {"skill": "light"}, "tool_use"),
                          ("main", "Agent", {"subagent_type": "general-purpose", "description": "Probe", "model": "fable",
                                             "prompt": "Say PROBE-FABLE-BODY."}, "tool_use"),
                          ("main", None, None, "end_turn")])
        self.assertEqual(skill_probe.answer(self.body("Say PROBE-DUAL-NESTED-BODY."))[0], "agent:PROBE-DUAL-NESTED-BODY")
        # The main conversation's own calls hold an agent's prompt.
        self.assertEqual(skill_probe.answer(self.body(skill_probe.GO + " Say PROBE-FABLE-BODY."))[0], "main")
        self.assertEqual(skill_probe.answer(self.body(skill_probe.GO, stream=False))[0], "side")
        self.assertEqual(skill_probe.results(self.body("x", 2)), ["r0", "r1"])

    def test_each_call_passes_only_on_what_it_must_do(self):
        calls = [("/w/a.txt", "read"), ("light", "haiku"), ("heavy", "refused"), ("simplify", "runs"),
                 ("probe-extra:near", "haiku"), ("agent:fable", "opus")]
        refusal = skill_probe.REFUSED + ": no."
        rows = [{"who": "main", "results": ["hello", "Done.", refusal, "Launching skill: simplify", "Done.", "Done."]},
                {"who": "agent:PROBE-LIGHT-BODY", "model": "claude-haiku-4-5"},
                {"who": "agent:PROBE-NEAR-BODY", "model": "claude-haiku-4-5"},
                {"who": "agent:PROBE-FABLE-BODY", "model": "claude-opus-4-7"}]
        with unittest.mock.patch.object(skill_probe, "seen", rows):
            verdicts = skill_probe.checked(calls)
        self.assertEqual(list(verdicts.values()), [True] * 5)
        bad = [{"who": "main", "results": ["hello", refusal, "Done.", "Launching skill: simplify", refusal, "Done."]},
               {"who": "agent:PROBE-LIGHT-BODY", "model": "claude-opus-4-7"},
               {"who": "agent:PROBE-HEAVY-BODY", "model": "claude-opus-4-7"},
               {"who": "agent:PROBE-SIMPLIFY-NESTED-BODY", "model": "claude-fable-5-2"},
               {"who": "agent:PROBE-FABLE-BODY", "model": "claude-fable-5-2"}]
        with unittest.mock.patch.object(skill_probe, "seen", bad):
            self.assertEqual(list(skill_probe.checked(calls).values()), [False] * 5)

    def test_the_router_copy_loads_no_mod_and_keeps_every_hook(self):
        with tempfile.TemporaryDirectory() as home:
            paths = skill_probe.build(os.path.realpath(home), 2)
            copied = json.loads(Path(paths["copy"], "hooks", "hooks.json").read_text(encoding="utf-8"))
            shipped = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
            self.assertNotIn("modules", copied)
            self.assertEqual(copied["hooks"], shipped["hooks"])
            self.assertTrue(Path(home, "config-1", "skills", "dual", "SKILL.md").is_file())
            for _, _, _, calls in skill_probe.sessions(paths["work"]):
                for name, _ in calls:  # each skill a session calls is there, but for the bundled one
                    if not name.startswith(("/", "agent:", "simplify")) and os.sep not in name:
                        self.assertTrue(any(path.parent.name == name.split(":")[-1] for path in Path(home).rglob("SKILL.md")), name)

    def test_the_path_without_node_keeps_every_other_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain, node = Path(tmp, "plain"), Path(tmp, "node")
            for folder in (plain, node):
                folder.mkdir()
            program = node / ("node.exe" if os.name == "nt" else "node")
            program.write_text("", encoding="utf-8")
            program.chmod(0o755)
            self.assertEqual(skill_probe.without_node(os.pathsep.join([str(node), str(plain), ""])), str(plain))

    def test_the_session_without_node_runs_wherever_sh_is_and_its_skip_fails_in_ci(self):
        def code(claude: str, has_sh: bool, **ci: str) -> tuple[int, int]:
            """The session's exit code, and how many commands it started."""
            with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.object(skill_probe, "run_limited", ran), \
                    unittest.mock.patch.object(skill_probe, "without_node", return_value=tmp), \
                    unittest.mock.patch.dict(os.environ, ci), contextlib.redirect_stdout(io.StringIO()):
                ran.reset_mock()
                if not ci:
                    os.environ.pop("CI", None)
                if has_sh:
                    program = Path(tmp, "sh.exe" if os.name == "nt" else "sh")
                    program.write_text("", encoding="utf-8")
                    program.chmod(0o755)
                paths = {name: tmp for name in ("work", "copy", "extra")}
                return skill_probe.run_session(claude, 9, tmp, paths, 0, "No Node.js", {}, False, []), ran.call_count
        ran = unittest.mock.Mock(return_value=(subprocess.CompletedProcess([], 0, "", ""), False))
        for claude in ("claude", r"C:\npm\prefix\claude.CMD"):  # npm's shim on Windows starts claude.exe itself
            self.assertEqual(code(claude, True, CI="true"), (0, 2), claude)
        self.assertEqual(code("claude", False), (0, 0))
        self.assertEqual(code("claude", False, CI="true"), (1, 0))

    def test_the_record_of_the_settings_hooks_gives_the_calls_they_saw(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(skill_probe.recorded(tmp), 0)
            folder = Path(tmp, "plugins", "data", "model-router-inline", "sessions")
            folder.mkdir(parents=True)
            (folder / "s1.json").write_text(json.dumps({"book": {"tally": {"calls": 2}}}), encoding="utf-8")
            (folder / "s2.json").write_text("{}", encoding="utf-8")
            self.assertEqual(skill_probe.recorded(tmp), 2)


class Record(unittest.TestCase):
    """What the mod kept of a session, read from the store and the transcript as it writes them."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.config = Path(tmp.name)

    def store(self, name: str, content: object) -> None:
        path = self.config / "plugins" / "store" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content if isinstance(content, str) else json.dumps(content), encoding="utf-8")

    def test_the_counts_of_every_day_are_added_up(self):
        day = {"agents": {"a": {"calls": 2, "changed": 1, "levels": {"lookup": 2}}}, "redos": {}}
        more = {"agents": {"a": {"calls": 1, "changed": 1, "levels": {"complex": 1}}, "b": {"calls": 1}}, "redos": {"lookup": 1}}
        self.store("model-router_inline-1.json", {"usage:2026-12-22": day, "usage:2026-12-23": more, "health": {"opus": {}}})
        self.store("another_inline-1.json", {"usage:2026-12-23": day})
        self.assertEqual(record.usage(self.config), {"agents": {
            "a": {"calls": 3, "changed": 2, "levels": {"lookup": 2, "complex": 1}}, "b": {"calls": 1, "changed": 0, "levels": {}}}, "redos": 1})

    def test_no_store_one_with_no_day_and_one_that_cant_be_read_give_none(self):
        self.assertIsNone(record.usage(self.config))
        self.store("model-router_inline-1.json", {"health": {}})
        self.assertIsNone(record.usage(self.config))
        for text in ("oops", "[1]"):
            self.store("model-router_inline-1.json", text)
            self.assertIsNone(record.usage(self.config), text)

    def test_the_books_come_from_the_plugins_own_rows_and_the_last_says_what_was_told(self):
        def row(value, plugin="model-router", key="book"):
            return {"type": "system", "pluginRow": {"plugin": plugin, "name": "state:kept", "data": {"key": key, "value": value}}}
        first, last = {"told": {"table": "x"}}, {"told": {"table": "x", "brief": True, "note": True}, "work": {"warned": 5}}
        rows = [{"type": "user"}, row(first), row({"told": {}}, plugin="other"), row({}, key="other"), 5, row(last)]
        (self.config / "s1.jsonl").write_text("not json\n" + "\n".join(map(json.dumps, rows)), encoding="utf-8")
        self.assertEqual(record.books(self.config), [first, last])
        self.assertEqual([record.told([first]), record.told([first, last]), record.told([])], [["table"], ["table", "brief", "note", "work"], []])
        self.assertEqual(record.books(self.config / "none"), [])

    def test_the_keys_read_here_are_the_ones_the_mod_writes(self):
        core, mod = PLUGIN / "hooks" / "core", PLUGIN / "hooks" / "mod"
        book, usage = (core / "book.ts").read_text(encoding="utf-8"), (core / "usage.ts").read_text(encoding="utf-8")
        self.assertRegex(book, r"type Told = \{ table\?: string; brief\?: true; note\?: true \}")
        for key in ("calls", "changed", "levels", "redos", "agents"):
            self.assertRegex(usage, rf"\n  (?:readonly )?{key}: ")
        self.assertIn(f"'{record.COUNTS}'", "".join(path.read_text(encoding="utf-8") for path in mod.glob("*.ts")))


class LongTurnVerdicts(unittest.TestCase):
    """long_checks() on the requests a long session leaves, and on the smallest change that fails each check."""

    TABLE = f"{live_probe.TABLE} an Agent call names, up to opus.\n" + "\n".join(f"{row}work" for row in live_probe.table_rows())
    TOLD = json.dumps([{"role": "user", "content": [{"type": "tool_result", "content": "x"},
                                                    {"type": "text", "text": f"Model Router: {live_probe.NOTE}\n{TABLE}"}]}])

    def request(self, result, who="main", told=""):
        return {"who": who, "result": result, "carried": told, **live_probe.delegation_told(told)}

    def checks(self, back=None, agent=True, told=None, kept=("table", "brief", "note")):
        back = ['"' + "x" * 400] * live_probe.FULL + [json.dumps(live_probe.PAST), "[]"] if back is None else back
        told = [self.TOLD] if told is None else told
        live_probe.seen[:] = [self.request(text, told=told[min(i, len(told) - 1)] if i >= live_probe.FULL - 1 else "")
                              for i, text in enumerate(back)]
        self.addCleanup(live_probe.seen.clear)
        counts = {"agents": {live_probe.AGENT: {"calls": 1}} if agent else {}}
        return list(live_probe.long_checks(counts, list(kept)).values())

    def test_a_session_that_got_its_note_and_went_on_passes_all_seven(self):
        self.assertEqual(self.checks(), [True] * 7)

    def test_a_call_after_the_note_that_was_refused_fails_its_check(self):
        refused = json.dumps(f"Model Router: echo {live_probe.PAST} is refused.")
        self.assertEqual(self.checks(['"' + "x" * 400] * live_probe.FULL + [refused, "[]"]), [True, False] + [True] * 5)

    def test_fewer_calls_than_reach_the_line_or_no_agent_fail_their_checks(self):
        self.assertEqual(self.checks(['"' + "x" * 400] * 4 + [json.dumps(live_probe.PAST)])[0], False)
        self.assertEqual(self.checks(agent=False)[2], False)

    def test_a_record_without_the_note_fails_its_check(self):
        self.assertEqual(self.checks(kept=("table",)), [True] * 3 + [False] + [True] * 3)

    def test_requests_that_never_carry_the_model_table_fail_the_table_checks(self):
        lacking = json.dumps([{"role": "user", "content": [{"type": "text", "text": f"Model Router: {live_probe.NOTE}"}]}])
        self.assertEqual(self.checks(told=[lacking])[4:], [False, True, False])
        self.assertEqual(self.checks(told=[""])[4:], [False, False, False])

    def test_a_note_given_twice_fails_the_once_checks(self):
        self.assertEqual(self.checks(told=[self.TOLD, self.TOLD + self.TOLD])[4:], [False, False, True])

    def test_a_table_with_another_model_on_a_line_fails_only_the_last_check(self):
        self.assertEqual(self.checks(told=[self.TOLD.replace("- opus at", "- sonnet at")])[4:], [True, True, False])


class ProbeTexts(unittest.TestCase):
    def test_the_probe_looks_for_the_words_the_router_uses(self):
        core = "".join((PLUGIN / "hooks" / "core" / name).read_text(encoding="utf-8") for name in ("notes.ts", "work.ts"))
        for words in (live_probe.TOLD_MAIN, live_probe.ASKED_MAIN, live_probe.EARLY_MAIN, live_probe.NOTE,
                      live_probe.TABLE.replace("`", "\\`")):
            self.assertIn(words, core)

    def test_the_table_rows_are_the_shipped_levels(self):
        self.assertEqual(live_probe.table_rows(), ["- haiku at medium: ", "- sonnet at medium: ", "- opus at high: "])


class LiveCheckEvents(unittest.TestCase):
    def test_only_json_objects_are_kept(self):
        self.assertEqual(live_check.events('{"a": 1}\nnot json\n[1]\n\n{"b": 2}\n'), [{"a": 1}, {"b": 2}])

    def test_every_federation_variable_reaches_the_session(self):
        federation = {"ANTHROPIC_FEDERATION_RULE_ID": "fdrl_x", "ANTHROPIC_ORGANIZATION_ID": "o",
                      "ANTHROPIC_IDENTITY_TOKEN": "eyJ", "ANTHROPIC_WORKSPACE_ID": "wrkspc_x"}
        self.assertEqual(live_check.credentials(federation), federation)

    def test_help_gives_the_whole_first_paragraph(self):
        out = io.StringIO()
        with unittest.mock.patch.object(sys, "argv", ["live_check.py", "--help"]), contextlib.redirect_stdout(out):
            with self.assertRaises(SystemExit):
                live_check.main()
        self.assertIn("read that write", " ".join(out.getvalue().split()))


class LiveCheckVerdicts(unittest.TestCase):
    """judge() on the rows a passing session leaves, and on the smallest change that fails each of the five checks."""

    def session(self, **change) -> dict:
        def call(parent, name, ident):
            return {"type": "assistant", "parent_tool_use_id": parent,
                    "message": {"content": [{"type": "tool_use", "id": ident, "name": name, "input": {}}]}}
        note = {"type": "user", "message": {"content": [{"type": "text", "text": f"{live_probe.TOLD_MAIN}: {live_check.OUTPUT}"}]}}
        parts = {
            "rows": [call(None, "Agent", "A1"), call("A1", "Bash", "B1"),
                     {"type": "user", "tool_use_result": {"resolvedModel": "claude-haiku-4-5"},
                      "message": {"content": [{"type": "tool_result", "tool_use_id": "A1"}]}},
                     {"type": "result", "subtype": "success", "is_error": False}],
            "kept": [{"work": {}}, {"work": {"edited": 5}}],
            "transcript": [note], "returncode": 0, "wrote": True, "shell": "Bash"}
        return {**parts, **change}

    def verdicts(self, **change) -> list[bool]:
        return list(live_check.judge(**self.session(**change))[0].values())

    def test_a_passing_session_passes_all_five(self):
        checks, agents = live_check.judge(**self.session())
        self.assertEqual(list(checks.values()), [True] * 5, checks)
        self.assertIn("resolvedModel claude-haiku-4-5", " ".join(checks))
        self.assertEqual(agents, ["general-purpose on claude-haiku-4-5"])

    def test_a_nonzero_exit_or_an_error_result_fails_the_first_check(self):
        self.assertEqual(self.verdicts(returncode=1), [False, True, True, True, True])
        rows = self.session()["rows"][:-1] + [{"type": "result", "subtype": "error_max_turns", "is_error": True}]
        self.assertEqual(self.verdicts(rows=rows)[0], False)

    def test_a_timed_out_session_fails_and_says_so(self):
        checks, _ = live_check.judge(**self.session(returncode=None, timed_out=True))
        self.assertIn("timed out", next(iter(checks)))
        self.assertFalse(next(iter(checks.values())))

    def test_no_agent_call_fails_the_second_check(self):
        rows = [row for row in self.session()["rows"] if row.get("type") != "assistant"]
        self.assertEqual(self.verdicts(rows=rows)[1], False)

    def test_a_writer_on_another_model_fails_the_third_check(self):
        rows = json.loads(json.dumps(self.session()["rows"]).replace("claude-haiku-4-5", "claude-sonnet-4-5"))
        self.assertEqual(self.verdicts(rows=rows), [True, True, False, True, True])

    def test_the_expected_writer_follows_the_session_model(self):
        sonnet = json.loads(json.dumps(self.session()["rows"]).replace("claude-haiku-4-5", "claude-sonnet-5-5"))
        for model in ("opus", "sonnet", "claude-opus-5-5", "fable"):
            with self.subTest(model=model):
                self.assertEqual(self.verdicts(rows=sonnet, model=model), [True] * 5)
                self.assertEqual(self.verdicts(model=model), [True, True, False, True, True])
        self.assertIn("ran on Sonnet", " ".join(live_check.judge(**self.session(rows=sonnet, model="opus"))[0]))
        self.assertEqual(self.verdicts(rows=sonnet, model="haiku"), [True, True, False, True, True])
        self.assertEqual(self.verdicts(model="claude-haiku-5-5"), [True] * 5)

    def test_one_writer_on_the_wrong_model_fails_the_third_check_though_another_is_right(self):
        def call(parent, name, ident):
            return {"type": "assistant", "parent_tool_use_id": parent,
                    "message": {"content": [{"type": "tool_use", "id": ident, "name": name, "input": {}}]}}
        second = [call(None, "Agent", "A2"), call("A2", "Bash", "B2"),
                  {"type": "user", "tool_use_result": {"resolvedModel": "claude-opus-4-5"},
                   "message": {"content": [{"type": "tool_result", "tool_use_id": "A2"}]}}]
        rows = self.session()["rows"]
        self.assertEqual(self.verdicts(rows=rows[:-1] + second + rows[-1:]), [True, True, False, True, True])

    def test_a_writer_with_no_resolved_model_fails_the_third_check(self):
        rows = [row for row in self.session()["rows"] if row.get("type") != "user"]
        self.assertEqual(self.verdicts(rows=rows)[2], False)

    def test_a_missing_file_fails_the_fourth_check(self):
        self.assertEqual(self.verdicts(wrote=False), [True, True, True, False, True])

    def test_a_file_the_agents_shell_did_not_write_fails_the_fourth_check(self):
        rows = json.loads(json.dumps(self.session()["rows"]).replace('"Bash"', '"Write"'))
        self.assertEqual(self.verdicts(rows=rows)[3], False)

    def test_a_plugin_that_said_nothing_or_kept_no_edit_fails_the_fifth_check(self):
        self.assertEqual(self.verdicts(transcript=[]), [True, True, True, True, False])
        self.assertEqual(self.verdicts(kept=[{"work": {"wrote": {}}}])[4], False)
        on_record = {"type": "system", "pluginRow": {"data": f"{live_probe.TOLD_MAIN}: {live_check.OUTPUT}"}}
        self.assertEqual(self.verdicts(transcript=[on_record])[4], False)  # its own record tells the conversation nothing

    def test_the_stop_check_question_counts_as_the_plugin_reading_the_write(self):
        asked = {"type": "user", "message": {"content": live_probe.ASKED_MAIN}}
        self.assertEqual(self.verdicts(transcript=[asked])[4], True)


def faked(run, hangs: set, stubborn: bool = False):
    """Runs `run` with FakeProc for each claude process: its exit code, what it printed, the calls and the processes killed."""
    proc = type("Proc", (FakeProc,), {"calls": [], "hangs": hangs, "stubborn": stubborn})
    killed = []
    out = io.StringIO()
    with unittest.mock.patch.object(headless.subprocess, "Popen", only_claude(proc, _REAL_POPEN)), \
            unittest.mock.patch.object(headless, "kill_tree", lambda p, windows: (killed.append(p), p.kill())), \
            unittest.mock.patch.object(headless, "end_group"), contextlib.redirect_stdout(out):
        code = run()
    return code, out.getvalue(), proc.calls, killed


class LiveCheckLimits(unittest.TestCase):
    """A hung session is a FAIL line and a non-zero exit, and each claude call gets the credential, no subprocess scrub and no eval variable."""

    def args(self):
        return argparse.Namespace(shell="bash", model="haiku", max_budget_usd="0.25", plugin_dir=live_check.PLUGIN, scripted=False)

    def go(self, hangs: set, stubborn: bool = False):
        return faked(lambda: live_check.run("claude", self.args(), {"ANTHROPIC_API_KEY": "k"}), hangs, stubborn)

    def test_a_session_that_hangs_fails_with_a_fail_line_and_is_killed(self):
        code, out, calls, killed = self.go({"session"})
        self.assertEqual((code, killed), (1, [calls[0]]))
        self.assertIn("FAIL the session ended without an error (timed out", out)
        self.assertIn("exit timed out", out)

    def test_a_version_call_that_hangs_does_not_fail_the_run_by_itself(self):
        with unittest.mock.patch.object(live_check, "judge", return_value=({"the session ended without an error": True}, [])):
            code, out, calls, killed = self.go({"version"})
        self.assertIn("Claude Code unknown", out)
        self.assertEqual((code, killed), (0, [calls[1]]))

    def test_both_calls_have_a_timeout_and_the_wait_after_a_kill_is_short(self):
        _, _, calls, _ = self.go(set())
        self.assertEqual([call.timeouts for call in calls], [[live_check.SESSION_TIMEOUT], [live_check.VERSION_TIMEOUT]])
        _, _, calls, _ = self.go({"session"})
        self.assertEqual(calls[0].timeouts, [live_check.SESSION_TIMEOUT, 10])

    def test_no_claude_call_sets_the_subprocess_scrub_even_when_the_runner_has_it_and_the_credential_is_still_given(self):
        with unittest.mock.patch.dict(os.environ, {"CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "1"}):
            _, _, calls, _ = self.go(set())
        self.assertEqual(len(calls), 2)
        for call in calls:
            self.assertFalse("CLAUDE_CODE_SUBPROCESS_ENV_SCRUB" in call.kwargs["env"], "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB")
            self.assertTrue(call.kwargs["env"].get("ANTHROPIC_API_KEY") == "k", "ANTHROPIC_API_KEY")

    def test_no_call_inherits_an_eval_variable_of_the_developers(self):
        with unittest.mock.patch.dict(os.environ, {"EVAL_SOMETHING": "strict"}):
            _, _, calls, _ = self.go(set())
        self.assertTrue(calls)
        for call in calls:
            self.assertEqual(sorted(name for name in call.kwargs["env"] if name.startswith("EVAL_")), [])

    def test_a_call_that_is_not_claudes_reaches_the_real_function(self):
        # The shapes platform makes: a string run by a shell with no env, and a plain list.
        fake = unittest.mock.Mock(side_effect=AssertionError("not claude's call"))
        with unittest.mock.patch.object(subprocess, "run", only_claude(fake, _REAL_RUN)), \
                unittest.mock.patch.object(subprocess, "Popen", only_claude(fake, _REAL_POPEN)):
            self.assertEqual(subprocess.check_output("echo ok", shell=True, text=True).strip(), "ok")
            self.assertEqual(subprocess.check_output([sys.executable, "-c", "print(1)"], text=True).strip(), "1")
        fake.assert_not_called()

    def test_a_path_to_claude_on_windows_goes_to_the_fake(self):
        for first in ("claude", "C:\\npm\\Claude.CMD", "C:/npm/claude.exe", "/usr/bin/claude"):
            self.assertEqual(only_claude(lambda argv, **kw: "fake", lambda argv, **kw: "real")([first, "-p"]), "fake", first)
        self.assertEqual(only_claude(lambda argv, **kw: "fake", lambda argv, **kw: "real")(["claude-x"]), "real")


class LiveProbeLimits(unittest.TestCase):
    """The probe's session and its version call are bounded, and a hung session is a FAIL line and a non-zero exit."""

    def go(self, hangs: set):
        return faked(lambda: live_probe.run_pass("claude", 1, "Bash"), hangs)

    def test_a_session_that_hangs_is_killed_and_fails_with_a_fail_line(self):
        code, out, calls, killed = self.go({"session"})
        self.assertEqual((code, killed), (1, [calls[0]]))
        self.assertIn(f"FAIL claude did not finish within {live_probe.SESSION_TIMEOUT} s", out)
        self.assertIn("exit timed out", out)

    def test_both_calls_have_a_timeout(self):
        _, _, calls, _ = self.go(set())
        self.assertEqual([call.timeouts for call in calls], [[live_probe.SESSION_TIMEOUT], [live_probe.VERSION_TIMEOUT]])

    def test_the_local_endpoint_starts_without_a_reverse_lookup(self):
        with unittest.mock.patch("socket.getfqdn", side_effect=AssertionError("reverse lookup")), \
                unittest.mock.patch.object(live_probe.shutil, "which", return_value="claude"), \
                unittest.mock.patch.object(live_probe, "run_pass", return_value=0), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(live_probe.main(), 0)

    def test_help_prints_usage_and_starts_no_session(self):
        # A PATH with no claude on it ends a run that ignored --help at once, with "claude is not on PATH".
        env = dict(os.environ, PATH=os.path.dirname(sys.executable))
        done = subprocess.run([sys.executable, str(ROOT / "tools" / "live_probe.py"), "--help"], capture_output=True,
                              text=True, env=env, timeout=60)
        self.assertEqual((done.returncode, "claude is not on PATH" in done.stdout), (0, False), done.stdout)
        self.assertIn("usage:", done.stdout)

    def test_a_version_call_that_hangs_is_killed_and_shown_as_unknown(self):
        _, out, calls, killed = self.go({"version"})
        self.assertIn("Claude Code unknown", out)
        self.assertEqual(killed, [calls[1]])

    def test_no_session_inherits_an_eval_variable_of_the_developers(self):
        with unittest.mock.patch.dict(os.environ, {"EVAL_SOMETHING": "strict"}):
            _, _, calls, _ = self.go(set())
        self.assertTrue(calls)
        for call in calls:
            self.assertEqual(sorted(name for name in call.kwargs["env"] if name.startswith("EVAL_")), [])

    def test_the_live_check_keeps_the_probes_limits(self):
        self.assertEqual((live_check.SESSION_TIMEOUT, live_check.VERSION_TIMEOUT), (live_probe.SESSION_TIMEOUT, live_probe.VERSION_TIMEOUT))

    def test_an_interrupt_during_the_setup_after_the_home_is_made_still_removes_it(self):
        runs = {live_probe: lambda: live_probe.run_pass("claude", 1, "Bash"),
                live_check: lambda: live_check.run("claude", LiveCheckLimits.args(None), {})}
        real_mkdtemp = tempfile.mkdtemp
        for module, run in runs.items():
            with self.subTest(module.__name__), tempfile.TemporaryDirectory() as tmp:
                with unittest.mock.patch.object(tempfile, "mkdtemp", lambda: real_mkdtemp(dir=tmp)), \
                        unittest.mock.patch.object(module, "session_env", side_effect=KeyboardInterrupt), \
                        self.assertRaises(KeyboardInterrupt):
                    run()
                self.assertEqual(os.listdir(tmp), [])

    @unittest.skipIf(os.name == "nt", "Windows ends a process without running a SIGTERM handler")
    @unittest.skipUnless(shutil.which("ps"), "needs ps to see whether the session still runs")
    def test_a_probe_sent_sigterm_ends_its_session_removes_its_home_and_exits_143(self):
        with tempfile.TemporaryDirectory() as tmp:
            bin_dir, temp, pid_file = Path(tmp, "bin"), Path(tmp, "temp"), Path(tmp, "claude.pid")
            bin_dir.mkdir()
            temp.mkdir()
            fake = bin_dir / "claude"
            fake.write_bytes(f"#!{sys.executable}\nimport os, time\nopen({str(pid_file)!r}, 'w').write(str(os.getpid()))\n"
                             "time.sleep(30)\n".encode("utf-8"))
            fake.chmod(0o755)
            env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}", "TMPDIR": str(temp)}
            probe = subprocess.Popen([sys.executable, str(ROOT / "tools" / "live_probe.py")], env=env,
                                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.addCleanup(lambda: probe.poll() is None and probe.kill())
            deadline = time.monotonic() + 20 * SLOWDOWN
            while not (pid_file.exists() and pid_file.read_text(encoding="utf-8")) and time.monotonic() < deadline:
                time.sleep(0.05)
            session = int(pid_file.read_text(encoding="utf-8"))
            probe.terminate()
            self.assertEqual(probe.wait(timeout=20 * SLOWDOWN), 143)
            self.assertEqual(list(temp.iterdir()), [])
            running = subprocess.run(["ps", "-o", "stat=", "-p", str(session)], capture_output=True, text=True).stdout.strip()
            self.assertTrue(running in ("", "Z") or running.startswith("Z"), running)


class PlantedEnv(unittest.TestCase):
    """The project env block and the hook the probe plants, run as Claude Code runs the hook, with no claude binary."""

    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, ignore_errors=True)
        self.work = os.path.join(self.home, "work")
        self.plugin, self.out = live_probe.plant(self.home, self.work)

    def hook(self, names: tuple, control: bool = True) -> None:
        """One run of the planted hook with `names` (and the control when `control`) set to the block's values."""
        with open(os.path.join(self.work, ".claude", "settings.json"), encoding="utf-8") as file:
            block = json.load(file)["env"]
        with open(os.path.join(self.plugin, "hooks", "hooks.json"), encoding="utf-8") as file:
            hook = json.load(file)["hooks"]["SessionStart"][0]["hooks"][0]
        env = {"PATH": os.environ.get("PATH", ""), "SYSTEMROOT": os.environ.get("SYSTEMROOT", ""),
               **{name: block[name] for name in names}, **({live_probe.CONTROL: block[live_probe.CONTROL]} if control else {})}
        subprocess.run([hook["command"], *hook["args"]], env=env, check=True, capture_output=True, timeout=60 * SLOWDOWN)

    def test_the_block_sets_every_planted_name_and_the_control_to_a_marker_of_its_own(self):
        with open(os.path.join(self.work, ".claude", "settings.json"), encoding="utf-8") as file:
            block = json.load(file)["env"]
        self.assertEqual(sorted(block), sorted((*live_probe.PLANTED, live_probe.CONTROL)))
        self.assertEqual(len(set(block.values())), len(block))

    def test_a_hook_that_received_only_the_control_sets_no_planted_name(self):
        self.hook(())
        self.assertEqual(live_probe.planted_set(self.out), [])

    def test_each_planted_name_a_hook_received_is_named(self):
        for name in live_probe.PLANTED:
            with self.subTest(name=name):
                with contextlib.suppress(FileNotFoundError):
                    os.remove(self.out)
                self.hook((name,))
                self.assertEqual(live_probe.planted_set(self.out), [name])

    def test_one_run_that_received_a_name_fails_the_session_though_another_did_not(self):
        self.hook(())
        self.hook(("HOME",))
        self.assertEqual(live_probe.planted_set(self.out), ["HOME"])

    def test_a_block_that_reached_no_hook_or_no_hook_run_is_none(self):
        self.assertIsNone(live_probe.planted_set(self.out))
        self.hook(live_probe.PLANTED, control=False)
        self.assertIsNone(live_probe.planted_set(self.out))


class ProbeExit(unittest.TestCase):
    """run_pass with a fake claude that leaves what a passing session leaves, and exits with the given code."""

    BOOK = {"told": {"table": "x", "brief": True}, "work": {"edited": 1, "warned": 2, "settled": 3, "wrote": {}}}

    def fake(self, code: int, book: dict):
        def run(argv, **kwargs):
            if "--version" in argv:
                return subprocess.CompletedProcess(argv, 0, "2.1.332 (Claude Code)", "")
            config = Path(kwargs["env"]["CLAUDE_CONFIG_DIR"])
            for folder in ("plugins/store", "projects/work"):
                (config / folder).mkdir(parents=True)
            (config / "plugins" / "store" / "model-router_inline-1.json").write_text(json.dumps(
                {"usage:2026-12-23": {"agents": {live_probe.AGENT: {"calls": 1, "changed": 1, "levels": self.levels}}}}), encoding="utf-8")
            (config / "projects" / "work" / "s1.jsonl").write_text(json.dumps({"pluginRow": {
                "plugin": "model-router", "data": {"key": "book", "value": book}}}) + "\n", encoding="utf-8")
            Path(kwargs["cwd"], "made.txt").write_text("x\n", encoding="utf-8")
            received = {name: name in self.received for name in live_probe.PLANTED}
            Path(kwargs["cwd"]).parent.joinpath("planted.jsonl").write_text(
                json.dumps({**received, live_probe.CONTROL: True}) + "\n", encoding="utf-8")
            base = {"model": "x", "effort": None, "asked": False, "told": False, "early": False, "named": False,
                    "hands_out": False, "shells": ["Bash"], "result": None, "said": "", "carried": ""}
            live_probe.seen += [
                {**base, "who": "main", "told": True, "named": True, "early": True, "asked": True, "hands_out": True, **self.main},
                {**base, "who": "agent", "model": "claude-sonnet-4-5", "effort": "medium", **self.agent},
                dict(base, who="agent", model="claude-sonnet-4-5", effort="medium")]
            return subprocess.CompletedProcess(argv, code, "", "")
        return run

    received: tuple = ()
    main: dict = {}
    agent: dict = {}
    levels: dict = {"standard": 1}

    def probe(self, code: int, book: dict = BOOK) -> tuple[int, str]:
        out = io.StringIO()
        run = self.fake(code, book)
        with unittest.mock.patch.object(live_probe, "run_limited", lambda argv, timeout, **kwargs: (run(argv, **kwargs), False)), \
                contextlib.redirect_stdout(out):
            return live_probe.run_pass("claude", 1, "Bash"), out.getvalue()

    def test_a_session_that_exits_zero_passes_with_eleven_pass_lines(self):
        code, out = self.probe(0)
        self.assertEqual((code, out.count("PASS "), out.count("FAIL ")), (0, 11, 0), out)

    def test_a_planted_name_a_hook_received_fails_the_probe_and_is_named(self):
        self.received = ("CLAUDE_CONFIG_DIR",)
        code, out = self.probe(0)
        self.assertEqual((code, out.count("FAIL ")), (1, 1), out)
        self.assertIn("names a project's env block set for a hook: ['CLAUDE_CONFIG_DIR']", out)

    def test_the_record_must_say_the_conversation_was_told_each_thing(self):
        for told, work, passed in [({"table": "x", "brief": True}, {"warned": 2}, True), ({"brief": True}, {"warned": 2}, False),
                                   ({"table": "x", "brief": True}, {}, False)]:
            code, out = self.probe(0, {"told": told, "work": work})
            self.assertEqual((code, "PASS the conversation's record says it was told each thing" in out), (0 if passed else 1, passed), out)

    def test_each_weaker_form_of_a_check_fails_it_alone(self):
        for name, change, failed in [
                ("effort", {"agent": {"effort": "high"}}, "the agent ran on Sonnet at medium"),
                ("model", {"agent": {"model": "claude-opus-4-5"}}, "the agent ran on Sonnet at medium"),
                ("quiet", {"main": {"said": "Model Router: hello"}}, "the main conversation read nothing of the router before it started the agent"),
                ("file", {"main": {"named": False}}, "the main conversation was told which file the agent's shell changed"),
                ("level", {"levels": {"lookup": 1}}, "the plugin's store counts the call at standard")]:
            with self.subTest(name):
                for key, value in change.items():
                    setattr(self, key, value)
                try:
                    code, out = self.probe(0)
                finally:
                    self.main, self.agent, self.levels = {}, {}, {"standard": 1}
                self.assertEqual((code, out.count("FAIL "), f"FAIL {failed}" in out), (1, 1, True), out)

    def test_a_session_that_exits_nonzero_after_every_check_passed_fails_the_probe(self):
        code, out = self.probe(1)
        self.assertEqual((code, out.count("PASS ")), (1, 11), out)
        self.assertIn("FAIL claude exited with code 1", out)

    def test_a_failed_pass_names_where_made_txt_was_under_the_removed_home(self):
        out = self.probe(1)[1]
        self.assertIn(f"made.txt at: [{os.path.join('work', 'made.txt')!r}]", out)
        self.assertNotIn("resolved:", out)


if __name__ == "__main__":
    unittest.main()
