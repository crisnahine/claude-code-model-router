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

    def test_a_slow_command_is_ended_at_the_limit_and_only_its_own_tree_is_killed(self):
        killed = []
        real = headless.kill_tree
        with unittest.mock.patch.object(headless, "kill_tree", lambda proc, windows: (killed.append(proc.args), real(proc, windows))):
            start = time.monotonic()
            done, timed_out = headless.run_limited(SLEEP, 1)
        self.assertEqual((timed_out, done.returncode, killed), (True, -1, [SLEEP]))
        self.assertLess(time.monotonic() - start, 20)


class KillTree(unittest.TestCase):
    def test_a_child_this_test_started_is_ended(self):
        windows = os.name == "nt"
        proc = subprocess.Popen(SLEEP, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=not windows)
        self.addCleanup(lambda: proc.poll() is None and proc.kill())
        headless.kill_tree(proc, windows)
        self.assertIsNotNone(proc.wait(timeout=10))


if __name__ == "__main__":
    unittest.main()
