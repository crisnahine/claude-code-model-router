#!/usr/bin/env python3
"""Runs the Python tests side by side, one process for each processor: all of them, or those of the modules that are named.

Each test runs once and as strictly as with `python3 -m unittest discover -s tests`, which takes several times as long.
With `--part 1/2` one machine runs the first half and another the second.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import io
import multiprocessing
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# The longest ones, which start first, so that none is left alone at the end. A name counts for all that start with it.
FIRST = ("test_bench.CheckedByData", "test_bench.Isolation", "test_bench.Tasks", "test_bench.KnownAnswers", "test_bench.HardTasks", "test_live_tools.Sessions",
         "test_guard.Hook", "test_guard.Skills", "test_bench.Overhead", "test_bench.ProbeHelper", "test_guard.Agents", "test_upstream_check.Requests")

# These judge an answer by how long it takes next to another, which a test beside them changes. They run last, one at a time.
ALONE = tuple(f"test_bench.KnownAnswers.test_every_wrong_answer_fails_and_every_right_answer_passes__perf_nlogn_rewrite_wrong_{name}"
              for name in ("fast_only_in_sections", "only_the_duplicate_check_fixed", "test_data_shrunk"))

cases: dict = {}  # each test by its name, in every process


def load() -> None:
    def walk(suite) -> None:
        for one in suite:
            if isinstance(one, unittest.TestSuite):
                walk(one)
            elif cases.setdefault(one.id(), one) is not one:
                raise SystemExit(f"two tests are named {one.id()}")
    walk(unittest.TestLoader().discover(str(ROOT / "tests")))


def units(modules: list) -> list:
    """The tests in lists that run in one process each: those of a class with a set-up of its own together, any other alone."""
    found: dict = {}
    for name, case in cases.items():
        kind = type(case)
        if not modules or name.split(".")[0] in modules:
            has_setup = kind.setUpClass.__func__ is not unittest.TestCase.setUpClass.__func__ or hasattr(sys.modules[kind.__module__], "setUpModule")
            found.setdefault(name.rsplit(".", 1)[0] if has_setup else name, []).append(name)
    def rank(names: list) -> int:
        if names[0] in ALONE:
            return len(FIRST) + 1
        return next((i for i, first in enumerate(FIRST) if names[0].startswith(first + ".")), len(FIRST))
    return sorted(found.values(), key=rank)


def run(names: list) -> tuple:
    began, out = time.monotonic(), io.StringIO()
    result = unittest.TextTestRunner(stream=out, verbosity=2).run(unittest.TestSuite(cases[name] for name in names))
    return names[0], result.wasSuccessful(), len(result.skipped), out.getvalue().rpartition("-" * 70)[0], time.monotonic() - began


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("modules", nargs="*", metavar="MODULE", help="such as test_guard, by default all")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 1, help="how many run at once")
    parser.add_argument("--part", default="1/1", metavar="N/ALL", help="which part of them, such as 1/2")
    args = parser.parse_args()
    began, (part, parts) = time.monotonic(), map(int, args.part.split("/"))
    load()
    if unknown := set(args.modules) - {name.split(".")[0] for name in cases}:
        parser.error(f"no test is in {', '.join(sorted(unknown))}")
    chosen = units(args.modules)[part - 1::parts]
    if not chosen or part < 1:
        parser.error(f"part {args.part} has no test")
    failed, skipped, times = [], 0, []
    with concurrent.futures.ProcessPoolExecutor(args.jobs, multiprocessing.get_context("spawn"), load) as pool:
        for batch in ([names for names in chosen if names[0] not in ALONE], *([names] for names in chosen if names[0] in ALONE)):
            for done in concurrent.futures.as_completed([pool.submit(run, names) for names in batch]):
                name, is_ok, left_out, text, took = done.result()
                print(text.strip(), flush=True)
                skipped += left_out
                times.append((took, name))
                if not is_ok:
                    failed.append(name)
    print("\nThe slowest:", *(f"{took:6.1f} s  {name}" for took, name in sorted(times, reverse=True)[:10]), sep="\n")
    print(f"\nRan {sum(map(len, chosen))} tests in {time.monotonic() - began:.0f} s, {skipped} skipped")
    print("FAILED:\n" + "\n".join(sorted(failed)) if failed else "OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
