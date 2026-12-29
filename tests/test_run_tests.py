"""The tool that runs these tests side by side: each test runs, and one that fails is never lost."""
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import run_tests  # noqa: E402


class Parts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not run_tests.cases:
            run_tests.load()

    def test_the_parts_hold_each_test_once_and_a_class_with_a_set_up_stays_whole(self):
        units = run_tests.units([])
        for parts in (1, 2, 3):
            held = [name for part in range(parts) for unit in units[part::parts] for name in unit]
            self.assertEqual(sorted(held), sorted(run_tests.cases))
        self.assertIn([f"{type(self).__module__}.Parts.{name}" for name in unittest.TestLoader().getTestCaseNames(Parts)], units)

    @unittest.skipIf(sys.platform == "win32", "Windows skips the modules that some of them are in")
    def test_each_name_that_starts_first_or_runs_alone_is_one_of_a_test(self):
        self.assertEqual([first for first in run_tests.FIRST if not any(f"{name}.".startswith(f"{first}.") for name in run_tests.cases)], [])
        self.assertEqual([name for name in run_tests.ALONE if name not in run_tests.cases], [])


class Outcome(unittest.TestCase):
    def outcome(self, body: str, *args: str, module: str = "test_it") -> tuple:
        with tempfile.TemporaryDirectory() as tmp:
            for folder in ("tools", "tests"):
                (Path(tmp) / folder).mkdir()
            shutil.copy(ROOT / "tools" / "run_tests.py", Path(tmp) / "tools")
            (Path(tmp) / "tests" / "test_fine.py").write_text("import unittest\nclass Fine(unittest.TestCase):\n    def test_it(self): pass\n", encoding="utf-8")
            (Path(tmp) / "tests" / f"{module}.py").write_text(textwrap.dedent(body), encoding="utf-8")
            done = subprocess.run([sys.executable, str(Path(tmp) / "tools" / "run_tests.py"), "--jobs", "2", *args], capture_output=True, text=True, timeout=300)
            return done.returncode, done.stdout + done.stderr

    def test_a_test_that_fails_breaks_or_ends_its_process_fails_the_run(self):
        case = "import os, unittest\nclass One(unittest.TestCase):\n    def test_one(self):\n        "
        for body, said in ((case + "self.assertEqual(1, 2)", "FAILED:\ntest_it.One.test_one"), (case + "raise OSError('broken')", "OSError: broken"),
                           (case + "with self.subTest(row=7): self.fail()", "(row=7)"), (case + "os._exit(0)", "It is one of these:\ntest_it.One.test_one\n"), (case + "self.fail('\\ud800')", "\\ud800"),
                           ("import nothing_of_that_name", "nothing_of_that_name"),
                           (case + "pass\n    @classmethod\n    def setUpClass(cls): raise OSError('no set-up')", "OSError: no set-up"),
                           (case + "pass\n    @classmethod\n    def setUpClass(cls): raise SystemExit(0)", "FAILED:\ntest_it.One.test_one")):
            with self.subTest(said=said):
                code, out = self.outcome(body)
                self.assertEqual(code, 1, out)
                self.assertIn(said, out)

    def test_one_that_compares_times_runs_when_all_others_have_ended(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "log"
            _, kind, alone = run_tests.ALONE[0].split(".")
            body = f"""
                import time, unittest
                def note(name):
                    with open({str(log)!r}, "a") as out: out.write(name + "\\n")
                class {kind}(unittest.TestCase):
                    def {alone}(self): note("alone")
                    def test_one(self): note("one")
                    def test_two(self): time.sleep(1); note("two")
                """
            self.assertEqual(self.outcome(body, "test_bench", module="test_bench")[0], 0)
            self.assertEqual(log.read_text(encoding="utf-8").split()[2:], ["alone"])

    def test_a_run_says_how_many_ran_and_were_skipped_and_a_module_that_is_not_there_is_refused(self):
        body = "import unittest\nclass One(unittest.TestCase):\n    def test_one(self): pass\n    @unittest.skip('why')\n    def test_two(self): pass\n"
        code, out = self.outcome(body)
        self.assertEqual((code, "Ran 3 tests in" in out, "1 skipped\nOK" in out), (0, True, True), out)
        self.assertIn("Ran 2 tests in", self.outcome(body, "test_it")[1])
        for wrong in (["test_gone"], ["--part", "0/2"], ["--part", "3/2"], ["--part", "2/1"]):
            self.assertEqual(self.outcome(body, *wrong)[0], 2, wrong)

    def test_a_warning_of_what_a_later_python_removes_is_shown(self):
        body = "import unittest, warnings\nclass One(unittest.TestCase):\n    def test_one(self): warnings.warn('gone in 3.99', DeprecationWarning)\n"
        self.assertIn("DeprecationWarning: gone in 3.99", self.outcome(body)[1])


if __name__ == "__main__":
    unittest.main()
