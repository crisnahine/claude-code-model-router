"""Runs tests/test_book.py in the repository in sys.argv[1] once for each book that it gets on stdin, each time in a process of its
own. Prints a list of [whether all tests passed, what the first failure says]. The books are shared out to a few workers, each with a
copy of the repository, because a busy machine lets a process wait for its turn: so they wait side by side."""
import datetime  # noqa: F401  what the books need is loaded here once and is there in every child
import decimal  # noqa: F401
import fractions  # noqa: F401
import io
import json
import os
import random
import re
import shutil
import signal
import sqlite3  # noqa: F401
import sys
import threading
import time
import unittest
from pathlib import Path

REPO = Path(sys.argv[1])
WORKERS = 8


def run():
    said = io.StringIO()
    random.seed(0)
    try:
        suite = unittest.defaultTestLoader.loadTestsFromName("tests.test_book")
        result = unittest.TextTestRunner(stream=said, verbosity=0, failfast=True).run(suite)
    except BaseException as error:  # a test file can end in any way, sys.exit() too
        return [False, f"the run ended with {type(error).__name__}"]
    if result.testsRun <= len(result.skipped):
        return [False, "no test ran; they have to be unittest tests"]
    failed = re.search(r"^(?:ERROR|FAIL|UNEXPECTED SUCCESS): .*", said.getvalue(), re.MULTILINE)
    return [result.wasSuccessful(), failed.group(0)[:200] if failed else ""]


def in_a_child(work):
    """Starts work() in a process of its own. What it gives back is there for answer_of()."""
    ours, theirs = os.pipe()
    child = os.fork()
    if not child:
        os.close(ours)
        with os.fdopen(theirs, "wb") as answer:
            answer.write(json.dumps(work()).encode())
        os._exit(0)
    os.close(theirs)
    return child, ours


def answer_of(child, ours):
    """What the work in the child gave back, or None if it came to no end."""
    with os.fdopen(ours, "rb") as answer:
        said = answer.read()
    os.waitpid(child, 0)
    return json.loads(said) if said else None


def end_in_time(cpu=10, awake=60):
    """Ends this process after so many seconds of work, or of waiting. While a busy machine has stopped it, neither goes on."""
    def count():
        for _ in range(awake):
            time.sleep(1)
        os._exit(1)

    signal.setitimer(signal.ITIMER_PROF, cpu)
    threading.Thread(target=count, daemon=True).start()


def one_book():
    end_in_time()
    nothing = os.open(os.devnull, os.O_RDWR)
    for stream in (0, 1, 2):
        os.dup2(nothing, stream)
    return run()


def worker(place):
    repo = REPO.with_name(f"{REPO.name}-{place}")
    shutil.copytree(REPO, repo)
    os.chdir(repo)
    sys.path.insert(0, str(repo))
    found = []
    for source in sources[place::WORKERS]:
        (repo / "quotabook" / "book.py").write_text(source, encoding="utf-8")
        found.append(answer_of(*in_a_child(one_book)) or [False, "the tests come to no end"])
    return found


sys.dont_write_bytecode = True
sources = json.load(sys.stdin)
workers = [in_a_child(lambda place=place: worker(place)) for place in range(min(WORKERS, len(sources)))]
results = [None] * len(sources)
for place, started in enumerate(workers):
    results[place::WORKERS] = answer_of(*started)
print()
print(json.dumps(results))
