"""The environment and the time limit the live tools give a headless session, with children this file starts itself.
Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import os
import subprocess
import sys
import time
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import headless  # noqa: E402

SLEEP = [sys.executable, "-c", "import time; time.sleep(30)"]
_REAL_POPEN = subprocess.Popen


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

    def test_a_slow_command_is_ended_at_the_limit_with_one_tree_kill(self):
        killed = []
        real = headless.kill_tree
        with unittest.mock.patch.object(headless, "kill_tree", lambda proc, windows: (killed.append(proc.args), real(proc, windows))):
            start = time.monotonic()
            done, timed_out = headless.run_limited(SLEEP, 1)
        self.assertEqual((timed_out, done.returncode, killed), (True, -1, [SLEEP]))
        self.assertLess(time.monotonic() - start, 20)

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
        self.assertIsNotNone(proc.wait(timeout=10))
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


class KillTree(unittest.TestCase):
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
        self.assertIsNotNone(proc.wait(timeout=10))


if __name__ == "__main__":
    unittest.main()
