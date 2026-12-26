"""Runs tests/test_query.py of a copy of the repository once for each parser it gets on stdin, each time in a process of
its own. Prints a list of [whether all tests passed, the first line that says what failed]."""
import datetime  # noqa: F401  with typing, what each parser needs: loaded once here, it is there in every child
import io
import json
import os
import re
import signal
import sys
import typing  # noqa: F401
import unittest
from pathlib import Path

REPO = Path(sys.argv[1])
SECONDS = 10  # of CPU time, so that a busy machine changes no grade


def run():
    """One run in this process."""
    said = io.StringIO()
    try:
        suite = unittest.defaultTestLoader.loadTestsFromName("tests.test_query")
        result = unittest.TextTestRunner(stream=said, verbosity=0, failfast=True).run(suite)
    except BaseException as error:  # a test file can end in any way, sys.exit() too
        return [False, f"the run ended with {type(error).__name__}"]
    if not result.testsRun:
        return [False, "no test ran; they have to be unittest tests"]
    failed = re.search(r"^(?:ERROR|FAIL|UNEXPECTED SUCCESS): .*", said.getvalue(), re.MULTILINE)
    return [result.wasSuccessful(), failed.group(0)[:200] if failed else ""]


def in_a_child(source):
    (REPO / "pigeonhole" / "query.py").write_text(source, encoding="utf-8")
    ours, theirs = os.pipe()
    child = os.fork()
    if not child:
        signal.setitimer(signal.ITIMER_PROF, SECONDS)
        signal.alarm(60)
        os.close(ours)
        nothing = os.open(os.devnull, os.O_RDWR)
        for stream in (0, 1, 2):
            os.dup2(nothing, stream)
        os.write(theirs, json.dumps(run()).encode())
        os._exit(0)
    os.close(theirs)
    with os.fdopen(ours, "rb") as answer:
        said = answer.read()
    os.waitpid(child, 0)
    return json.loads(said) if said else [False, "the tests came to no end"]


sys.dont_write_bytecode = True
sources = json.load(sys.stdin)
sys.path.insert(0, str(REPO))
print(json.dumps([in_a_child(source) for source in sources]))
