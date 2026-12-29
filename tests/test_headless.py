"""The environment and the time limit the live tools give a headless session, with children this file starts itself.
Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import contextlib
import math
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
from pathlib import Path

from support import ROOT, SLOWDOWN, alive

sys.path.insert(0, str(ROOT / "tools"))
import headless  # noqa: E402

SLEEP = [sys.executable, "-c", "import time; time.sleep(30)"]
_REAL_POPEN = subprocess.Popen


def _kill_quietly(pid: int) -> None:
    with contextlib.suppress(OSError):
        os.kill(pid, signal.SIGKILL)


class SessionEnv(unittest.TestCase):
    """Only names are compared, so a failure never shows a value."""

    def names(self, extra: dict, given: dict | None = None) -> set:
        with unittest.mock.patch.dict(os.environ, extra):
            env = headless.session_env(str(Path("home")), str(Path("home", "config")), given or {})
        return {name.upper() for name in env}

    def test_the_names_that_steer_a_session_are_dropped_in_any_case(self):
        dropped = {"ANTHROPIC_MRTEST": "x", "anthropic_mrtest_lower": "x", "CLAUDE_MRTEST": "x", "ClaudeMrTest": "x",
                   "CLAUDE_CODE_OAUTH_TOKEN": "x", "EVAL_MRTEST": "x", "eval_mrtest_lower": "x", "AWS_PROFILE": "x", "DISABLE_COMPACT": "x"}
        names = self.names(dropped)
        self.assertEqual(sorted(name for name in names if name.startswith(("ANTHROPIC_", "AWS_", "CLAUDE", "DISABLE_", "EVAL_"))
                                and name not in ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_TMPDIR", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC",
                                                 "CLAUDE_CODE_DISABLE_CLAUDE_MDS", "CLAUDE_CODE_DISABLE_AUTO_MEMORY", "DISABLE_TELEMETRY", "DISABLE_AUTOUPDATER")), [])

    def test_other_names_are_kept(self):
        names = self.names({"MRTEST_KEPT": "x", "X_ANTHROPIC_MRTEST": "x", "EVALUATE_MRTEST": "x"})
        self.assertTrue({"MRTEST_KEPT", "X_ANTHROPIC_MRTEST", "EVALUATE_MRTEST"} <= names)

    def test_the_given_names_and_the_fixed_settings_are_set(self):
        names = self.names({}, {"ANTHROPIC_API_KEY": "k", "AWS_REGION": "r"})
        self.assertTrue({"ANTHROPIC_API_KEY", "AWS_REGION", "HOME", "USERPROFILE", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_TMPDIR", "DISABLE_TELEMETRY",
                         "DISABLE_AUTOUPDATER", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC",
                         "CLAUDE_CODE_DISABLE_CLAUDE_MDS", "CLAUDE_CODE_DISABLE_AUTO_MEMORY"} <= names)

    def test_a_session_on_this_machines_endpoint_asks_no_proxy_for_it_and_a_real_one_keeps_the_persons_choice(self):
        proxies = {"HTTP_PROXY": "http://127.0.0.1:9", "no_proxy": "example.com", "NO_PROXY": "example.com"}
        with unittest.mock.patch.dict(os.environ, proxies):
            local = headless.session_env("home", "config", {"ANTHROPIC_BASE_URL": "http://127.0.0.1:8080"})
            real = headless.session_env("home", "config", {"ANTHROPIC_API_KEY": "k"})
        self.assertEqual([local["NO_PROXY"], local["no_proxy"]], ["127.0.0.1"] * 2)
        self.assertEqual([real["HTTP_PROXY"], real["NO_PROXY"]], ["http://127.0.0.1:9", "example.com"])


class Throwaway(unittest.TestCase):
    def test_an_interrupt_during_the_setup_after_the_home_is_made_still_removes_it(self):
        real = tempfile.mkdtemp
        with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.object(tempfile, "mkdtemp", lambda: real(dir=tmp)), \
                unittest.mock.patch.object(headless, "session_env", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt), headless.throwaway({}):
                pass
            self.assertEqual(os.listdir(tmp), [])

    def test_a_version_call_that_hangs_shows_as_unknown(self):
        with unittest.mock.patch.object(headless, "run_limited", return_value=(subprocess.CompletedProcess([], -1, "", ""), True)):
            self.assertTrue(headless.versions("claude").endswith("Claude Code unknown"))


class Running(unittest.TestCase):
    def test_all_that_a_process_started_ends_with_the_block_however_that_ends(self):
        code = ("import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "
                "print('up', flush=True); time.sleep({})")
        for sleeps, raises in ((60, None), (60, KeyboardInterrupt), *(((0, None),) if os.name != "nt" else ())):  # taskkill finds no tree once the child has exited
            with self.subTest(sleeps=sleeps, raises=raises):
                with self.assertRaises(raises) if raises else contextlib.nullcontext(), \
                        headless.running([sys.executable, "-c", code.format(sleeps)], stdout=subprocess.PIPE) as proc:
                    out, proc.stdout = proc.stdout, None  # else the block closes it
                    self.assertEqual(out.readline().strip(), b"up")
                    if not sleeps:
                        proc.wait(timeout=30 * SLOWDOWN)
                    if raises:
                        raise raises
                start = time.monotonic()
                with out:
                    self.assertEqual(out.read(), b"")  # it ends once nobody holds the pipe
                self.assertLess(time.monotonic() - start, 10)


    def test_a_block_runs_in_a_thread_beside_the_main_one(self):
        def run():
            with headless.running([sys.executable, "-c", "pass"]) as proc:
                proc.wait(timeout=60 * SLOWDOWN)
            ended.append(proc.returncode)

        ended = []
        thread = threading.Thread(target=run)
        thread.start()
        thread.join()
        self.assertEqual(ended, [0])


class RunLimited(unittest.TestCase):
    def test_a_quick_command_returns_its_output(self):
        done, timed_out = headless.run_limited([sys.executable, "-c", "print('ok')"], 30)
        self.assertEqual((timed_out, done.returncode, done.stdout.strip()), (False, 0, "ok"))

    @unittest.skipIf(os.name == "nt", "taskkill finds no tree once the child has exited")
    def test_a_background_job_left_by_a_command_that_exits_is_ended(self):
        done, _ = headless.run_limited(["sh", "-c", "sleep 30 >/dev/null 2>&1 & echo $!"], 30)
        job = int(done.stdout.strip())
        self.addCleanup(_kill_quietly, job)
        deadline = time.monotonic() + 10 * SLOWDOWN
        while time.monotonic() < deadline and alive(job):
            time.sleep(0.05)
        self.assertFalse(alive(job))

    def test_an_interrupt_while_waiting_ends_the_child_and_propagates(self):
        started = []

        class Interrupted(_REAL_POPEN):
            def communicate(self, input=None, timeout=None):
                if self.args == SLEEP and self.returncode is None and not started:
                    started.append(self)
                    raise KeyboardInterrupt
                return super().communicate(input, timeout)

        with unittest.mock.patch.object(headless.subprocess, "Popen", Interrupted):
            with self.assertRaises(KeyboardInterrupt):
                headless.run_limited(SLEEP, 30)
        proc = started[0]
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        self.assertIsNotNone(proc.wait(timeout=10 * SLOWDOWN))
        self.assertEqual((proc.stdin.closed, proc.stdout.closed, proc.stderr.closed), (True,) + (os.name != "nt",) * 2)

    @unittest.skipIf(os.name == "nt", "Windows ends a process without running a SIGTERM handler")
    def test_a_signal_that_lands_while_the_child_is_being_started_ends_it_too(self):
        # A shell starts a background job with Ctrl-C ignored, and the tests may be one.
        self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler))
        self.addCleanup(signal.signal, signal.SIGHUP, signal.signal(signal.SIGHUP, signal.SIG_DFL))
        for sent, ends in ((signal.SIGTERM, SystemExit), (signal.SIGHUP, SystemExit), (signal.SIGINT, KeyboardInterrupt)):
            started = []

            class Starting(_REAL_POPEN):
                def __init__(self, argv, **kwargs):
                    super().__init__(argv, **kwargs)
                    if argv == SLEEP:
                        started.append(self)
                        os.kill(os.getpid(), sent)  # before the caller has the process to end

            with self.subTest(sent=sent), unittest.mock.patch.object(headless.subprocess, "Popen", Starting), \
                    self.assertRaises(ends), headless.sigterm_exits():
                headless.run_limited(SLEEP, 30)
            self.addCleanup(lambda proc=started[0]: proc.poll() is None and proc.kill())
            self.assertIsNotNone(started[0].poll(), "the child outlived the tool")

    def test_a_signal_is_told_of_also_where_nothing_could_be_started(self):
        self.addCleanup(signal.signal, signal.SIGINT, signal.signal(signal.SIGINT, signal.default_int_handler))

        def fails(*_, **__):
            signal.getsignal(signal.SIGINT)(signal.SIGINT, None)
            raise OSError("no such file")
        with unittest.mock.patch.object(headless.subprocess, "Popen", fails), self.assertRaises(KeyboardInterrupt):
            headless.run_limited(SLEEP, 30)
        self.assertIs(signal.getsignal(signal.SIGINT), signal.default_int_handler)

    def interrupted_with_a_failing_kill(self, windows: bool):
        proc = unittest.mock.Mock(pid=4242)
        proc.communicate.side_effect = KeyboardInterrupt

        def kill_fails(proc, windows):
            raise OSError("access denied")

        with unittest.mock.patch.object(headless.subprocess, "Popen", return_value=proc), \
                unittest.mock.patch.object(headless, "kill_tree", kill_fails):
            with self.assertRaises(KeyboardInterrupt):
                headless.run_limited(SLEEP, 30, windows=windows)
        proc.wait.assert_called_once_with(timeout=10)
        return proc

    def test_a_kill_that_fails_on_an_interrupt_keeps_the_interrupt_and_closes_the_pipes(self):
        proc = self.interrupted_with_a_failing_kill(windows=False)
        for pipe in (proc.stdin, proc.stdout, proc.stderr):
            pipe.close.assert_called_once_with()

    def test_on_windows_an_interrupt_closes_only_stdin(self):
        proc = self.interrupted_with_a_failing_kill(windows=True)
        proc.stdin.close.assert_called_once_with()
        proc.stdout.close.assert_not_called()
        proc.stderr.close.assert_not_called()

    def test_an_error_from_popen_propagates_with_no_kill(self):
        kill = unittest.mock.Mock()
        with unittest.mock.patch.object(headless.subprocess, "Popen", side_effect=OSError("no such file")), \
                unittest.mock.patch.object(headless, "kill_tree", kill):
            with self.assertRaises(OSError):
                headless.run_limited(SLEEP, 30)
        kill.assert_not_called()

    def test_the_child_starts_its_own_session_except_on_windows(self):
        for windows in (True, False):
            with unittest.mock.patch.object(headless.subprocess, "Popen") as popen, unittest.mock.patch.object(headless, "end_group"):
                popen.return_value.communicate.return_value = ("", "")
                headless.run_limited(["claude"], 5, windows=windows)
            self.assertEqual(popen.call_args.kwargs["start_new_session"], not windows)

    def test_a_tree_that_keeps_the_pipes_after_the_kill_gives_up_with_what_was_read(self):
        with unittest.mock.patch.object(headless.subprocess, "Popen") as popen, unittest.mock.patch.multiple(headless, kill_tree=unittest.mock.DEFAULT, end_group=unittest.mock.DEFAULT):
            popen.return_value.communicate.side_effect = subprocess.TimeoutExpired("claude", 5, output=b"partial")
            done, timed_out = headless.run_limited(["claude"], 5)
        self.assertEqual((timed_out, done.returncode, done.stdout), (True, -1, "partial"))

    def test_a_real_tree_with_a_grandchild_holding_the_pipe_is_ended_at_the_limit(self):
        # The child starts a grandchild that inherits the pipes, as cmd.exe's child does under a .cmd shim.
        code = "import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); time.sleep(30)"
        start = time.monotonic()
        done, timed_out = headless.run_limited([sys.executable, "-c", code], 1)
        self.assertEqual((timed_out, done.returncode), (True, -1))
        self.assertLess(time.monotonic() - start, 20 * SLOWDOWN)

    @unittest.skipIf(os.name == "nt", "taskkill finds every child of a process")
    def test_a_command_in_a_group_of_its_own_is_ended_by_the_session_that_gets_a_moment_to(self):
        # Claude Code starts each shell command so, and ends it when it is asked to end itself.
        code = ("import signal, subprocess, sys, time\njob = subprocess.Popen(['sleep', '60'], start_new_session=True)\n"
                "signal.signal(signal.SIGTERM, lambda *_: (job.kill(), sys.exit(1)))\nprint(job.pid, flush=True)\ntime.sleep(60)")
        done, timed_out = headless.run_limited([sys.executable, "-c", code], math.ceil(3 * SLOWDOWN))
        job = int(done.stdout.strip())
        self.addCleanup(_kill_quietly, job)
        deadline = time.monotonic() + 10 * SLOWDOWN
        while time.monotonic() < deadline and alive(job):
            time.sleep(0.05)
        self.assertEqual((timed_out, alive(job)), (True, False))


class SigtermExits(unittest.TestCase):
    def earlier_handlers(self):
        """The handler before, as Python set it and as None, which getsignal reports for one set outside Python."""
        self.addCleanup(signal.signal, signal.SIGTERM, signal.getsignal(signal.SIGTERM) or signal.SIG_DFL)
        real, calls = signal.signal, []
        real(signal.SIGTERM, lambda signum, frame: None)  # a handler of Python's own, which restoring SIG_DFL would lose

        def install(signum, handler):
            calls.append(handler)
            was = real(signum, handler)
            return None if len(calls) == 1 else was

        return [(signal.getsignal(signal.SIGTERM), contextlib.nullcontext()),
                (None, unittest.mock.patch.object(headless.signal, "signal", install))]

    @unittest.skipIf(os.name == "nt", "Windows ends a process without running a SIGTERM handler")
    def test_after_the_first_sigterm_a_second_is_ignored_until_the_handler_is_restored(self):
        for before, outside in self.earlier_handlers():
            with self.subTest(before=before), outside:
                with headless.sigterm_exits():
                    with self.assertRaises(SystemExit):
                        headless._exit(signal.SIGTERM, None)
                    self.assertIs(signal.getsignal(signal.SIGTERM), signal.SIG_IGN)
                self.assertIs(signal.getsignal(signal.SIGTERM), signal.SIG_DFL if before is None else before)

    @unittest.skipIf(os.name == "nt", "Windows has no SIGHUP")
    def test_a_closed_terminal_ends_it_like_sigterm_but_not_under_nohup(self):
        self.addCleanup(signal.signal, signal.SIGHUP, signal.getsignal(signal.SIGHUP) or signal.SIG_DFL)
        signal.signal(signal.SIGHUP, signal.SIG_DFL)
        with self.assertRaises(SystemExit) as caught, headless.sigterm_exits():
            os.kill(os.getpid(), signal.SIGHUP)
        self.assertEqual((caught.exception.code, signal.getsignal(signal.SIGHUP)), (128 + signal.SIGHUP, signal.SIG_DFL))
        signal.signal(signal.SIGHUP, signal.SIG_IGN)
        with headless.sigterm_exits():
            os.kill(os.getpid(), signal.SIGHUP)
        self.assertEqual(signal.getsignal(signal.SIGHUP), signal.SIG_IGN)

    def test_on_windows_the_handler_is_left_as_it_was(self):
        before = signal.getsignal(signal.SIGTERM)
        with headless.sigterm_exits(windows=True):
            self.assertIs(signal.getsignal(signal.SIGTERM), before)

    @unittest.skipIf(os.name == "nt", "Windows ends a process without running a SIGTERM handler")
    def test_sigterm_while_the_child_runs_ends_the_child_exits_143_and_restores_the_handler(self):
        started = []

        class Terminated(_REAL_POPEN):
            def communicate(self, input=None, timeout=None):
                # Only sent while this test's handler is set, so it can never end the test runner.
                if self.args == SLEEP and not started and signal.getsignal(signal.SIGTERM) is headless._exit:
                    started.append(self)
                    os.kill(os.getpid(), signal.SIGTERM)
                return super().communicate(input, timeout)

        for before, outside in self.earlier_handlers():
            with self.subTest(before=before), outside:
                started.clear()
                with unittest.mock.patch.object(headless.subprocess, "Popen", Terminated):
                    with self.assertRaises(SystemExit) as caught, headless.sigterm_exits():
                        headless.run_limited(SLEEP, 30)
                self.assertEqual(caught.exception.code, 143)
                self.assertIs(signal.getsignal(signal.SIGTERM), signal.SIG_DFL if before is None else before)
                proc = started[0]
                self.addCleanup(lambda proc=proc: proc.poll() is None and proc.kill())
                self.assertIsNotNone(proc.wait(timeout=10 * SLOWDOWN))
                self.assertTrue(proc.stdin.closed and proc.stdout.closed and proc.stderr.closed)


class KillTree(unittest.TestCase):
    def proc(self):
        return unittest.mock.Mock(pid=4242)

    def test_on_windows_taskkill_ends_the_tree_and_where_it_fails_the_child_alone_is_killed(self):
        for code in (0, 128):
            proc = self.proc()
            with unittest.mock.patch.object(headless.subprocess, "run", return_value=subprocess.CompletedProcess([], code)) as run:
                headless.kill_tree(proc, windows=True)
            self.assertEqual(run.call_args[0][0], ["taskkill", "/T", "/F", "/PID", "4242"])
            self.assertEqual(proc.kill.called, bool(code))

    def test_elsewhere_the_process_group_is_asked_to_end_then_killed(self):
        killed = getattr(signal, "SIGKILL", signal.SIGTERM)
        for waited in (None, subprocess.TimeoutExpired("claude", 5), KeyboardInterrupt()):
            proc = self.proc()
            proc.wait.side_effect = waited
            with unittest.mock.patch.object(headless.os, "killpg", create=True) as killpg, \
                    self.assertRaises(KeyboardInterrupt) if isinstance(waited, KeyboardInterrupt) else contextlib.nullcontext():
                headless.kill_tree(proc, windows=False)
            self.assertEqual([call.args for call in killpg.call_args_list], [(4242, signal.SIGTERM), (4242, killed)], waited)
            proc.kill.assert_not_called()

    def test_a_failed_tree_kill_falls_back_to_killing_the_child(self):
        for windows, target in ((True, "run"), (False, "killpg")):
            proc = self.proc()
            owner = headless.subprocess if windows else headless.os
            with unittest.mock.patch.object(owner, target, side_effect=OSError, create=True):
                headless.kill_tree(proc, windows=windows)
            proc.kill.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
