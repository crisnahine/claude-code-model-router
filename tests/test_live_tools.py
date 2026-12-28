"""What the live probes and the live check make of a session, with no claude binary: each of their checks can fail.
Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import math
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

from support import PLUGIN, ROOT, SLOWDOWN

sys.path.insert(0, str(ROOT / "tools"))
import live_check  # noqa: E402
import live_probe  # noqa: E402
import local_session  # noqa: E402
import record  # noqa: E402
import skill_probe  # noqa: E402

GUIDE = f"{live_probe.GUIDE}\n\n- `haiku`: to find\n- `sonnet`: to write"
ENDED = (subprocess.CompletedProcess([], 0, "", ""), False)
Ran = local_session.Ran


def printed(run) -> tuple[int, str]:
    """What `run` returns, and what it prints."""
    with contextlib.redirect_stdout(io.StringIO()) as out:
        return run(), out.getvalue()


class Verdict(unittest.TestCase):
    def test_a_row_that_holds_another_kind_of_line_break_stays_one_row(self):
        """Claude Code writes U+2028, U+2029 and U+0085 into a transcript as they are (measured on 2.1.358)."""
        self.assertEqual(record.rows(json.dumps({"text": "one\u2028two\u2029three\x85four"}, ensure_ascii=False) + '\n{"a": 1}\n'), [{"text": "one\u2028two\u2029three\x85four"}, {"a": 1}])

    def test_one_failed_check_a_bad_exit_or_a_time_out_fails_the_session_and_prints_what_is_known(self):
        self.assertEqual(printed(lambda: local_session.verdict("A", Ran([]), {"it ran": True}, "requests: 5")),
                         (0, "A:\nPASS it ran\nPASS claude ended by itself, without an error (exit 0)\n"))
        rows = [{"who": "main"}]
        for ran, passed, said, why in ((Ran(rows, 0, err="x"), False, "FAIL it ran", ""), (Ran(rows, 3, err="x"), True, "FAIL claude ended by itself, without an error (exit 3)", ""),
                                       (Ran(rows, None, err="x", why="ran past its time limit"), True, "FAIL claude ended by itself, without an error (exit timed out)", "the session ran past its time limit\n"),
                                       (Ran(rows, 0, err="x", log="hooks module y failed to load"), False, "FAIL it ran", "the session loaded no mod\n")):
            failed, out = printed(lambda: local_session.verdict("A", ran, {"it ran": passed}, "requests: 5"))
            self.assertEqual((failed, out.count("FAIL"), said in out, f"requests: 5\n{why}stderr: x\n" in out), (1, 1, True, True), out)


class Sessions(unittest.TestCase):
    """The three ways to run a session, with a Python script for `claude`. It asks the endpoint `ask()` and prints a result for each prompt that it is given."""

    PROMPTS = ("'-p' in sys.argv or print(chr(0x276f), flush=True)\n"
               "for line in sys.stdin: ask(line); print(json.dumps({'type': 'system'}) + '\\n' + json.dumps({'type': 'result', 'result': line}), flush=True)\n")
    HANGS = "time.sleep(300)\n"
    WAYS = ("one_prompt", "several_prompts") + (() if os.name == "nt" else ("at_a_terminal",))

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = tmp.name
        rest = unittest.mock.patch.object(local_session, "REST", 0.3)
        rest.start()
        self.addCleanup(rest.stop)

    def run_it(self, way: str, does: str, prompts: tuple = ("one", "two"), limit: float = 60 * SLOWDOWN) -> local_session.Ran:
        class Endpoint(local_session.LocalEndpoint):
            def do_POST(self):
                body = self.body()
                self.send(local_session.events(body["model"], local_session.says("Hello."), self.noted("main", body)))
        script = Path(self.home, "claude.py")
        script.write_text("import json, os, subprocess, sys, time, urllib.request\n"
                          "sys.stdout.reconfigure(encoding='utf-8')\n"
                          "log = open(sys.argv[sys.argv.index('--debug-file') + 1], 'a', encoding='utf-8')\n"
                          "def ask(text): urllib.request.urlopen(os.environ['ANTHROPIC_BASE_URL'], json.dumps({'model': 'opus', 'messages': [{'role': 'user', 'content': text.strip()}]}).encode()).read()\n"
                          + does, encoding="utf-8")
        argv = [sys.executable, str(script), *(["-p"] if way != "at_a_terminal" else [])]
        with local_session.serving(Endpoint) as given:
            env = {**os.environ, **given, "HOME": self.home, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
            return getattr(local_session, way)(argv, limit, "".join(f"{one}\n" for one in prompts) if way == "one_prompt" else prompts, cwd=self.home, env=env)

    def test_each_gives_the_requests_and_the_log_of_its_own_session(self):
        for way in self.WAYS:
            with self.subTest(way):
                for _ in range(2):  # nothing of a session is left to the next
                    ran = self.run_it(way, "log.write('noted.')\nlog.close()\n" + self.PROMPTS)
                    self.assertEqual((ran.broken, ran.log, len(ran.models()), ran.on("main", "opus")), ("", "noted.", 2, True), ran.out)
                    if way != "one_prompt":
                        self.assertEqual([len(turn.rows) for turn in ran.turns], [1, 1])
                if way == "several_prompts":
                    self.assertEqual([json.loads(turn.done["result"])["message"]["content"] for turn in ran.turns], ["one", "two"])

    @unittest.skipIf(os.name == "nt", "a terminal is there on macOS and Linux alone")
    def test_at_a_terminal_a_command_is_no_turn_and_a_function_runs_between_the_prompts(self):
        called = []
        ran = self.run_it("at_a_terminal", "input()\n".join(("print(chr(0x276f), flush=True)\n", "")) + self.PROMPTS, ("/clear", lambda: called.append(len(local_session.seen)), "one"))
        self.assertEqual((ran.broken, called, len(ran.turns), len(ran.rows)), ("", [0], 1, 1), ran.out)

    def test_each_says_why_a_session_shows_nothing(self):
        for way in self.WAYS:
            for does, why in (("sys.exit(3)", "sent no request" if way == "one_prompt" else "ended by itself, with 0 prompts answered"),
                              ("log.write('hooks module x failed to load')\nlog.close()\n" + self.PROMPTS, "loaded no mod")):
                with self.subTest(way, why=why):
                    self.assertEqual(self.run_it(way, does).broken, why)

    def test_all_that_a_session_started_ends_with_it(self):
        beats = Path(self.home, "beats")
        leaves = ("child = subprocess.Popen([sys.executable, '-c', \"import sys, time\\nfor _ in range(3000): open(sys.argv[1], 'a').write('.'); time.sleep(.1)\", "
                  f"{str(beats)!r}], stdin=subprocess.DEVNULL{{}})\nwhile not os.path.exists({str(beats)!r}): time.sleep(.05)\n")
        aside = ", stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL"
        for way in self.WAYS:
            for does, limit, why in ((leaves.format("") + self.HANGS, math.ceil(3 * SLOWDOWN), "ran past its time limit"),  # the child holds the output too
                                     *(((leaves.format(aside) + self.PROMPTS, 60 * SLOWDOWN, ""),) if os.name != "nt" else ())):  # taskkill finds no tree once the child has exited
                with self.subTest(way, why=why):
                    began = time.monotonic()
                    ran = self.run_it(way, does, limit=limit)
                    self.assertEqual((ran.why.split(",")[0], ran.code is None), (why, bool(why)), ran.out)
                    self.assertLess(time.monotonic() - began, limit + 30 * SLOWDOWN)
                    size = beats.stat().st_size
                    time.sleep(1)
                    self.assertEqual(beats.stat().st_size, size, "a child outlived the session")
                    beats.unlink()


class SkillProbe(unittest.TestCase):
    def test_each_call_passes_only_on_what_it_must_do(self):
        calls = [("/w/a.txt", "read"), ("light", "haiku"), ("heavy", "refused"), ("simplify", "runs"),
                 ("probe-extra:near", "haiku"), ("agent:fable", "opus")]
        refusal = skill_probe.REFUSED + ": no."
        rows = [{"who": "main", "results": ["hello", "Done.", refusal, "Launching skill: simplify", "Done.", "Done."]},
                {"who": "agent:PROBE-LIGHT-BODY", "model": "claude-haiku-5-5"},
                {"who": "agent:PROBE-NEAR-BODY", "model": "claude-haiku-5-5"},
                {"who": "agent:PROBE-FABLE-BODY", "model": "claude-opus-5-6"}]
        verdicts = skill_probe.checked(Ran(rows), calls)
        self.assertEqual(list(verdicts.values()), [True] * 5)
        bad = [{"who": "main", "results": ["hello", refusal, "Done.", "Launching skill: simplify", refusal, "Done."]},
               {"who": "agent:PROBE-LIGHT-BODY", "model": "claude-opus-5-6"},
               {"who": "agent:PROBE-HEAVY-BODY", "model": "claude-opus-5-6"},
               {"who": "agent:PROBE-SIMPLIFY-NESTED-BODY", "model": "claude-fable-5-2"},
               {"who": "agent:PROBE-FABLE-BODY", "model": "claude-fable-5-2"}]
        self.assertEqual(list(skill_probe.checked(Ran(bad), calls).values()), [False] * 5)
        # A call that came back with another text, or never did, was not refused by the router.
        for results in (["Unknown skill"], []):
            back = Ran([{"who": "main", "results": results}])
            self.assertEqual([list(skill_probe.checked(back, [call]).values()) for call in (("heavy", "refused"), ("light", "haiku"))], [[False]] * 2, results)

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
                    if not name.startswith(("/", "agent:", "simplify", "code-review", "review")) and os.sep not in name:
                        self.assertTrue(any(path.parent.name == name.split(":")[-1] for path in Path(home).rglob("SKILL.md")), name)

    def test_the_path_without_node_keeps_every_other_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain, node = Path(tmp, "plain"), Path(tmp, "node")
            for folder in (plain, node):
                folder.mkdir()
            program = node / ("node.exe" if os.name == "nt" else "node")
            program.write_text("", encoding="utf-8")
            program.chmod(0o755)
            self.assertEqual(local_session.without_node(os.pathsep.join([str(node), str(plain), ""])), str(plain))

    def session(self, tmp: str, *, model: str = "opus", calls: int = 1, mod: bool = False, has_node: bool = True) -> tuple[int, str]:
        """run_session with a fake claude that leaves what a session of two calls leaves."""
        def run(argv, timeout, input=None, **kwargs):
            kept = Path(kwargs["env"]["CLAUDE_CONFIG_DIR"], "plugins")
            (kept / "data/model-router-inline/sessions").mkdir(parents=True)
            (kept / "data/model-router-inline/sessions/s1.json").write_text(json.dumps({"book": {"tally": {"calls": calls}}}), encoding="utf-8")
            if mod:
                (kept / "store/model-router_inline-1").mkdir(parents=True)
            local_session.seen += [{"who": "main", "model": "x", "results": ["Done.", f"{skill_probe.REFUSED}: no."]},
                                 {"who": "agent:PROBE-FABLE-BODY", "model": f"claude-{model}-5", "results": []}]
            return ENDED
        self.addCleanup(skill_probe.steps.clear)
        with unittest.mock.patch.object(local_session, "run_limited", run):
            return printed(lambda: skill_probe.run_session("claude", {}, tmp, dict.fromkeys(("work", "copy", "extra"), tmp), 0, "Label", {}, has_node,
                                                           [("agent:fable", "opus"), ("heavy", "refused")]))

    def test_a_session_passes_only_with_every_check(self):
        for change, failed in (({}, None), ({"model": "fable"}, "agent:fable ran its agent on opus"), ({"mod": True}, "no mod kept anything"),
                               ({"calls": 0}, "the settings hooks have 1 Agent call(s) on record")):
            with self.subTest(change), tempfile.TemporaryDirectory() as tmp:
                code, out = self.session(tmp, **change)
                self.assertEqual((code, re.findall("FAIL (.*)", out)), (int(bool(failed)), [failed] if failed else []), out)

    def test_the_session_without_node_runs_wherever_sh_is_and_its_skip_fails_in_ci(self):
        for has_sh, ci, wanted in ((True, "true", (0, False)), (False, "", (0, True)), (False, "true", (1, True))):
            with self.subTest(has_sh=has_sh, ci=ci), tempfile.TemporaryDirectory() as tmp, \
                    unittest.mock.patch.object(skill_probe, "without_node", return_value=tmp), \
                    unittest.mock.patch.dict(os.environ, {"CI": ci}):
                if not ci:
                    del os.environ["CI"]
                if has_sh:
                    program = Path(tmp, "sh.exe" if os.name == "nt" else "sh")
                    program.write_text("", encoding="utf-8")
                    program.chmod(0o755)
                code, out = self.session(tmp, calls=0, has_node=False)
                self.assertEqual((code, "skipped" in out), wanted, out)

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
        first, last = {"isNoted": False}, {"isNoted": True, "work": {"warned": 5}}
        rows = [{"type": "user"}, row(first), row({"isNoted": True}, plugin="other"), row({}, key="other"), 5, row(last)]
        (self.config / "projects/work").mkdir(parents=True)
        (self.config / "projects/work/s1.jsonl").write_text("not json\n" + "\n".join(map(json.dumps, rows)), encoding="utf-8")
        self.assertEqual(record.books(self.config), [first, last])
        self.assertEqual([record.told([first]), record.told([first, last]), record.told([])], [[], ["note", "work"], []])

    def test_the_keys_read_here_are_the_ones_the_mod_writes(self):
        core, mod = PLUGIN / "hooks" / "core", PLUGIN / "hooks" / "mod"
        book, usage = (core / "book.ts").read_text(encoding="utf-8"), (core / "usage.ts").read_text(encoding="utf-8")
        self.assertRegex(book, r"\n  isNoted: boolean ")
        for key in ("calls", "changed", "levels", "redos", "agents"):
            self.assertRegex(usage, rf"\n  (?:readonly )?{key}: ")
        self.assertIn(f"'{record.COUNTS}'", "".join(path.read_text(encoding="utf-8") for path in mod.glob("*.ts")))


class LongTurnVerdicts(unittest.TestCase):
    """long_checks() on the requests a long session leaves, and on the smallest change that fails each check."""

    def checks(self, back=None, agent=True, notes=1, guides=(GUIDE,), kept=("note", "work")):
        back = ["x" * 400] * live_probe.FULL + [live_probe.PAST, ""] if back is None else back
        rows = [{"who": "main", "result": text, "notes": notes if i >= live_probe.FULL - 1 else 0, "guide": guides[i % len(guides)]} for i, text in enumerate(back)]
        return list(live_probe.long_checks(Ran(rows), {"calls": 1} if agent else {}, list(kept)).values())

    def test_a_session_that_got_its_note_and_went_on_passes_all_six(self):
        self.assertEqual(self.checks(), [True] * 6)

    def test_each_check_fails_alone(self):
        full = ["x" * 400] * live_probe.FULL
        for failing, change in enumerate(({"back": [*full[1:], live_probe.PAST]}, {"back": [*full, f"Model Router: echo {live_probe.PAST} is refused.", ""]},
                                          {"agent": False}, {"kept": ()}, {"notes": 0}, {"guides": ("",)})):
            self.assertEqual(self.checks(**change), [n != failing for n in range(6)], failing)
        self.assertEqual(self.checks(notes=2), [True] * 4 + [False, True])

    def test_a_guide_that_is_missing_twice_there_changed_or_short_of_a_model_fails_its_check(self):
        for guides in (("",), (GUIDE * 2,), (GUIDE, GUIDE + "x"), *((GUIDE.replace(f"`{model}`", "`fable`"),) for model in ("haiku", "sonnet"))):
            self.assertEqual(self.checks(guides=guides), [True] * 5 + [False], guides)

    def test_the_guide_is_read_from_under_the_list_of_agents_and_one_in_a_tools_description_counts_for_none(self):
        plain, listed = [{"name": "Agent", "description": "Starts one."}], [{"role": "system", "content": [{"type": "text", "text": f"Agents.\n\n{GUIDE}\n\nThe following skills are available"}]}]
        for messages, tools, found in ((listed, plain, GUIDE), ([{"role": "user", "content": "go"}], plain, ""), (listed * 2, plain, GUIDE * 2), *((messages, [{"name": "Agent", "description": GUIDE}], "") for messages in (listed, [{"role": "user", "content": "go"}]))):
            self.assertEqual(live_probe.guide_in({"messages": messages, "tools": tools}), found)


class HeldVerdicts(unittest.TestCase):
    def test_a_summary_outside_the_limit_fails_the_held_pass(self):
        fork, summary = {"who": "fork", "model": "claude-sonnet-5-6", "said": live_probe.SUMMED}, {"who": "summary", "model": "claude-sonnet-5-6", "said": ""}
        outside = {"model": "claude-opus-5-6"}
        for rows, passed in (([fork, summary], [True] * 3), ([fork, {**summary, **outside}], [True, False, True]), ([fork, summary, summary], [True, False, True]),
                             ([fork, {**fork, **outside}, summary], [False, True, True]), ([{**fork, "said": ""}, summary], [True, True, False]), ([], [False] * 3)):
            self.assertEqual(list(live_probe.held_checks(Ran(rows)).values()), passed, rows)


class LiveCheck(unittest.TestCase):
    """judge() on the rows a passing session leaves, and on the smallest change that fails each of the five checks."""

    def session(self, **change) -> dict:
        def call(parent, name, ident):
            return {"type": "assistant", "parent_tool_use_id": parent,
                    "message": {"content": [{"type": "tool_use", "id": ident, "name": name, "input": {"command": f"python3 {live_check.OUTPUT}"}}]}}

        def ran(ident, model):
            return {"type": "user", "tool_use_result": {"resolvedModel": model}, "message": {"content": [{"type": "tool_result", "tool_use_id": ident}]}}
        note = {"type": "user", "message": {"content": [{"type": "text", "text": f"{live_probe.TOLD_MAIN}: {live_check.OUTPUT}"}]}}
        rows = [call(None, "Agent", "A1"), call("A1", change.pop("tool", "Bash"), "B1"), ran("A1", change.pop("model", "claude-haiku-5-5"))]
        if second := change.pop("second", None):
            rows += [call(None, "Agent", "A2"), call("A2", "Bash", "B2"), ran("A2", second)]
        rows.append({"type": "result", "subtype": "success", "is_error": change.pop("is_error", False)})
        return {"rows": rows, "kept": [{"work": {}}, {"work": {"edited": 5}}], "transcript": [note], "returncode": 0, "wrote": True, "shell": "Bash", **change}

    def failed(self, **change) -> list[int]:
        return [n for n, passed in enumerate(live_check.judge(**self.session(**change))[0].values(), 1) if not passed]

    def test_a_passing_session_passes_all_five(self):
        checks, agents = live_check.judge(**self.session())
        self.assertEqual(list(checks.values()), [True] * 5, checks)
        self.assertIn("resolvedModel claude-haiku-5-5", " ".join(checks))
        self.assertEqual(agents, ["general-purpose on claude-haiku-5-5"])

    def test_the_smallest_change_fails_its_check(self):
        asked = {"type": "user", "message": {"content": live_probe.ASKED_MAIN}}
        on_record = {"type": "system", "pluginRow": {"data": f"{live_probe.TOLD_MAIN}: {live_check.OUTPUT}"}}
        done = self.session()["rows"]
        for change, wanted in (({"returncode": 1}, [1]), ({"is_error": True}, [1]), ({"rows": done[-1:]}, [2, 3, 4]), ({"rows": [*done[:2], done[-1]]}, [3]),
                               ({"model": "claude-sonnet-5-6"}, []), ({"model": "claude-opus-5-6"}, [3]), ({"second": "claude-opus-5-6"}, []), ({"model": "claude-opus-5-6", "second": "claude-haiku-5-5"}, [3]),
                               ({"wrote": False}, [4]), ({"tool": "Write"}, [3, 4]), ({"transcript": []}, [5]), ({"kept": [{"work": {"wrote": {}}}]}, [5]),
                               ({"transcript": [on_record]}, [5]),  # its own record tells the conversation nothing
                               ({"transcript": [asked]}, [])):  # the Stop check's ask shows that the plugin read the write
            with self.subTest(change):
                self.assertEqual(self.failed(**change), wanted)

    def test_a_session_that_hangs_fails_and_says_so(self):
        args = argparse.Namespace(shell="bash", model="haiku", max_budget_usd="0.25", scripted=False)
        hangs = unittest.mock.Mock(return_value=(subprocess.CompletedProcess([], -1, "", ""), True))
        with unittest.mock.patch.multiple(live_check, run_limited=hangs, versions=lambda claude: ""):
            code, out = printed(lambda: live_check.run("claude", args, {}))
        argv = hangs.call_args.args[0]
        self.assertEqual(argv[argv.index("--max-budget-usd") + 1], "0.25", "a real session is billed up to this")
        self.assertEqual((code, "FAIL the session ended without an error (timed out after 300 s)" in out), (1, True), out)

    def test_the_session_gets_the_shell_that_was_asked_for_and_no_other(self):
        for shell, tool in (("bash", "Bash"), ("powershell", "PowerShell")):
            args = argparse.Namespace(shell=shell, model="haiku", max_budget_usd="0.25", scripted=False)
            session = unittest.mock.Mock(return_value=(subprocess.CompletedProcess([], -1, "", ""), True))
            with self.subTest(shell), unittest.mock.patch.multiple(live_check, run_limited=session, versions=lambda claude: ""):
                printed(lambda: live_check.run("claude", args, {}))
                argv = session.call_args.args[0]
                allowed, denied = (argv[argv.index(flag) + 1:] for flag in ("--allowedTools", "--disallowedTools"))
                self.assertEqual(allowed[:2], ["Agent", tool])
                self.assertEqual(denied[:4] == ["Write", "Edit", "NotebookEdit", "Bash"], tool == "PowerShell")


class LiveProbe(unittest.TestCase):
    def test_the_local_endpoint_starts_without_a_reverse_lookup(self):
        with unittest.mock.patch("socket.getfqdn", side_effect=AssertionError("reverse lookup")), local_session.serving(live_probe.Endpoint) as given:
            self.assertIn("//127.0.0.1:", given["ANTHROPIC_BASE_URL"])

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

    def test_each_planted_name_that_a_run_received_is_named_and_a_block_that_reached_no_hook_is_none(self):
        self.assertIsNone(live_probe.planted_set(self.out))
        self.hook(())
        self.assertEqual(live_probe.planted_set(self.out), [])
        self.hook(("HOME", "CLAUDE_CONFIG_DIR"))
        self.assertEqual(live_probe.planted_set(self.out), ["CLAUDE_CONFIG_DIR", "HOME"])
        self.hook(live_probe.PLANTED, control=False)
        self.assertIsNone(live_probe.planted_set(self.out))


class ProbeExit(unittest.TestCase):
    """run_pass with a fake claude that leaves what a passing session leaves, but for what is given."""

    def probe(self, received: tuple = (), control: bool = True, main: dict = {}, agent: dict = {}, reports: int = 2, level: str = "standard", wrote: bool = True,
              book: dict = {"work": {"warned": 2}}) -> tuple[int, str]:
        def run(argv, timeout, input, cwd, env):
            config = Path(env["CLAUDE_CONFIG_DIR"])
            for folder in ("plugins/store", "projects/work"):
                (config / folder).mkdir(parents=True)
            (config / "plugins/store/model-router_inline-1.json").write_text(json.dumps(
                {"usage:2026-12-23": {"agents": {live_probe.AGENT: {"calls": 1, "changed": 1, "levels": {level: 1}}}}}), encoding="utf-8")
            (config / "projects/work/s1.jsonl").write_text(json.dumps({"pluginRow": {
                "plugin": "model-router", "data": {"key": "book", "value": book}}}) + "\n", encoding="utf-8")
            if wrote:
                Path(cwd, live_probe.MADE).write_text("x\n", encoding="utf-8")
            Path(cwd).parent.joinpath("planted.jsonl").write_text(
                json.dumps({**{name: name in received for name in live_probe.PLANTED}, live_probe.CONTROL: control}) + "\n", encoding="utf-8")
            base = {"model": "claude-sonnet-5-6", "effort": "medium", "asked": False, "told": False, "early": False, "named": False,
                    "hands_out": False, "result": "", "said": "", "notes": 0, "guide": GUIDE, "results": []}
            local_session.seen += [{**base, "who": "main", "told": True, "named": True, "early": True, "asked": True, "hands_out": True, **main},
                                *[{**base, "who": "agent", **agent}] * reports]
            return ENDED
        with unittest.mock.patch.object(local_session, "run_limited", run):
            return printed(lambda: live_probe.run_pass("claude", {}, "Bash"))

    def test_a_planted_name_a_hook_received_fails_the_probe_and_is_named(self):
        code, out = self.probe(received=("CLAUDE_CONFIG_DIR",))
        self.assertEqual((code, out.count("FAIL ")), (1, 1), out)
        self.assertIn("names a project's env block set for a hook: ['CLAUDE_CONFIG_DIR']", out)

    def test_each_weaker_form_of_a_check_fails_it_alone(self):
        code, out = self.probe()
        self.assertEqual((code, out.count("PASS "), out.count("FAIL ")), (0, 13, 0), out)
        for change, failed in [
                ({"agent": {"effort": "high"}}, "the agent ran on Sonnet at medium"),
                ({"agent": {"model": "claude-opus-5-6"}}, "the agent ran on Sonnet at medium"),
                *(({"main": {"said": said}}, "the conversation held nothing of the router but that guide before the agent started")
                  for said in ("Model Router: hello", live_probe.OPENS * 2)),
                ({"main": {"guide": ""}}, "the list of agents gave Claude the guide for choosing a model"),
                ({"main": {"named": False}}, "the main conversation was told which file the agent's shell changed"),
                ({"level": "lookup"}, "the plugin's store counts the call at standard"),
                ({"wrote": False}, "the agent's Bash wrote the file"),
                ({"agent": {"hands_out": True}}, "the agent has no Agent tool to hand its work on with"),
                ({"reports": 3}, "the agent reported once and was not sent back"),
                ({"agent": {"told": True}}, "the agent reported once and was not sent back"),
                ({"main": {"early": False}}, "the main conversation was told, with the agent's work, that no check had run on it"),
                ({"main": {"asked": False}}, "the main conversation got the Stop check's ask"),
                ({"book": {"work": {}}}, "the conversation's record says it was told of the unchecked work"),
                ({"book": {"isNoted": True, "work": {"warned": 2}}}, "the conversation's record says it was told of the unchecked work"),
                ({"control": False}, "a project's env block reached a plugin's hook")]:
            with self.subTest(change):
                code, out = self.probe(**change)
                self.assertEqual((code, out.count("FAIL "), f"FAIL {failed}" in out), (1, 1, True), out)


class CrewExit(unittest.TestCase):
    """run_crew with a fake claude whose session leaves one request for each agent it starts."""

    def crew(self, installs: int = 0, over: str | None = None, main: str | None = None, **changed: tuple) -> tuple[int, str]:
        def run(argv, timeout, input=None, **kwargs):
            if argv[1] == "plugin":
                return subprocess.CompletedProcess(argv, installs, "", ""), False
            local_session.seen.append({"who": "main", "model": "claude-opus-5", "effort": main or over or "medium"})
            for name, ran in live_probe.CREW_RUNS.items():
                model, effort = changed.get(name.split(":")[-1], ran)
                local_session.seen.append({"who": name, "model": f"claude-{model}-5", "effort": effort})
            return ENDED
        with unittest.mock.patch.object(live_probe, "run_limited", run), unittest.mock.patch.object(local_session, "run_limited", run):
            return printed(lambda: live_probe.run_crew("claude", {}, *([over] if over else [])))

    def test_it_passes_only_where_every_agent_ran_as_it_should_and_both_plugins_went_in(self):
        self.assertEqual(self.crew()[0], 0)
        for ran in (("opus", "low"), ("haiku", "medium")):
            code, out = self.crew(helper=ran)
            self.assertEqual((code, re.findall("FAIL (.*)", out)), (1, ["kit:helper ran on haiku at low"]), out)
        self.assertEqual(self.crew(installs=1)[0], 1)

    def test_in_a_session_at_xhigh_an_agent_on_its_model_goes_out_at_high(self):
        held = {"reviewer": ("opus", "high"), "architect": ("opus", "high"), "general-purpose": ("opus", "high")}
        self.assertEqual(self.crew(over="xhigh", **held)[0], 0)
        self.assertEqual(re.findall("FAIL (.*)", self.crew(over="xhigh", **{**held, "reviewer": ("opus", "xhigh")})[1]), ["model-router:reviewer ran on opus at high"])
        self.assertEqual(self.crew(over="xhigh", main="medium", **held)[0], 1, "the session itself ran lower")


class ProbeMains(unittest.TestCase):
    """main() of each probe runs every session it has, and one that fails fails the probe."""

    def run_main(self, module, names: set, failing: int | None, found: tuple = ("claude",)) -> tuple[int, list]:
        """main()'s exit code with the session number `failing` failing, and the sessions it started."""
        started: list = []

        def stub(name):
            def run(*args, **kwargs):
                started.append((name, args, kwargs))
                return int(len(started) - 1 == failing)
            return run
        with unittest.mock.patch.multiple(module, **{name: stub(name) for name in names}), \
                unittest.mock.patch.object(module, "versions", lambda claude: ""), \
                unittest.mock.patch.object(module.shutil, "which", lambda name, **_: name if name in found else None):
            return printed(module.main)[0], started

    def test_one_failed_session_fails_the_live_probe(self):
        names = {"run_pass", "run_crew", "run_held"}
        for found, shells in ((("claude",), ["Bash", "Bash"] + ["PowerShell"] * (os.name == "nt")), (("claude", "pwsh"), ["Bash", "Bash", "PowerShell"])):
            code, started = self.run_main(live_probe, names, None, found)
            self.assertEqual((code, [args[2] for name, args, _ in started if name == "run_pass"]), (0, shells))
            self.assertEqual({name for name, _, _ in started}, names)
            self.assertEqual([kwargs.get("long", False) for name, _, kwargs in started if name == "run_pass"], [False, True] + [False] * (len(shells) - 2))
            self.assertEqual([self.run_main(live_probe, names, n, found)[0] for n in range(len(started))], [1] * len(started))

    def test_one_failed_session_fails_the_skill_probe(self):
        code, started = self.run_main(skill_probe, {"run_session"}, None)
        labels = [label for label, *_ in skill_probe.sessions("")]
        self.assertEqual((code, [args[5] for _, args, _ in started]), (0, labels))
        self.assertEqual([self.run_main(skill_probe, {"run_session"}, n)[0] for n in range(len(labels))], [1] * len(labels))

    def test_each_tool_started_as_ci_starts_it_ends_with_the_code_of_what_it_found(self):
        # No session, no network: a folder without claude stands in for PATH, and nothing listens where the proxy should be.
        nowhere = {**{name: value for name, value in os.environ.items() if name.lower() not in ("path", "no_proxy")}, "HTTPS_PROXY": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9"}
        with tempfile.TemporaryDirectory() as empty:
            for name, args, code, said in (("live_probe", [], 2, "claude is not on PATH"), ("skill_probe", [], 2, "claude is not on PATH"), ("live_check", [], 2, "claude is not on PATH"),
                                           ("facts", [], 1, "The facts are repeated on macOS and Linux alone." if os.name == "nt" else "Not on PATH: claude, node, git."),
                                           ("docs_assets", ["--help"], 2, "--check"), ("upstream_check", ["--baseline", "none.json", "--json-out", "out.json"], 1, "Upstream check failed: ")):
                with self.subTest(name):
                    done = subprocess.run([sys.executable, str(ROOT / "tools" / f"{name}.py"), *args], cwd=empty, env={**nowhere, "PATH": empty}, capture_output=True, encoding="utf-8", timeout=60 * SLOWDOWN)
                    self.assertEqual((done.returncode, said in done.stdout + done.stderr), (code, True), done.stdout + done.stderr)
            claude = Path(empty) / ("claude.cmd" if os.name == "nt" else "claude")
            claude.write_text("", encoding="utf-8")
            claude.chmod(0o755)
            bare = {name: value for name, value in nowhere.items() if not name.upper().startswith(("ANTHROPIC_", "CLAUDE_"))}
            done = subprocess.run([sys.executable, str(ROOT / "tools" / "live_check.py")], cwd=empty, env={**bare, "PATH": empty}, capture_output=True, encoding="utf-8", timeout=60 * SLOWDOWN)
            self.assertEqual((done.returncode, "No credential" in done.stdout), (1, True), done.stdout + done.stderr)


if __name__ == "__main__":
    unittest.main()
