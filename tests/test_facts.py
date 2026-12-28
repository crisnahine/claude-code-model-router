"""The script that repeats what the docs mark as measured, with no claude binary: what the pages name, and how it runs and judges its cases.
Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import contextlib
import io
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

from support import PLUGIN, ROOT, SLOWDOWN, alive

sys.path.insert(0, str(ROOT / "tools"))
import facts  # noqa: E402

PAGES = {name: (ROOT / "docs" / name).read_text(encoding="utf-8") for name in ("CLAUDE_CODE_DOCS.md", "SECURITY.md")}
NAMED = r"\(?`([a-z]+(?:-[a-z]+)+)`\)?"


class Pages(unittest.TestCase):
    def test_every_measured_line_names_a_case_that_exists_or_says_by_hand(self):
        for page, text in PAGES.items():
            marked = [line for line in text.splitlines() if re.search(r"\bmeasured\b", line, re.I)]
            self.assertGreater(len(marked), 15, page)
            for line in marked:
                with self.subTest(page=page, line=line[:90]):
                    self.assertTrue("by hand" in line or "on GitHub's machines" in line or "by that case of" in line or set(re.findall(NAMED, line)) & set(facts.CASES)
                                    or re.findall(r"facts\.py ([\w-]+)`", line))
            named = re.findall(r"[Cc]ases? `([\w-]+)`", text) + re.findall(r"facts\.py ([\w-]+)`", text) + re.findall(r"\(`([a-z]+(?:-[a-z]+)+)`\) \|", text)
            self.assertEqual([name for name in named if name not in facts.CASES], [], page)

    def test_every_case_is_named_in_a_page_and_says_its_fact(self):
        both = "\n".join(PAGES.values())
        self.assertEqual([name for name in facts.CASES if f"`{name}`" not in both], [])
        self.assertEqual([name for name, function in facts.CASES.items() if not (function.__doc__ or "").strip().endswith(".")], [])

    def test_the_facts_job_measures_every_case_on_the_supported_version(self):
        ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        job = ci[ci.index("\n  facts:"):ci.index("\n  live:")]
        self.assertIn("claude-code@${{ env.SUPPORTED }}\n", job)
        self.assertTrue(job.endswith("run: python3 tools/facts.py\n"))  # no name of a case, so all of them
        self.assertNotIn("secrets.", job)


class Requests(unittest.TestCase):
    def who(self, *texts: str, tools: bool = True) -> str:
        return facts.who_asks({"messages": [{"role": "user", "content": text} for text in texts], "tools": [{"name": "Bash"}] if tools else []})

    def test_a_request_is_told_by_the_mark_in_its_first_message(self):
        self.assertEqual(self.who(facts.GO), "main")
        self.assertEqual(self.who(facts.GO, "Say PROBE-A-BODY."), "main", "a call of its own holds a brief")
        self.assertEqual(self.who("Say PROBE-TWO-WORDS-BODY."), "TWO-WORDS")
        self.assertEqual(self.who(facts.GO, "<fork-boilerplate>"), "fork")
        self.assertEqual(self.who("Say PROBE-A-BODY.", "Write a detailed summary of the conversation"), "summary")
        self.assertEqual(self.who(facts.GO, tools=False), "side")

    def test_a_check_needs_a_request_and_each_on_its_model(self):
        with unittest.mock.patch.object(facts, "seen", [{"who": "A", "model": "claude-opus-5-6", "results": []},
                                                        {"who": "A", "model": "claude-sonnet-5-6", "results": []}]):
            ran = facts.Ran("session 1", 0, "", "")
        self.assertTrue(ran.on("A", "claude"))
        self.assertFalse(ran.on("A", "opus"))
        self.assertFalse(ran.on("B", "opus"), "one that made no request ran on nothing")


class WrongOptions(unittest.TestCase):
    def test_a_mod_that_failed_to_load_for_another_reason_counts_as_not_loaded_whatever_the_option(self):
        def session(*calls, router=None, options=None, **more):
            if router == "mod" and not options:
                raise facts.Broken("loaded no mod")
            return unittest.mock.Mock()
        home = unittest.mock.Mock(session=session, debug=lambda: "hooks module model-router@inline failed to load: SyntaxError: x")
        checks = {text: ok for text, ok in facts.dropped_settings(home) if text.endswith("the mod loads")}
        self.assertEqual([text for text, ok in checks.items() if ok], [])
        options = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["userConfig"]
        self.assertEqual({text.split()[1] for text in checks}, set(options))


@unittest.skipIf(os.name == "nt", "the facts are repeated on macOS and Linux alone")
class Runs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.claude = os.path.join(self.tmp, "claude")

    def claude_that(self, does: str) -> None:
        """A `claude` that asks the endpoint once, then runs `does`."""
        asks = ("import json, os, sys, urllib.request\n"
                f"body = {{'model': 'claude-opus-5-6', 'messages': [{{'role': 'user', 'content': {facts.GO!r}}}], 'tools': [{{'name': 'Bash'}}]}}\n"
                "ask = lambda: urllib.request.urlopen(os.environ['ANTHROPIC_BASE_URL'] + '/v1/messages', json.dumps(body).encode()).read()\n")
        Path(self.claude).write_text(f"#!{sys.executable}\n{asks}{does}\n", encoding="utf-8")
        os.chmod(self.claude, 0o755)

    def play(self, case) -> tuple[int, str]:
        case.__doc__ = "A fact."
        real = shutil.which
        with unittest.mock.patch.dict(facts.CASES, {"mine": case}), contextlib.redirect_stdout(io.StringIO()) as out, \
                unittest.mock.patch.object(facts.shutil, "which", lambda name, **more: self.claude if name == "claude" else real(name, **more)):
            return facts.play("mine"), out.getvalue()

    def test_a_case_passes_only_where_each_of_its_checks_does(self):
        self.claude_that("ask()")

        def case(h):
            yield "it asks", h.session().on("main", "opus")
            yield "and on Fable", h.session().on("main", "fable")
        code, out = self.play(case)
        self.assertEqual(code, 1)
        self.assertIn("  PASS it asks\n  FAIL and on Fable\n", out)
        self.assertIn("session 2: exit 0, requests [('main',", out)

        def right(h):
            yield "it asks", h.session().on("main", "opus")
        self.assertEqual(self.play(right)[0], 0)
        self.assertEqual(self.play(lambda h: iter(()))[0], 1, "a case that checks nothing shows nothing")

    def test_a_check_that_fails_after_a_session_of_several_prompts_shows_what_that_one_did(self):
        self.claude_that("for line in sys.stdin: ask(); print(json.dumps({'type': 'result'}), flush=True)")

        def case(h):
            turns = h.chat("one", "two", sorts={})
            yield "each has its own requests", [turn.models() for turn in turns] == [["claude-opus-5-6"]] * 2
            yield "both were answered", len(turns) == 3
            yield "and the next check runs", True
        code, out = self.play(case)
        self.assertEqual(code, 1)
        self.assertRegex(out, r"  FAIL both were answered\n    session 1: exit 0, requests \[\('main', 'claude-opus-5-6'\), \('main', .*\n  PASS and the next check runs\n")

    def test_whichever_way_a_session_is_started_all_that_it_started_ends_with_it(self):
        pid = Path(self.tmp, "child.pid")
        leaves = ("import subprocess, time\n"
                  f"child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)'], {{}})\nopen({str(pid)!r}, 'w').write(str(child.pid))\n")
        aside = "stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL"
        talks = "'-p' in sys.argv or print(chr(0x276f), flush=True)\nfor line in sys.stdin: ask(); print(json.dumps({'type': 'result'}), flush=True)"
        ways = {"one prompt": lambda h: h.session(), "several prompts": lambda h: h.chat("one", sorts={}), "a terminal": lambda h: h.terminal("one", sorts={})}
        for label, starts in ways.items():
            # A child that holds the session's output must not hold up the end of it either.
            for does, limit, code, says in ((leaves.format("stdin=subprocess.DEVNULL") + "time.sleep(300)", math.ceil(3 * SLOWDOWN), 1, "ran past its time limit"),
                                            (leaves.format(aside) + ("ask()" if label == "one prompt" else talks), 60 * SLOWDOWN, 0, "PASS it ended")):
                with self.subTest(label, says=says):
                    self.claude_that(does)

                    def case(h):
                        starts(h)
                        yield "it ended", True
                    began = time.monotonic()
                    with unittest.mock.patch.object(facts, "SESSION_TIMEOUT", limit):
                        ended, out = self.play(case)
                    child = pid.read_text(encoding="utf-8")
                    left = alive(child)
                    if left:
                        os.kill(int(child), signal.SIGKILL)
                    self.assertEqual((ended, says in out, left), (code, True, False), out)
                    self.assertLess(time.monotonic() - began, limit + 30 * SLOWDOWN)

    def test_a_case_whose_plugin_was_not_installed_shows_nothing(self):
        self.claude_that("if 'plugin' in sys.argv: sys.exit('no such marketplace')\nask()")
        code, out = self.play(lambda h: facts.CASES["last-word"](h))
        self.assertEqual(code, 1)
        self.assertRegex(out, r"\n  FAIL `claude plugin marketplace add \S+` failed: no such marketplace\n$")

    def test_a_session_that_asked_for_nothing_or_whose_mod_did_not_load_shows_nothing(self):
        def case(h):
            yield "no agent ran", not h.session().models("A")
        for does, why in (("print('no such option')", "session 1 sent no request: no such option"),
                          ("ask(); open(sys.argv[sys.argv.index('--debug-file') + 1], 'w').write('hooks module x failed to load')", "loaded no mod")):
            self.claude_that(does)
            code, out = self.play(case)
            self.assertEqual(code, 1)
            self.assertIn(why, out)
            self.assertNotIn("PASS", out)

    def test_a_session_whose_settings_hooks_did_not_run_shows_nothing_of_them(self):
        self.claude_that("ask(); open(sys.argv[sys.argv.index('--debug-file') + 1], 'w').write(os.environ.get('LOG', ''))")

        def case(h):
            yield "past the hooks it runs on Opus", h.session(router="hooks", env={"LOG": "[scripts/hook.sh opened] ran"}).on("main", "opus")
            yield "with them off too", h.session(router="hooks", off=True).on("main", "opus")
            yield "with them not loaded too", h.session(router="hooks").on("main", "opus")
        code, out = self.play(case)
        self.assertEqual((code, out.count("PASS"), "session 3 ran none of the settings hooks" in out), (1, 2, True), out)

    def test_a_session_for_the_shell_guard_shows_nothing_where_the_shell_goes_with_node(self):
        self.claude_that("ask()")
        both = Path(self.tmp, "both")
        both.mkdir()
        for name, tool in (("git", "git"), ("sh", "sh"), ("node", "sh")):
            (both / name).symlink_to(shutil.which(tool))

        def case(h):
            yield "no agent ran", not h.session(router="guard").models("A")
        with unittest.mock.patch.dict(os.environ, {"PATH": str(both)}):
            code, out = self.play(case)
        self.assertEqual((code, "PASS" in out, "`sh` stands beside Node.js here" in out), (1, False, True), out)

    def test_the_cases_print_in_their_order_and_the_last_line_names_what_failed(self):
        script = Path(self.tmp, "each.py")
        script.write_text("import sys, time\nname = sys.argv[1]\ntime.sleep(.3 if name == 'a' else 0)\nprint(name + ': done')\nsys.exit(name == 'b')\n", encoding="utf-8")
        with unittest.mock.patch.object(facts, "__file__", str(script)), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(facts.play_all(["a", "b", "c"], 3), 1)
            self.assertEqual(facts.play_all(["a", "c"], 1), 0)
        self.assertEqual(out.getvalue(), "a: done\nb: done\nc: done\n2 of 3 facts hold. Look at: b\na: done\nc: done\n2 of 2 facts hold\n")

    def test_a_case_that_needs_another_temp_folder_says_so_itself(self):
        for name, folder, says in (("skill-topics", "/tmp/claude-1/s/scratchpad", True), ("allow-list", "/tmp/claude-1/s/scratchpad", False), ("skill-topics", "/tmp", False)):
            with unittest.mock.patch.object(facts, "play", return_value=0), unittest.mock.patch.object(facts.shutil, "which", return_value="x"), \
                    unittest.mock.patch.object(facts.tempfile, "gettempdir", return_value=folder), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(facts.main([name]), 0)
            self.assertEqual("needs a TMPDIR elsewhere" in out.getvalue(), says, (name, folder))

    def test_ctrl_c_reaches_a_case_once(self):
        # A terminal sends it to the whole group. A case that got it there and SIGTERM from `play_all` would stop cleaning up half way.
        script = Path(self.tmp, "each.py")
        script.write_text("import os\nprint(os.getpgrp() == os.getpid())\n", encoding="utf-8")
        with unittest.mock.patch.object(facts, "__file__", str(script)), contextlib.redirect_stdout(io.StringIO()) as out:
            facts.play_all(["a"], 1)
        self.assertEqual(out.getvalue(), "True\n1 of 1 facts hold\n")

    def test_an_end_from_outside_leaves_no_session_and_no_folder(self):
        for slow in ("claude", "git"):  # as a session runs, and as its home is made
            with self.subTest(slow=slow):
                bin_, pid = Path(self.tmp, f"slow-{slow}"), Path(self.tmp, f"{slow}.pid")
                bin_.mkdir()
                (bin_ / "claude").write_text("#!/bin/sh\n", encoding="utf-8")
                (bin_ / slow).write_text(f"#!/bin/sh\necho $$ > '{pid}.new'; mv '{pid}.new' '{pid}'\nexec sleep 60\n", encoding="utf-8")
                for one in bin_.iterdir():
                    one.chmod(0o755)
                env = {**os.environ, "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}", "TMPDIR": self.tmp}
                run = subprocess.Popen([sys.executable, str(ROOT / "tools" / "facts.py"), "allow-list"], env=env, stdout=subprocess.DEVNULL)
                try:
                    until = time.monotonic() + 20 * SLOWDOWN
                    while not pid.exists() and time.monotonic() < until:
                        time.sleep(0.05)
                    run.terminate()
                    self.assertEqual(run.wait(timeout=30 * SLOWDOWN), 143)
                finally:
                    run.kill()
                self.assertFalse(facts.runs(pid.read_text(encoding="utf-8")))
                self.assertEqual(list(Path(self.tmp).glob("facts-*")), [])

    def test_a_name_no_case_has_is_refused_and_the_list_prints_each_fact(self):
        with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as raised:
            facts.main(["allow-list", "nothing"])
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("no case is named nothing", err.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(facts.main(["--list"]), 0)
        self.assertEqual([line.split(":")[0] for line in out.getvalue().splitlines()], list(facts.CASES))
