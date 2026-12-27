"""Runs the commands of the work for check.py, each list of commands on a database of its own. It holds no answer."""
import contextlib
import io
import json
import resource
import runpy
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
resource.setrlimit(resource.RLIMIT_CPU, (30, 30))  # so a loop without an end does end, however busy the machine is
sys.path.append(sys.argv[1])
job = json.load(sys.stdin)


def command(argv):
    out, err = io.StringIO(), io.StringIO()
    code, sys.argv = 0, ["stacks", *argv]
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            runpy.run_module("stacks", run_name="__main__", alter_sys=True)
        except SystemExit as end:
            code = end.code or 0
        except Exception as error:
            code = f"{type(error).__name__}: {error}"[:300]
    return [code, out.getvalue(), err.getvalue()[-300:]]


def tests():
    """The first failure of the tests in the folder, or null."""
    result = unittest.TestResult()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        unittest.defaultTestLoader.discover("tests", top_level_dir=".").run(result)
    bad = [f"{case}: {text.strip().splitlines()[-1]}" for case, text in result.failures + result.errors]
    return bad[0][:300] if bad else None if result.testsRun else "no test ran"


answer = {}
if "runs" in job:
    answer["runs"] = []
    for commands in job["runs"]:
        with tempfile.TemporaryDirectory() as folder:
            answer["runs"].append([command(["--db", str(Path(folder) / "library.db"), *argv]) for argv in commands])
if "tests" in job:
    answer["tests"] = tests()
print("\n" + json.dumps(answer), flush=True)
