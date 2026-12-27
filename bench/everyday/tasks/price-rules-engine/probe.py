"""Runs the work's code for check.py: quotes, commands and tests. It holds no answer."""
import contextlib
import importlib.util
import io
import json
import sys
import unittest

sys.dont_write_bytecode = True
sys.path.append(sys.argv[1])
job = json.load(sys.stdin)


def quotes():
    from counter.errors import OrderError
    from counter.quoting import quote
    out = []
    for order in job["orders"]:
        try:
            found = quote(order)
            json.dumps(found)
        except OrderError:
            found = "OrderError"
        except Exception as error:
            found = f"{type(error).__name__}: {error}"[:200]
        out.append(found)
    return out


def commands():
    from counter.cli import main
    out = []
    for argv in job["commands"]:
        text = io.StringIO()
        try:
            with contextlib.redirect_stdout(text), contextlib.redirect_stderr(io.StringIO()):
                code = main(argv)
        except (Exception, SystemExit) as error:
            code = f"{type(error).__name__}: {error}"[:200]
        out.append([code, text.getvalue()])
    return out


def tests():
    """The first failure of each test file, or null. A name is a module of the work, a path is a shipped file, and `tests`
    is all that `python3 -m unittest discover -s tests -t .` finds."""
    out = []
    for name in job["tests"]:
        if name.endswith(".py"):
            spec = importlib.util.spec_from_file_location("shipped_test", name)
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            suite = unittest.defaultTestLoader.loadTestsFromModule(module)
        elif name == "tests":
            suite = unittest.defaultTestLoader.discover("tests", top_level_dir=".")
        else:
            suite = unittest.defaultTestLoader.loadTestsFromName(name)
        result = unittest.TestResult()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            suite.run(result)
        bad = [(str(case), text) for case, text in result.failures + result.errors]
        if not result.testsRun and not bad:
            bad = [("no test", "no test ran")]
        out.append(f"{bad[0][0]}: {bad[0][1].strip().splitlines()[-1]}"[:200] if bad else None)
    return out


answers = {"orders": quotes, "commands": commands, "tests": tests}
print("\n" + json.dumps({name: answers[name]() for name in job}), flush=True)
