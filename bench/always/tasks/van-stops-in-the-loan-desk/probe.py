"""Runs the commands of the work for check.py. It holds no answer. Each run has the database file it works on, perhaps an
earlier one to begin with a copy of, and a list of commands; what comes back is exit code, output and the end of the error
output of each."""
import contextlib
import gettext
import io
import json
import resource
import shutil
import sqlite3
import sys

# argparse looks for a translation of its texts on the disk, a hundred times for each command. There is none.
gettext.gettext, gettext.ngettext = str, lambda one, many, n: one if n == 1 else many
import unittest  # noqa: E402

sys.dont_write_bytecode = True
resource.setrlimit(resource.RLIMIT_CPU, (30, 30))  # so a loop without an end does end, however busy the machine is
sys.path.append(sys.argv[1])
job = json.load(sys.stdin)
connect = sqlite3.connect


def quick(*args, **options):
    """A connection that doesn't wait for the disk after each command. Nothing else about it is different."""
    conn = connect(*args, **options)
    conn.execute("PRAGMA synchronous = OFF")
    conn.execute("PRAGMA journal_mode = MEMORY")
    return conn


sqlite3.connect = quick


def command(main, argv):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = main(argv) or 0
        except SystemExit as end:
            code = end.code or 0
        except Exception as error:
            code = f"{type(error).__name__}: {error}"[:300]
    return [code, out.getvalue(), err.getvalue().strip()[-200:]]


def runs():
    from loandesk.cli import main
    out = []
    for run in job["runs"]:
        if run.get("copy"):
            shutil.copy(run["copy"], run["db"])
        out.append([command(main, ["--db", run["db"], *argv]) for argv in run["commands"]])
    return out


def tests():
    """{"failed": the first failure of the tests in the folder, or null}"""
    result = unittest.TestResult()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        unittest.defaultTestLoader.discover("tests", top_level_dir=".").run(result)
    bad = [f"{case}: {text.strip().splitlines()[-1]}" for case, text in result.failures + result.errors]
    return {"failed": bad[0][:300] if bad else None if result.testsRun else "no test ran"}


print("\n" + json.dumps(runs() if "runs" in job else tests()), flush=True)
