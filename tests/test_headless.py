"""The environment and the time limit the live tools give a headless session, with children this file starts itself.
Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import time
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import headless  # noqa: E402
from support import SLOWDOWN, FakeProc  # noqa: E402

SLEEP = [sys.executable, "-c", "import time; time.sleep(30)"]
_REAL_POPEN = subprocess.Popen


def _alive(pid: int) -> bool:
    """Whether `pid` still runs; a zombie waiting for init to reap it has ended."""
    state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(state) and not state.startswith("Z")


def _kill_quietly(pid: int) -> None:
    with contextlib.suppress(OSError):
        os.kill(pid, signal.SIGKILL)


class SessionEnv(unittest.TestCase):
    """Only names are compared, so a failure never shows a value."""

    def names(self, extra: dict, given: dict | None = None) -> set:
        with unittest.mock.patch.dict(os.environ, extra):
            env = headless.session_env(str(Path("home")), str(Path("home", "config")), given or {})
        return {name.upper() for name in env}

    def test_claude_anthropic_and_eval_names_are_dropped_in_any_case(self):
        dropped = {"ANTHROPIC_MRTEST": "x", "anthropic_mrtest_lower": "x", "CLAUDE_MRTEST": "x", "ClaudeMrTest": "x",
                   "CLAUDE_CODE_OAUTH_TOKEN": "x", "EVAL_MRTEST": "x", "eval_mrtest_lower": "x"}
        names = self.names(dropped)
        self.assertEqual(sorted(name for name in names if name.startswith(("ANTHROPIC_", "CLAUDE", "EVAL_"))
                                and name not in ("CLAUDE_CONFIG_DIR", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC",
                                                 "CLAUDE_CODE_DISABLE_CLAUDE_MDS", "CLAUDE_CODE_DISABLE_AUTO_MEMORY")), [])

    def test_other_names_are_kept(self):
        names = self.names({"MRTEST_KEPT": "x", "X_ANTHROPIC_MRTEST": "x", "EVALUATE_MRTEST": "x"})
        self.assertTrue({"MRTEST_KEPT", "X_ANTHROPIC_MRTEST", "EVALUATE_MRTEST"} <= names)

    def test_the_given_names_and_the_fixed_settings_are_set(self):
        names = self.names({}, {"ANTHROPIC_API_KEY": "k"})
        self.assertTrue({"ANTHROPIC_API_KEY", "HOME", "USERPROFILE", "CLAUDE_CONFIG_DIR", "DISABLE_TELEMETRY",
                         "DISABLE_AUTOUPDATER", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC",
                         "CLAUDE_CODE_DISABLE_CLAUDE_MDS", "CLAUDE_CODE_DISABLE_AUTO_MEMORY"} <= names)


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
        while time.monotonic() < deadline and _alive(job):
            time.sleep(0.05)
        self.assertFalse(_alive(job))

    def test_a_slow_command_is_ended_at_the_limit_with_one_tree_kill(self):
        killed = []
        real = headless.kill_tree
        with unittest.mock.patch.object(headless, "kill_tree", lambda proc, windows: (killed.append(proc.args), real(proc, windows))):
            start = time.monotonic()
            done, timed_out = headless.run_limited(SLEEP, 1)
        self.assertEqual((timed_out, done.returncode, killed), (True, -1, [SLEEP]))
        self.assertLess(time.monotonic() - start, 20 * SLOWDOWN)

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

    def test_an_interrupt_waits_for_the_child_after_the_kill(self):
        calls = []

        class Fake:
            pid = 4242
            stdin = stdout = stderr = None

            def communicate(self, input=None, timeout=None):
                raise KeyboardInterrupt

            def wait(self, timeout=None):
                calls.append("wait")
                raise subprocess.TimeoutExpired(SLEEP, timeout)

        with unittest.mock.patch.object(headless.subprocess, "Popen", return_value=Fake()), \
                unittest.mock.patch.object(headless, "kill_tree", lambda proc, windows: calls.append("kill")):
            with self.assertRaises(KeyboardInterrupt):
                headless.run_limited(SLEEP, 30)
        self.assertEqual(calls, ["kill", "wait"])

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
            proc = type("Proc", (FakeProc,), {"calls": [], "hangs": set(), "stubborn": False})
            with unittest.mock.patch.object(headless.subprocess, "Popen", proc), \
                    unittest.mock.patch.object(headless, "end_group"):
                headless.run_limited(["claude"], 5, windows=windows)
            self.assertEqual(proc.calls[0].kwargs["start_new_session"], not windows)

    def test_a_tree_that_keeps_the_pipes_after_the_kill_gives_up_with_what_was_read(self):
        proc = type("Proc", (FakeProc,), {"calls": [], "hangs": {"session"}, "stubborn": True})
        with unittest.mock.patch.object(headless.subprocess, "Popen", proc), \
                unittest.mock.patch.object(headless, "kill_tree"):
            done, timed_out = headless.run_limited(["claude"], 5)
        self.assertEqual((timed_out, done.returncode, done.stdout), (True, -1, "partial"))

    def test_a_real_tree_with_a_grandchild_holding_the_pipe_is_ended_at_the_limit(self):
        # The child starts a grandchild that inherits the pipes, as cmd.exe's child does under a .cmd shim.
        code = "import subprocess, sys, time; subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); time.sleep(30)"
        start = time.monotonic()
        done, timed_out = headless.run_limited([sys.executable, "-c", code], 1)
        self.assertTrue(timed_out)
        self.assertLess(time.monotonic() - start, 20 * SLOWDOWN)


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

    def test_the_handler_exits_with_128_plus_the_signal(self):
        self.addCleanup(signal.signal, signal.SIGTERM, signal.getsignal(signal.SIGTERM) or signal.SIG_DFL)
        with self.assertRaises(SystemExit) as caught:
            headless._exit(signal.SIGTERM, None)
        self.assertEqual(caught.exception.code, 128 + signal.SIGTERM)

    @unittest.skipIf(os.name == "nt", "Windows ends a process without running a SIGTERM handler")
    def test_after_the_first_sigterm_a_second_is_ignored_until_the_handler_is_restored(self):
        for before, outside in self.earlier_handlers():
            with self.subTest(before=before), outside:
                with headless.sigterm_exits():
                    with self.assertRaises(SystemExit):
                        headless._exit(signal.SIGTERM, None)
                    self.assertIs(signal.getsignal(signal.SIGTERM), signal.SIG_IGN)
                self.assertIs(signal.getsignal(signal.SIGTERM), signal.SIG_DFL if before is None else before)

    def test_a_handler_not_set_from_python_comes_back_as_the_default_and_the_exit_is_kept(self):
        with unittest.mock.patch.object(headless.signal, "signal", return_value=None) as install:
            with self.assertRaises(SystemExit) as caught, headless.sigterm_exits(windows=False):
                raise SystemExit(143)
        self.assertEqual(caught.exception.code, 143)
        self.assertEqual(install.call_args_list, [unittest.mock.call(signal.SIGTERM, headless._exit),
                                                  unittest.mock.call(signal.SIGTERM, signal.SIG_DFL)])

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

    def test_on_windows_taskkill_ends_the_tree(self):
        proc = self.proc()
        with unittest.mock.patch.object(headless.subprocess, "run", return_value=subprocess.CompletedProcess([], 0)) as run:
            headless.kill_tree(proc, windows=True)
        self.assertEqual(run.call_args[0][0], ["taskkill", "/T", "/F", "/PID", "4242"])
        proc.kill.assert_not_called()

    def test_elsewhere_the_process_group_is_killed(self):
        proc = self.proc()
        with unittest.mock.patch.object(headless.os, "killpg", create=True) as killpg:
            headless.kill_tree(proc, windows=False)
        self.assertEqual(killpg.call_args[0][0], 4242)
        proc.kill.assert_not_called()

    def test_a_failed_tree_kill_falls_back_to_killing_the_child(self):
        for windows, target in ((True, "run"), (False, "killpg")):
            proc = self.proc()
            owner = headless.subprocess if windows else headless.os
            with unittest.mock.patch.object(owner, target, side_effect=OSError, create=True):
                headless.kill_tree(proc, windows=windows)
            proc.kill.assert_called_once_with()

    def test_a_failing_taskkill_falls_back_to_killing_the_child(self):
        proc = unittest.mock.Mock(pid=4242)
        failed = subprocess.CompletedProcess(["taskkill"], 128, b"", b"")
        with unittest.mock.patch.object(headless.subprocess, "run", return_value=failed) as run:
            headless.kill_tree(proc, windows=True)
        self.assertEqual(run.call_args[0][0], ["taskkill", "/T", "/F", "/PID", "4242"])
        proc.kill.assert_called_once_with()

    def test_a_child_this_test_started_is_ended(self):
        windows = os.name == "nt"
        proc = subprocess.Popen(SLEEP, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=not windows)
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        headless.kill_tree(proc, windows)
        self.assertIsNotNone(proc.wait(timeout=10 * SLOWDOWN))


if __name__ == "__main__":
    unittest.main()
