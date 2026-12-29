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
KNOWN = "test_bench.KnownAnswers.test_every_wrong_answer_fails_and_every_right_answer_passes__"
# The longest ones, which start first, so that none is left alone at the end. A class counts for all tests in it. Of the single ones the first is as
# long as the second and so on, since two machines take them in turn.
FIRST = (f"{KNOWN}migrate_ledger_v3_wrong_duplicates_found_by_scanning_a_list",
         "test_guard.Hook.test_without_node_a_model_counts_by_its_name_else_by_who_gives_it_however_settings_spell_that",
         "test_bench.Isolation.test_planted_stdlib_names_cannot_fake_a_pass__perf_nlogn_rewrite",
         "test_bench.Tasks.test_every_task_has_a_known_class_and_a_check_that_tells_right_from_wrong__perf_nlogn_rewrite",
         "test_guard.Hook.test_no_long_text_of_a_projects_takes_the_guard_long",
         "test_bench.CheckedByData.test_wallet_check_rejects_each_known_mistake",
         "test_guard.Skills.test_a_skill_claude_code_passes_over_shows_nothing_of_the_one_that_runs",
         "test_live_tools.Sessions.test_all_that_a_session_started_ends_with_it",
         "test_bench.CheckedByData", "test_bench.Isolation", "test_bench.Tasks", "test_bench.KnownAnswers", "test_bench.HardTasks", "test_live_tools.Sessions",
         "test_guard.Hook", "test_guard.Skills", "test_bench.Overhead", "test_bench.ProbeHelper", "test_guard.Agents", "test_upstream_check.Requests")

# These judge an answer by how long it takes, which a test beside them changes. They run last, one at a time.
ALONE = (*(f"{KNOWN}perf_nlogn_rewrite_wrong_{name}" for name in ("fast_only_in_sections", "only_the_duplicate_check_fixed", "test_data_shrunk")),
         "test_bench.HardTasks.test_the_report_check_fails_an_answer_several_times_slower_than_the_solution_whatever_the_answers_clock_says",
         "test_bench.HardTasks.test_the_report_check_passes_an_answer_inside_the_briefs_ten_seconds_whatever_its_multiple")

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
        return next((i for i, first in enumerate(FIRST) if f"{names[0]}.".startswith(f"{first}.")), len(FIRST))
    return sorted(found.values(), key=rank)


def run(names: list) -> tuple:
    began, out = time.monotonic(), io.StringIO()
    try:
        result = unittest.TextTestRunner(stream=out, verbosity=2, warnings="default").run(unittest.TestSuite(cases[name] for name in names))
    except SystemExit as error:  # from a setUpClass, where unittest lets it end the whole run, with 0 too
        return names[0], False, 0, f"{out.getvalue()}\nSystemExit: {error}", time.monotonic() - began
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
    chosen = units(args.modules)[part - 1::parts] if 1 <= part <= parts else []
    if not chosen:
        parser.error(f"part {args.part} has no test")
    sys.stdout.reconfigure(errors="backslashreplace")
    failed, skipped, ran, times, open_ones = [], 0, 0, [], {names[0]: len(names) for names in chosen}
    with concurrent.futures.ProcessPoolExecutor(args.jobs, multiprocessing.get_context("spawn"), load) as pool:
        for batch in ([names for names in chosen if names[0] not in ALONE], *([names] for names in chosen if names[0] in ALONE)):
            try:
                for done in concurrent.futures.as_completed([pool.submit(run, names) for names in batch]):
                    name, is_ok, left_out, text, took = done.result()
                    print(text.strip(), flush=True)
                    ran += open_ones.pop(name)
                    skipped += left_out
                    times.append((took, name))
                    if not is_ok:
                        failed.append(name)
            except concurrent.futures.process.BrokenProcessPool:
                # They start in this order, so the one that did it is among the first.
                print(f"\nA test ended its process, and with it all {len(open_ones)} that had no result yet. It is one of these:",
                      *list(open_ones)[:args.jobs + 1], sep="\n")
                failed.append("a test that ended its process")
                break
    print("\nThe slowest:", *(f"{took:6.1f} s  {name}" for took, name in sorted(times, reverse=True)[:10]), sep="\n")
    print(f"\nRan {ran} tests in {time.monotonic() - began:.0f} s, {skipped} skipped")
    print("FAILED:\n" + "\n".join(failed) if failed else "OK")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
