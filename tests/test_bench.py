"""Tests for the cost and quality benchmark under bench/. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import ast
import configparser
import contextlib
import dataclasses
import fnmatch
import hashlib
import importlib.util
import io
import json
import math
import os
import random
import re
import shlex
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))
sys.path.insert(0, str(ROOT / "bench" / "tasks"))
import analyze  # noqa: E402
import overhead  # noqa: E402
import passcheck  # noqa: E402
import quality  # noqa: E402
import rowfile  # noqa: E402
import run  # noqa: E402
from support import SLOWDOWN, TOO_DEEP  # noqa: E402


def gradable_tasks():
    """The tasks whose checks can run on this system: a posix_only task needs POSIX symlinks, which Windows lacks."""
    return [t for t in run.load_tasks() if not (t.get("posix_only") and sys.platform == "win32")]


OPUS = "claude-opus-5-5"
GRADE_GUARD = run.GRADE_TIMEOUT * SLOWDOWN  # only stops a check that hangs, so a slow machine never fails a right answer


def full_row(**changes):
    """A row as run.record writes it, from a real result line, with `changes` applied; a row of a task in bench/tasks
        carries today's revision and check hash, as a run of it would."""
    result = json.loads(FIXTURE.read_text(encoding="utf-8"))
    row = dict(run.record(Recorder.task, Recorder.config, Recorder.options, result,
                          Recorder.facts), run=0, **changes)
    task = next((t for t in run.load_tasks() if t["id"] == row["task"]), None)
    if task and "task_revision" not in changes:
        row["task_revision"] = task.get("revision", 1)
    return graded_today(row) if "grade" not in changes else row


def graded_today(row):
    check = run.BENCH / "tasks" / row["task"] / "check.py"
    return dict(row, grade=dict(row["grade"], check_hash=run.check_hash(check))) if check.is_file() else row


def rows(config, cls, costs, passes, task=None, **extra):
    return [{"config": config, "class": cls, "task": task or f"{cls}-1", "total_cost_usd": c, "passed": p, "run": n,
             "schema": run.ROW_SCHEMA, **extra} for n, (c, p) in enumerate(zip(costs, passes))]


def write_rows(path, items):
    """`items` as a rows file, one JSON line each, numbered in order by `run`."""
    path.write_bytes("".join(json.dumps(dict(r, run=n)) + "\n" for n, r in enumerate(items)).encode("utf-8"))


def shipped_copies(folder: str) -> dict:
    """The plugin copy for each shipped configuration's patch, as `run.main` maps them, all at `folder`."""
    return {run.patch_key(c): (folder, "h") for c in run.load_configs() if c.get("plugin")}


def spread(config, cls, tasks, runs, cost, solved=None, **extra):
    """`runs` rows on each of `tasks` tasks, all solved unless `solved` says how many per task."""
    solved = runs if solved is None else solved
    return [r for t in range(tasks)
            for r in rows(config, cls, [cost] * runs, [True] * solved + [False] * (runs - solved), f"{cls}-{t}", **extra)]


class Slowdown(unittest.TestCase):
    def test_one_variable_multiplies_the_time_limits_and_leaves_them_alone_by_default(self):
        code = "import test_bench; print(test_bench.SLOWDOWN, test_bench.GRADE_GUARD)"
        for value, want in (("", (1, run.GRADE_TIMEOUT)), ("3", (3, 3 * run.GRADE_TIMEOUT)), ("0.5", (1, run.GRADE_TIMEOUT))):
            with self.subTest(value=value):
                env = {**os.environ, "MODEL_ROUTER_TEST_SLOWDOWN": value}
                res = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).parent, env=env,
                                     capture_output=True, text=True, timeout=60)
                self.assertEqual(tuple(map(float, res.stdout.split())), want, res.stderr[-300:])


def pair(gap, sd, *, log=None, runs=12, cost=(-0.5, -0.07)):
    """A `Paired` with a 95% pass interval around `gap` and a cost-per-solved interval, for testing `_at` alone;
    `log` is the cost test's mean and standard error, over 23 degrees of freedom unless it names them."""
    log = log if log is None or len(log) > 2 else (*log, 23)
    return analyze.Paired((gap - 1.96 * sd, gap + 1.96 * sd), cost, gap, sd, log, runs)


def span(lo, hi, **kw):
    return pair((lo + hi) / 2, (hi - lo) / 3.92, **kw)


class Analysis(unittest.TestCase):
    def summary(self, data, draws=500):
        return {s["class"]: s for s in analyze.summarize(data, routers=frozenset({"plugin"}), router="plugin",
                                                       draws=draws, seed=1)}

    def verdict(self, data, baseline="defaults", cls="lookup"):
        return self.summary(data)[cls]["verdicts"][baseline]

    def test_pass_rate_and_cost_per_solved_task(self):
        cell = self.summary(rows("plugin", "lookup", [1, 1, 1, 1], [True, True, False, True]))["lookup"]["configs"]["plugin"]
        self.assertEqual((cell["runs"], cell["solved"]), (4, 3))
        self.assertAlmostEqual(cell["pass_rate"], 0.75)
        self.assertAlmostEqual(cell["cost_per_solved"], 4 / 3)

    def test_nothing_solved_has_no_cost_per_solved_task(self):
        cell = self.summary(rows("plugin", "lookup", [0.2, 0.3], [False, False]))["lookup"]["configs"]["plugin"]
        self.assertIsNone(cell["cost_per_solved"])

    def test_every_baseline_gets_its_own_verdict(self):
        data = (spread("plugin", "lookup", 6, 12, 0.10) + spread("defaults", "lookup", 6, 12, 0.50)
                + spread("haiku-medium", "lookup", 6, 12, 0.05))
        row = self.summary(data)["lookup"]
        self.assertEqual({b: v["verdict"] for b, v in row["verdicts"].items()}, {"defaults": "WIN", "haiku-medium": "LOSE"})
        self.assertEqual((row["status"], row["rank"]), ("LOSE", 2))

    def test_the_router_is_judged_against_each_baseline_that_ran_and_none_is_assumed(self):
        arms = {"plugin-plain": 0.10, "defaults-plain": 0.50, "defaults": 0.50, "haiku-medium": 0.05}
        data = [r for c, usd in arms.items() for r in spread(c, "lookup", 6, 12, usd)]

        def judged(configs):
            return analyze.overall([r for r in data if r["config"] in configs], routers=frozenset({"plugin-plain", "plugin"}),
                                   router="plugin-plain", draws=500, seed=1)
        every = judged(arms)
        self.assertEqual({b: v["verdict"] for b, v in every["verdicts"].items()},
                         {"defaults-plain": "WIN", "defaults": "WIN", "haiku-medium": "LOSE"})
        self.assertEqual((every["status"], every["rank"], every["quality"]["saturated"]), ("LOSE", 2, True))
        alone = judged(("plugin-plain", "defaults-plain"))
        self.assertEqual(({b: v["verdict"] for b, v in alone["verdicts"].items()}, alone["status"]),
                         ({"defaults-plain": "WIN"}, "WIN"))
        self.assertIsNone(alone["quality"]["saturated"])
        self.assertTrue(alone["quality"]["reason"].startswith("`defaults` and `haiku-medium` didn't run"), alone["quality"])
        no_haiku = judged(("plugin-plain", "defaults-plain", "defaults"))["quality"]["reason"]
        self.assertTrue(no_haiku.startswith("`haiku-medium` didn't run, so"), no_haiku)

    def page_of(self, data):
        configs = run.load_configs()
        results = analyze.Results([], [dict(r, main_model="m") for r in data], [], [], [], configs, run.load_tasks(),
                                  analyze.router_ids(configs))
        return analyze.render_sessions(analyze.sessions(results), {}, results.routers)

    def test_each_router_is_judged_against_its_own_baseline_and_the_page_says_when_it_is_slower(self):
        arms = {"plugin-plain": (0.10, 20000), "defaults-plain": (0.50, 20000), "plugin": (0.10, 90000),
                "defaults": (0.50, 30000), "haiku-medium": (0.05, 20000)}
        page = self.page_of([r for c, (usd, ms) in arms.items() for r in spread(c, "lookup", 6, 12, usd, wall_ms=ms)])
        first = next(line for line in page.splitlines() if line.startswith("- lookup: "))
        self.assertIn("WIN against `defaults-plain`", first)
        self.assertNotIn("against `defaults` (", first)
        self.assertIn("the verdict does not weigh wall time", first)
        second = page.split("Verdicts for `plugin`")[1]
        lookup = next(line for line in second.splitlines() if line.startswith("- lookup: "))
        self.assertIn("WIN against `defaults` (", lookup)
        self.assertNotIn("`defaults-plain`", lookup)
        self.assertIn("median wall time a run `plugin` 90 s, `defaults` 30 s", lookup)
        self.assertIn("`plugin` is slower than `defaults` and `haiku-medium`, and the verdict does not weigh wall time", lookup)

    def test_wall_times_that_print_the_same_are_not_called_slower(self):
        arms = {"plugin": (0.10, 9153), "defaults": (0.50, 9140)}
        page = self.page_of([r for c, (usd, ms) in arms.items() for r in spread(c, "lookup", 6, 12, usd, wall_ms=ms)])
        lookup = next(line for line in page.splitlines() if line.startswith("- lookup: "))
        self.assertIn("`plugin` 9 s, `defaults` 9 s", lookup)
        self.assertIn("`plugin` is not slower", lookup)

    def wall_rows(self, config, walls, waits):
        """Rows of `config` on lookup-0 and lookup-1, two runs each, with wall times and waits in seconds."""
        made = []
        for n, (wall, wait) in enumerate(zip(walls, waits)):
            row = dict(rows(config, "lookup", [0.1], [True], task=f"lookup-{n // 2}")[0], run=n % 2, batch=f"b{n % 2}",
                       wall_ms=wall * 1000)
            made.append(row if wait == "absent" else dict(row, wakeup_wait_ms=wait * 1000))
        return made

    def wall_table(self, page, first):
        section = page.split("### Wall time", 1)[1]
        line = next(line for line in section.splitlines() if line.startswith(first))
        return [cell.strip() for cell in line.strip().strip("|").split("|")]

    def test_the_wall_time_section_sets_the_wakeup_waits_apart_and_gives_the_median_task_ratio(self):
        page = self.page_of(self.wall_rows("plugin", [100, 300, 50, 50], [0, 200, 0, 0])
                            + self.wall_rows("defaults", [100, 100, 100, 100], [0, 0, 0, 0])
                            + self.wall_rows("haiku-medium", [100, 100, 100, 100], ["absent", 0, 0, 0]))
        self.assertEqual(self.wall_table(page, "| `plugin` |"),
                         ["`plugin`", "4", "500 s", "1.25", "200 s in 1 run", "300 s", "0.75", "1.25", "0.75"])
        self.assertEqual(self.wall_table(page, "| `defaults` |"),
                         ["`defaults`", "4", "400 s", "1.00", "none", "400 s", "1.00", "1.00", "1.00"])
        self.assertEqual(self.wall_table(page, "| `haiku-medium` |")[4], "none, 1 run not recorded")
        self.assertEqual(self.wall_table(page, "| `plugin` | `lookup-0` |"),
                         ["`plugin`", "`lookup-0`", "b1", "200 s", "300 s"])
        self.assertNotIn("### Wall time", self.page_of(self.wall_rows("plugin", [1, 1, 1, 1], [0, 0, 0, 0])))

    def test_the_wall_time_section_says_the_wakeup_waits_by_arm_and_how_far_one_task_moves_the_median(self):
        plugin = self.wall_rows("plugin", [100, 300, 50, 50], [0, 200, 0, 0])
        page = self.page_of(plugin + self.wall_rows("defaults", [100, 100, 100, 100], [0, 0, 0, 0]))
        section = page.split("### Wall time", 1)[1].split("###", 1)[0]
        for part in ("doesn't exit while a `ScheduleWakeup`", "had 1 of 4 runs wait on a wakeup",
                     "against 0 of 4 under `defaults`", "(Fisher exact p = 1.00)", "between 0.50 and 2.00",
                     "(0.50 and 1.00 without the waits)"):
            self.assertIn(part, section)
        self.assertNotIn("waits for every", section)
        self.assertNotIn("set a wakeup at all", section)
        def counted(rows, made, stopped):
            return [dict(r, wakeups_set=m, wakeups_cancelled=c) for r, m, c in zip(rows, made, stopped)]
        base = counted(self.wall_rows("defaults", [100] * 4, [0] * 4), [1, 0, 0, 0], [1, 0, 0, 0])
        held = counted(self.wall_rows("plugin-held", [100] * 4, [0] * 4), [1, 1, 0, 0], [1, 0, 0, 0])
        section = self.page_of(counted(plugin, [1, 2, 1, 0], [0] * 4) + base + held).split("### Wall time", 1)[1]
        for part in ("set a wakeup at all", "3 of 4 `plugin` runs against 1 of 4", "(p = 0.49)",
                     "`plugin` cancelled 0 of 3 before it fired and `defaults` 1 of 1 (p = 0.25)",
                     "`plugin-held`, the same plugin with one routing patch, cancelled 1 of 2.",
                     "it is only a hint"):
            self.assertIn(part, section)

    def test_the_wall_time_section_gives_each_ratio_an_interval_and_a_sign_test(self):
        page = self.page_of(self.wall_rows("plugin", [100, 300, 50, 50], [0, 200, 0, 0])
                            + self.wall_rows("defaults", [100, 100, 100, 100], [0, 0, 0, 0]))
        section = page.split("### Wall time", 1)[1].split("###", 1)[0]
        self.assertIn("tool, which resumes the session later", section)
        self.assertIn("as the verdict rule does", section)
        noise = [line for line in section.splitlines() if line.startswith("| `plugin` |")][1]
        cells = [cell.strip() for cell in noise.strip().strip("|").split("|")]
        self.assertEqual(cells[3:], ["1 of 2, p = 1.00", "0 of 1, p = 1.00"])
        for cell in cells[1:3]:
            low, high = map(float, cell.split(" to "))
            self.assertTrue(0.25 <= low <= high <= 4, cell)
        self.assertEqual(len([line for line in section.splitlines() if line.startswith("| `defaults` |")]), 1)

    def test_the_sign_test_gives_the_two_sided_exact_p(self):
        self.assertAlmostEqual(analyze.sign_test(13, 24), 0.839, places=3)
        self.assertAlmostEqual(analyze.sign_test(14, 24), 0.541, places=3)
        self.assertEqual(analyze.sign_test(0, 0), 1.0)
        self.assertLess(analyze.sign_test(21, 24), 0.001)

    def test_the_exact_fisher_test_gives_the_two_sided_p_of_a_two_by_two_table(self):
        self.assertAlmostEqual(analyze.fisher_exact(11, 96, 3, 96), 0.049, places=3)
        self.assertAlmostEqual(analyze.fisher_exact(12, 96, 8, 96), 0.4793, places=3)
        self.assertAlmostEqual(analyze.fisher_exact(0, 5, 0, 5), 1.0)
        self.assertAlmostEqual(analyze.fisher_exact(5, 5, 0, 5), 2 / 252)
        self.assertAlmostEqual(analyze.fisher_exact(1, 4, 3, 4), 0.4857, places=3)

    def test_the_all_tasks_verdict_of_a_pair_counts_only_the_tasks_both_arms_ran(self):
        data = (spread("plugin", "lookup", 6, 12, 0.10) + spread("defaults", "lookup", 6, 12, 0.50)
                + rows("plugin", "bugfix", [0.1] * 12, [True] * 12, task="bugfix-x"))
        every = next(line for line in self.page_of(data).splitlines() if line.startswith("- all tasks: "))
        self.assertIn("WIN against `defaults` (over the 6 tasks both ran: ", every)

    def test_the_all_tasks_rank_counts_each_baseline_on_the_tasks_it_shared_with_the_router(self):
        data = (spread("plugin", "lookup", 6, 12, 0.10) + spread("defaults", "lookup", 6, 12, 0.50)
                + spread("defaults", "bugfix", 6, 12, 0.001) + spread("defaults-plain", "bugfix", 6, 12, 0.001))
        every = analyze.overall(data, routers=frozenset({"plugin"}), draws=1500, seed=1)
        self.assertEqual((every["status"], every["rank"], set(every["verdicts"])), ("WIN", 1, {"defaults"}))

    def test_the_page_names_the_resample_count_the_intervals_use(self):
        page = analyze.build_page(analyze.load([]))
        for draws in (analyze.summarize.__kwdefaults__["draws"], analyze.overall.__kwdefaults__["draws"]):
            self.assertIn(f"over runs ({draws:,} resamples", page)
            self.assertIn(f"Each of {draws:,} resamples", page)

    def test_a_pair_with_no_rows_prints_nothing(self):
        page = self.page_of(spread("plugin", "lookup", 6, 12, 0.10) + spread("defaults", "lookup", 6, 12, 0.50))
        self.assertNotIn("Verdicts for", page)
        self.assertNotIn("plain", page)

    def test_a_win_needs_cost_below_and_the_pass_rate_within_the_margin(self):
        v = self.verdict(spread("plugin", "lookup", 6, 12, 0.10) + spread("defaults", "lookup", 6, 12, 0.50))
        self.assertEqual(v["verdict"], "WIN")
        self.assertLess(v["cost_ci"][1], 0)
        self.assertGreater(v["pass_ci"][0], -analyze.MARGIN)

    def test_a_cell_where_everything_passed_does_not_show_the_margin_on_its_own(self):
        # A percentile bootstrap of 10 of 10 has no spread; one solved and one failed run added per task gives it some.
        v = self.verdict(rows("plugin", "lookup", [0.1] * 10, [True] * 10) + rows("defaults", "lookup", [0.5] * 10, [True] * 10))
        self.assertEqual(v["verdict"], "NONE")
        self.assertLess(v["pass_ci"][0], -analyze.MARGIN)

    def test_one_run_short_of_the_baseline_can_still_win_once_the_bounds_allow_it(self):
        # No gate on the observed pass rate: the lower bound inside the margin and a cheaper arm are the rule.
        for tasks in (12, 24, 60):
            with self.subTest(tasks=tasks):
                ours = spread("plugin", "lookup", tasks, 10, 0.03)
                ours[0]["passed"] = False
                v = self.verdict(ours + spread("defaults", "lookup", tasks, 10, 0.10))
                self.assertEqual(v["verdict"], "WIN")
                self.assertNotIn("smaller share", v["reason"])

    def test_a_gap_is_centred_on_the_observed_difference_not_pulled_toward_zero(self):
        # Half the runs of every task against all of them: the gap is minus 50 points, whatever the added runs say.
        got = analyze._paired(spread("plugin", "lookup", 6, 6, 0.1, solved=3), spread("defaults", "lookup", 6, 6, 0.1),
                              random.Random(1), 500)
        self.assertAlmostEqual(sum(got.pass_ci) / 2, -0.5, delta=0.03)

    def test_a_win_waits_for_the_first_look_and_futility_stops_at_the_looks_before_the_last(self):
        self.assertEqual([analyze.look(n) for n in (3, 4, 5, 6, 8, 9, 10, 40)],
                         [None, (4, 2.9), (4, 2.9), (6, 2.5), (8, 2.2), (8, 2.2), (10, 2.0), (10, 2.0)])
        win = dict(log=(-1.0, 0.1))
        self.assertEqual(_verdict(pair(0.0, 0.02, **win, runs=3), (9, 10, 9, 10))[0], "NONE")
        self.assertIn("no look yet: the first is at 4 runs", _verdict(pair(0.0, 0.02, **win, runs=3), (9, 10, 9, 10))[1])
        self.assertEqual(_verdict(pair(0.0, 0.02, **win, runs=4), (9, 10, 9, 10))[0], "WIN")
        # z 2.9 at the first look: a lower bound of -0.04 - 2.9 * 0.025 is outside the margin, at z 2.0 it is inside.
        self.assertEqual(_verdict(pair(-0.04, 0.025, **win, runs=5), (9, 10, 9, 10))[0], "NONE")
        self.assertEqual(_verdict(pair(-0.04, 0.025, **win, runs=10), (9, 10, 9, 10))[0], "WIN")
        code, reason = _verdict(pair(-0.08, 0.045, **win, runs=6), (9, 10, 9, 10))
        self.assertEqual(code, "NONE")
        self.assertTrue(reason.startswith("futility stop at 6 runs of each task"), reason)
        self.assertNotIn("futility", _verdict(pair(-0.08, 0.045, **win, runs=10), (9, 10, 9, 10))[1])

    def test_a_pass_rate_bound_on_the_margin_is_not_inside_it(self):
        self.assertEqual(_verdict(pair(0.0, 0.05, log=(-1.0, 0.1), runs=10), (9, 10, 9, 10))[0], "NONE")

    def test_the_cost_test_is_a_paired_test_on_per_task_log_ratios(self):
        ours = [dict(r, task=f"t{n}") for n, usd in enumerate((1.0, 2.0, 4.0)) for r in rows("plugin", "lookup", [usd, usd], [True] * 2)]
        theirs = [dict(r, task=f"t{n}") for n, usd in enumerate((2.0, 2.0, 2.0)) for r in rows("defaults", "lookup", [usd, usd], [True] * 2)]
        logs = [math.log(0.5), 0.0, math.log(2.0)]
        mean = sum(logs) / 3
        sd = math.sqrt(sum((x - mean) ** 2 for x in logs) / 2)
        got = analyze.cost_test(ours, theirs)
        self.assertAlmostEqual(got[0], mean)
        self.assertAlmostEqual(got[1], sd / math.sqrt(3))
        self.assertIsNone(analyze.cost_test(ours[:2], theirs[:2]))  # one task has no spread to test with

    def test_mean_recall_is_reported_per_arm_and_old_rows_without_a_score_still_load(self):
        def scored(config, found):
            return [dict(r, grade={"verdict": "pass", "score": {"found": f, "of": 10, "stray": 1}})
                    for r, f in zip(rows(config, "lookup", [0.1] * len(found), [True] * len(found)), found)]
        data = scored("plugin", [9, 8]) + scored("defaults", [10, 10]) + rows("haiku-medium", "lookup", [0.1], [True])
        cells = self.summary(data)["lookup"]["configs"]
        self.assertAlmostEqual(cells["plugin"]["recall"]["mean"], 0.85)
        self.assertEqual((cells["defaults"]["recall"]["found"], cells["plugin"]["recall"]["runs"]), (10.0, 2))
        self.assertIsNone(cells["haiku-medium"]["recall"])
        page = self.page_of(data)
        self.assertIn("mean recall 85% (8.5 of 10.0 items, 1.0 stray) over 2 scored runs", page)
        self.assertNotIn("### Beyond pass or fail", self.page_of(rows("plugin", "lookup", [0.1], [True])))

    def test_one_win_and_one_undecided_baseline_leave_the_class_undecided(self):
        self.assertEqual(analyze._status({"a": {"verdict": "WIN"}, "b": {"verdict": "NONE"}}), "NONE")
        self.assertEqual(analyze._status({"a": {"verdict": "WIN"}, "b": {"verdict": "WIN"}}), "WIN")

    def test_a_cost_bound_with_no_value_decides_nothing(self):
        # The router dear and right, the baseline cheap and wrong on every run: every draw's gap is minus infinity.
        data = spread("plugin", "lookup", 2, 2, 1.50) + spread("haiku-medium", "lookup", 2, 2, 0.10, solved=0)
        v = self.verdict(data, "haiku-medium")
        self.assertEqual((v["verdict"], v["cost_ci"]), ("NONE", (None, None)))
        self.assertIn("cost per solved task n/a to n/a", v["reason"])
        self.assertEqual(_verdict(span(-0.05, 0.05, cost=(math.inf, math.inf)), (9, 10, 9, 10))[0], "NONE")
        self.assertEqual(_verdict(span(-0.05, 0.05, cost=(-math.inf, -0.1), log=(-1.0, 0.1)), (9, 10, 9, 10))[0], "WIN")
        self.assertEqual(_verdict(span(-0.05, 0.05, cost=(0.1, math.inf), log=(1.0, 0.1)), (9, 10, 9, 10))[0], "LOSE")
        self.assertIn("decides nothing", analyze.build_page(analyze.load([])))

    def test_a_draw_where_neither_side_solved_a_run_gives_no_cost_bound(self):
        # Both sides fail every run of lookup-b, so a draw of only that task has no cost per solved task on either side.
        data = [r for config, usd in (("plugin", 0.10), ("defaults", 0.30))
                for r in rows(config, "lookup", [usd] * 6, [True] * 6, "lookup-a")
                + rows(config, "lookup", [0.50] * 6, [False] * 6, "lookup-b")]
        v = self.verdict(data)
        self.assertEqual((v["verdict"], v["cost_ci"]), ("NONE", (None, None)))
        self.assertIn("cost per solved task n/a to n/a", v["reason"])

    def test_a_cost_gap_beyond_noise_that_misses_the_margin_says_so_in_the_reason(self):
        # Cheaper beyond noise, but the pass rate may be 12 points behind: no WIN, and the line must still show the saving.
        cheap, dear = dict(log=(-1.0, 0.1), cost=(-0.5, -0.07)), dict(log=(1.0, 0.1), cost=(0.07, 0.5))
        code, reason = _verdict(span(-0.12, 0.12, **cheap), (30, 36, 30, 36))
        self.assertEqual(code, "NONE")
        self.assertTrue(reason.startswith("cheaper beyond noise, but the pass rate may be 12 points behind (the lower bound at z"), reason)
        self.assertIn("a WIN needs it within 10 points", reason)
        self.assertIn("cost per solved task -$0.5000 to -$0.0700", reason)
        code, reason = _verdict(span(-0.12, 0.12, **dear), (30, 36, 30, 36))
        self.assertEqual(code, "NONE")
        self.assertTrue(reason.startswith("dearer beyond noise, but the pass rate may be 12 points ahead (the upper bound at z"), reason)
        self.assertIn("a LOSE needs it under 10 points", reason)
        self.assertIn("a cost gap beyond noise that misses the pass-rate margin is in this group",
                      analyze.build_page(analyze.load([])))
        # A gap just past the margin shows a decimal, so the line never reads "10 points behind" against "within 10 points".
        reason = _verdict(pair(0.0, 0.1004 / 2.0, **cheap), (30, 36, 30, 36))[1]
        self.assertRegex(reason, r"may be 10\.1 points behind \(the lower bound at z [\d.]+, which is not the 95% interval below\), and a WIN needs it within 10 points")
        reason = _verdict(pair(0.0, 0.1004 / 1.96, **dear), (30, 36, 30, 36))[1]
        self.assertRegex(reason, r"may be 10\.1 points ahead \(the upper bound at z [\d.]+\), and a LOSE needs it under 10 points")
        # Cost inside noise keeps the plain reason.
        self.assertTrue(_verdict(span(-0.12, 0.12, log=(-0.1, 0.5)), (30, 36, 30, 36))[1].startswith("cost per solved"))

    def test_behind_beyond_noise_loses_even_inside_the_margin(self):
        self.assertEqual(_verdict(span(-0.08, -0.01), (9, 10, 9, 10))[0], "LOSE")

    def test_a_pass_rate_behind_beyond_noise_loses_and_the_exact_test_is_named(self):
        v = self.verdict(spread("plugin", "lookup", 5, 4, 0.1, solved=3) + spread("defaults", "lookup", 5, 4, 0.5))
        self.assertLess(v["pass_ci"][1], 0)
        self.assertEqual(v["verdict"], "LOSE")
        self.assertIn("at look 4: solved 15 of 20 runs against", v["reason"])
        self.assertIn("(exact one-sided p = 0.024)", v["reason"])
        self.assertIn("an exact one-sided test", analyze.build_page(analyze.load([])))

    def test_a_baseline_with_more_than_a_quarter_of_runs_denied_gets_no_verdict(self):
        theirs = spread("defaults", "lookup", 6, 12, 0.50)
        for r in theirs[:19]:
            r["permission_denials"] = [{"tool": "Bash", "input": "python3 -m unittest"}]
        v = self.verdict(spread("plugin", "lookup", 6, 12, 0.10) + theirs)
        self.assertEqual(v["verdict"], "REFUSED")
        self.assertIn("Bash denied in 19 of 72 `defaults` runs", v["reason"])

    def test_a_class_with_no_verdict_has_no_rank(self):
        apart = spread("plugin", "lookup", 1, 4, 0.10, batch="b1") + spread("defaults", "lookup", 1, 4, 0.50, batch="b2")
        row = self.summary(apart)["lookup"]
        self.assertEqual((row["status"], row["rank"]), ("REFUSED", None))

    ROUTER_ALL_TASKS = {"routers": frozenset({"plugin"}), "router": "plugin", "session": OPUS}

    def plan_rows(self, tasks, runs, costs):
        """Every run of `tasks` solved, at `costs` a run by configuration."""
        classes = {t["id"]: t["class"] for t in run.load_tasks()}
        return [dict(r, task=task, batch="judged") for task in tasks for config, usd in costs.items()
                for r in rows(config, classes[task], [usd] * runs, [True] * runs)]

    def test_the_documented_round_reaches_no_verdict_with_every_run_solved_and_twice_the_runs_can(self):
        text = (ROOT / "bench" / "README.md").read_text(encoding="utf-8")
        listed = re.search(r"The tasks are (.*?)\. Each task runs (\d+) times under each arm\.", text)
        tasks, runs = re.findall(r"`([^`]+)`", listed[1]), int(listed[2])
        self.assertIn(f"At {runs} runs of each of {len(tasks)} tasks", text)
        cheap, dear = ({"plugin": usd, "defaults": 0.26} for usd in (0.05, 0.30))
        for n, verdicts in ((runs, ("NONE", "NONE")), (2 * runs, ("WIN", "LOSE"))):
            for costs, verdict in zip((cheap, dear), verdicts):
                with self.subTest(runs=n, router=costs["plugin"]):
                    every = analyze.overall(self.plan_rows(tasks, n, costs), **self.ROUTER_ALL_TASKS)
                    self.assertEqual(every["verdicts"]["defaults"]["verdict"], verdict)

    def test_the_readme_runs_the_plan_with_commands_that_work_as_written(self):
        text = (ROOT / "bench" / "README.md").read_text(encoding="utf-8").replace("\\\n", " ")
        commands = [line.strip().rstrip("&").replace('"$n"', "0").replace("$n", "0")
                    for block in re.findall(r"```bash\n(.*?)```", text, re.S) for line in block.splitlines()
                    if "bench/run.py" in line]
        flat = " ".join(" ".join(commands).split())
        self.assertRegex(flat, r"--configs plugin plugin-held defaults sonnet-medium haiku-medium --runs 1 --first-run 0 "
                               r".*--budget 6 --max-total 120 --timeout 2400 --model opus ")
        bare = {k: v for k, v in os.environ.items() if k not in run.AUTH and not k.startswith("CLAUDE_CODE_USE_")}
        for command in commands:
            argv = shlex.split(command.replace("$HOME", str(Path.home())))
            with self.subTest(command=command[:60]), unittest.mock.patch.dict("os.environ", bare, clear=True), \
                    contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit):
                self.assertEqual(argv[:2], ["python3", "bench/run.py"])
                run.main(argv[2:])
            # Every option and id parses; the one thing missing is the credential, read from the environment.
            self.assertIn("set CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY", err.getvalue())

    def test_the_judged_router_comes_from_configs_json_not_file_order(self):
        data = [dict(r, main_model=OPUS) for r in spread("plugin", "lookup", 2, 4, 0.1)
                + spread("plugin-variant", "lookup", 2, 4, 0.1) + spread("defaults", "lookup", 2, 4, 0.1)]
        base = analyze.load([])
        self.assertEqual([c["id"] for c in base.configs if c.get("judged")], ["plugin-plain", "plugin", "plugin-held"])
        variant_first = [{"id": "plugin-variant", "plugin": True}, *base.configs]
        results = dataclasses.replace(base, rows=data, configs=variant_first)
        self.assertEqual([part[1] for part in analyze.sessions(results)], ["plugin"])
        self.assertEqual([part[1] for part in analyze.sessions(results, "plugin-variant")], ["plugin-variant"])
        # The first judged configuration that ran is the router; the other is a variant with its own column.
        plain = data + [dict(r, main_model=OPUS) for r in spread("plugin-plain", "lookup", 2, 4, 0.1)]
        self.assertEqual([part[1] for part in analyze.sessions(dataclasses.replace(results, rows=plain))], ["plugin-plain"])

    def test_each_session_table_judges_the_first_judged_arm_in_its_own_rows(self):
        fable = "claude-fable-5-2"
        data = [dict(r, main_model=OPUS) for config in ("plugin", "defaults", "haiku-medium")
                for r in spread(config, "lookup", 2, 4, 0.1)]
        data += [dict(r, main_model=fable) for config in ("plugin-plain", "defaults-plain", "defaults", "haiku-medium")
                 for r in spread(config, "lookup", 2, 4, 0.1)]
        results = dataclasses.replace(analyze.load([]), rows=data)
        parts = {part[0]: part for part in analyze.sessions(results)}
        self.assertEqual({model: part[1] for model, part in parts.items()}, {OPUS: "plugin", fable: "plugin-plain"})
        self.assertEqual(set(parts[OPUS][3]["verdicts"]), {"defaults", "haiku-medium"})
        self.assertEqual(set(parts[fable][3]["verdicts"]), {"defaults-plain", "haiku-medium"})  # `defaults` is `plugin`'s own baseline

    def test_a_router_and_its_patched_copy_are_each_judged_against_their_shared_baseline(self):
        data = [dict(r, main_model=OPUS) for config in ("plugin", "plugin-held", "defaults", "haiku-medium")
                for r in spread(config, "lookup", 2, 4, 0.1)]
        (_, router, _, every, _, extra), = analyze.sessions(dataclasses.replace(analyze.load([]), rows=data))
        self.assertEqual((router, [name for name, *_ in extra]), ("plugin", ["plugin-held"]))
        # Neither is the other's baseline, and both keep `defaults`, which each of them pairs with.
        self.assertEqual(set(every["verdicts"]), {"defaults", "haiku-medium"})
        self.assertEqual(set(extra[0][2]["verdicts"]), {"defaults", "haiku-medium"})

    def test_a_patched_copy_is_never_the_pages_router_by_default(self):
        data = [dict(r, main_model=OPUS) for config in ("plugin-held", "defaults", "haiku-medium")
                for r in spread(config, "lookup", 2, 4, 0.1)]
        (_, router, _, _, _, extra), = analyze.sessions(dataclasses.replace(analyze.load([]), rows=data))
        self.assertNotEqual(router, "plugin-held")
        self.assertEqual([name for name, *_ in extra], ["plugin-held"])

    def test_behind_beyond_noise_loses_however_cheap(self):
        v = self.verdict(spread("plugin", "lookup", 6, 10, 0.01, solved=2) + spread("defaults", "lookup", 6, 10, 0.50))
        self.assertEqual(v["verdict"], "LOSE")
        self.assertIn("pass rate", v["reason"])

    def test_a_cheaper_baseline_that_holds_its_pass_rate_wins_over_the_router(self):
        dear = spread("plugin", "lookup", 6, 12, 0.50) + spread("opus", "lookup", 6, 12, 0.10)
        self.assertEqual(self.verdict(dear, "opus")["verdict"], "LOSE")
        few = rows("plugin", "lookup", [0.50] * 12, [True] * 12) + rows("opus", "lookup", [0.10] * 12, [True] * 12)
        self.assertEqual(self.verdict(few, "opus")["verdict"], "NONE")  # its pass rate isn't shown held at 12 runs

    def test_the_verdict_never_says_pass(self):
        data = spread("plugin", "lookup", 6, 12, 0.10) + spread("defaults", "lookup", 6, 12, 0.50)
        page = "\n".join(analyze._table(analyze.summarize(data, routers=frozenset({"plugin"}), draws=200)))
        self.assertNotIn("PASS", page)
        self.assertIn("WIN against `defaults`", page)
        # 10 of 10 against 10 of 10 on one task can't show the margin, so it stays undecided.
        even = rows("plugin", "lookup", [0.1] * 10, [True] * 10) + rows("defaults", "lookup", [0.5] * 10, [True] * 10)
        undecided = analyze._table(analyze.summarize(even, routers=frozenset({"plugin"}), draws=200))
        line = next(line for line in undecided if line.startswith("| lookup |"))
        self.assertTrue(line.endswith("| no difference shown |"), line)
        self.assertIn("lookup: no difference shown against `defaults`", "\n".join(undecided))
        self.assertNotIn("PASS", "\n".join(undecided))

    def test_tasks_are_paired_and_resampled_before_runs(self):
        # The router is cheaper on each task, though the tasks' costs differ ten times over: pairing keeps that apart.
        data = (spread("plugin", "lookup", 1, 12, 0.09) + [dict(r, task="lookup-b") for r in spread("plugin", "lookup", 1, 12, 0.9)]
                + spread("defaults", "lookup", 1, 12, 0.10) + [dict(r, task="lookup-b") for r in spread("defaults", "lookup", 1, 12, 1.0)])
        self.assertLess(self.verdict(data)["cost_ci"][1], 0)
        with unittest.mock.patch.object(analyze.random.Random, "randrange", side_effect=AssertionError):
            self.summary(data)  # randrange has no cross-version guarantee; random() does

    def test_the_same_data_and_seed_give_the_same_intervals(self):
        data = rows("plugin", "lookup", [0.1, 0.3, 0.2, 0.4, 0.1], [True, False, True, True, True])
        self.assertEqual(self.summary(data), self.summary(data))

    def test_another_router_configuration_is_never_a_baseline(self):
        data = (rows("plugin", "bugfix", [0.3] * 10, [True] * 10) + rows("plugin-variant", "bugfix", [0.1] * 10, [True] * 10)
                + rows("defaults", "bugfix", [0.2] * 10, [True] * 10))
        row = {s["class"]: s for s in analyze.summarize(data, routers=frozenset({"plugin", "plugin-variant"}),
                                                       draws=200)}["bugfix"]
        self.assertEqual((row["rank"], set(row["verdicts"])), (2, {"defaults"}))
        self.assertIn("plugin-variant", row["configs"])  # still shown on the page

    def test_cells_on_different_tasks_get_no_verdict(self):
        other = [dict(r, task="lookup-2") for r in rows("defaults", "lookup", [0.5] * 10, [True] * 10)]
        v = self.verdict(rows("plugin", "lookup", [0.1] * 10, [True] * 10) + other)
        self.assertEqual(v["verdict"], "REFUSED")
        self.assertIn("`lookup-1` ran 10 times under `plugin` and 0 under `defaults`, and 1 more", v["reason"])

    def test_two_sides_that_ran_a_task_a_different_number_of_times_get_no_verdict(self):
        # The two behave the same on every task; one ran its cheap tasks more often, the other its dear ones.
        def side(config, cheap, dear):
            return [r for t in range(12) for n, usd in ((cheap, 0.10) if t < 6 else (dear, 1.00),)
                    for r in rows(config, "lookup", [usd] * n, [True] * n, f"lookup-{t}")]
        v = self.verdict(side("plugin", 10, 9) + side("defaults", 9, 10))
        self.assertEqual(v["verdict"], "REFUSED")
        self.assertIn("`lookup-0` ran 10 times under `plugin` and 9 under `defaults`, and 11 more", v["reason"])
        self.assertEqual(self.verdict(side("plugin", 10, 10) + side("defaults", 10, 10))["verdict"], "NONE")
        # The same batches on both sides, but no task's runs share one.
        apart = [dict(r, batch="b1" if int(r["task"][-1]) < 5 else "b2") for r in spread("plugin", "lookup", 10, 10, 0.1)]
        apart += [dict(r, batch="b2" if int(r["task"][-1]) < 5 else "b1") for r in spread("defaults", "lookup", 10, 10, 0.5)]
        v = self.verdict(apart)
        self.assertEqual(v["verdict"], "REFUSED")
        self.assertIn("`lookup-0` in batch `b1` ran 10 times under `plugin` and 0 under `defaults`", v["reason"])

    def test_more_than_a_quarter_of_runs_with_a_bash_denial_gets_no_verdict(self):
        denied = [{"tool": "Bash", "input": "python3 -m unittest"}]
        ours = spread("plugin", "lookup", 6, 12, 0.10)
        for r in ours[:18]:  # 18 of 72 is a quarter, not more
            r["permission_denials"] = denied
        theirs = spread("defaults", "lookup", 6, 12, 0.50)
        self.assertEqual(self.verdict(ours + theirs)["verdict"], "WIN")
        ours[18]["permission_denials"] = [{"tool": "Bash", "input": "pytest"}]
        v = self.verdict(ours + theirs)
        self.assertEqual(v["verdict"], "REFUSED")
        self.assertIn("Bash denied in 19 of 72 `plugin` runs", v["reason"])
        self.assertEqual(analyze.bash_denials(ours), (19, 72))

    def test_a_verdict_never_mixes_plugin_builds_budgets_versions_or_uncommitted_code(self):
        ours, theirs = spread("plugin", "lookup", 6, 12, 0.10), spread("defaults", "lookup", 6, 12, 0.50)
        self.assertEqual(self.verdict(ours + theirs)["verdict"], "WIN")
        # A task may run at its own budget, as long as both sides ran it at that one.
        dear = lambda side: [dict(r, budget_usd=2.0 if r["task"] == "lookup-3" else 0.5) for r in side]  # noqa: E731
        self.assertEqual(self.verdict(dear(ours) + dear(theirs))["verdict"], "WIN")
        cases = (([dict(r, plugin_hash=f"h{i % 2}") for i, r in enumerate(ours)], theirs,
                  "`plugin`'s runs loaded 2 plugin builds (`plugin_hash`)"),
                 (dear(ours), [dict(r, budget_usd=0.5) for r in theirs],
                  "`lookup-3` ran at budget 2.0 under `plugin` and 0.5 under `defaults` (`budget_usd`)"),
                 (ours, [dict(r, claude_version="2.1.333" if r["task"] == "lookup-0" else None) for r in theirs],
                  "`lookup-0` ran at Claude Code None under `plugin` and 2.1.333 under `defaults` (`claude_version`)"),
                 (ours, [dict(r, bench_dirty=i < 2) for i, r in enumerate(theirs)],
                  "2 of the runs ran from code with uncommitted changes (`bench_dirty`)"),
                 ([dict(r, auth="ANTHROPIC_API_KEY") for r in ours], [dict(r, auth="none" if r["task"] == "lookup-5" else
                                                                         "ANTHROPIC_API_KEY") for r in theirs],
                  "the runs paid with 2 credentials (`auth`): `ANTHROPIC_API_KEY`, `none`; they price cache writes "
                  "differently"))
        # A row from before `auth` was recorded says nothing about it.
        self.assertEqual(self.verdict([dict(r, auth="none") for r in ours] + theirs)["verdict"], "WIN")
        for mine, yours, why in cases:
            with self.subTest(why=why):
                v = self.verdict(mine + yours)
                self.assertEqual(v["verdict"], "REFUSED")
                self.assertIn(why, v["reason"])

    def test_the_page_states_the_budget_cap_the_runs_had(self):
        base = full_row(task="bugfix-median", main_model="sonnet", passed=True, **{"class": "bugfix"})
        data = [dict(base, config="defaults", budget_usd=2.0), dict(base, config="plugin", budget_usd=2.0),
                dict(base, config="plugin", budget_usd=0.5)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.jsonl"
            write_rows(path, data)
            page = analyze.build_page(analyze.load([path]))
        self.assertIn("- Budget cap of a run (`--budget`, recorded as `budget_usd`): $0.50 in 1 run; $2.00 in 2 runs.", page)
        self.assertIn("--budget <usd> --max-total <usd>", page)
        self.assertNotIn("--budget 0.5", page)

    def test_the_page_says_none_for_a_configuration_that_started_no_agent(self):
        base = full_row(task="bugfix-median", main_model="sonnet", passed=True, **{"class": "bugfix"})
        data = [dict(base, config="defaults", agents_started={"general-purpose": 2}),
                dict(base, config="plugin", agents_started={})]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.jsonl"
            write_rows(path, data)
            page = analyze.build_page(analyze.load([path]))
        line = next(line for line in page.splitlines() if line.startswith("- Agents started, by configuration"))
        self.assertTrue(line.endswith("`defaults` general-purpose x2; `plugin` none."), line)

    def test_the_page_counts_runs_on_a_machine_with_managed_settings(self):
        base = full_row(task="bugfix-median", main_model="sonnet", passed=True, **{"class": "bugfix"})
        data = [dict(base, config="defaults", managed_settings=["/etc/claude-code/managed-settings.json"]),
                dict(base, config="plugin")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.jsonl"
            write_rows(path, data)
            page = analyze.build_page(analyze.load([path]))
        self.assertIn("- 1 run(s) here ran on a machine with managed settings files or a macOS plist", page)

    def test_a_run_the_harness_stopped_counts_as_failed_and_the_page_counts_them(self):
        base = full_row(task="bugfix-median", main_model="sonnet", passed=True, **{"class": "bugfix"})
        older = {k: v for k, v in base.items() if k != "stopped_by"}  # a row from before the field
        data = [dict(older, config="defaults", exit_code=None, subtype=None),
                dict(older, config="defaults", exit_code=1, subtype="error_max_budget_usd"),
                dict(older, config="defaults"), dict(base, config="plugin", stopped_by="budget"), dict(base, config="plugin")]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.jsonl"
            write_rows(path, data)
            loaded = analyze.load([path])
            page = analyze.build_page(loaded)
        self.assertEqual([(r["config"], r["passed"], r.get("stopped_by")) for r in loaded.rows],
                         [("defaults", False, "timeout"), ("defaults", False, "budget"), ("defaults", True, None),
                          ("plugin", False, "budget"), ("plugin", True, None)])
        self.assertIn("- Runs the harness stopped, by configuration: `defaults` 2 of 3 (1 by the budget cap, 1 by the "
                      "timeout); `plugin` 1 of 2 (1 by the budget cap).", page)
        self.assertIn("A run the harness stopped, by the timeout or by the budget cap", page)

    def test_the_page_says_which_checks_were_mended_after_the_runs_and_each_arms_solved_runs_before_and_now(self):
        def again(task, config, was, now, revision=1, **extra):
            row = full_row(task=task, config=config, passed=now, **extra)
            return dict(row, graded_before={"grade": dict(row["grade"], check_hash="0" * 16), "passed": was, "task_revision": revision})
        stopped = again("review-billing-change", "plugin", False, False, stopped_by="timeout")
        stopped["grade"] = dict(stopped["grade"], verdict="fail", reason="stopped" + rowfile.STOPPED_PASSES)
        data = [again("review-billing-change", "defaults", False, True), again("review-dispatch-change", "defaults", True, False),
                again("review-seeded-diff", "defaults", True, True, revision=2), full_row(task="lookup-todo-count", config="defaults"),
                again("review-billing-change", "plugin", False, True), stopped]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.jsonl"
            write_rows(path, data)
            page = analyze.build_page(analyze.load([path]))
            write_rows(path, data[3:4])
            self.assertNotIn("graded_before", analyze.build_page(analyze.load([path])))
        said = next(line for line in page.splitlines() if "graded_before" in line)
        why = {t["id"]: t["revisions"] for t in run.load_tasks() if "revisions" in t}
        self.assertEqual(said, (
            "**The checks of 3 tasks had faults and were mended after these runs.** All 5 runs of those tasks, in every arm, were "
            "then graded again from the work they left, and none was run again. `review-billing-change` and `review-dispatch-change`: "
            f"{why['review-billing-change']['2']}. `review-seeded-diff`: {why['review-seeded-diff']['3']}. The list of real defects a "
            "review may name this way was made with the stored answers in view. Solved before and now: `defaults` 3 and 3 "
            "(2 changed), `plugin` 0 and 1 (1 changed). 1 run went from solved to failed. Each raw line keeps its first grade in "
            "`graded_before`."))
        halted = next(line for line in page.splitlines() if line.startswith("- Runs the harness stopped, by"))
        self.assertTrue(halted.endswith("files of 1 of them, on `review-billing-change`, pass the check; by this rule those runs stay failed."))

    def test_a_baseline_whose_stopped_runs_decide_the_verdict_gets_no_verdict(self):
        # Half the baseline's runs hit the cap: as failures they make the dearer router the cheaper per solved task.
        theirs = spread("defaults", "lookup", 6, 12, 0.20)
        for r in theirs[::2]:
            r.update(passed=False, stopped_by="budget")
        v = self.verdict(spread("plugin", "lookup", 6, 12, 0.30) + theirs)
        self.assertEqual(v["verdict"], "REFUSED")
        self.assertIn("36 of `defaults`'s 72 runs were stopped by the harness (36 by the budget cap); counted as "
                      "solved, the verdict would be LOSE", v["reason"])
        # A few stopped runs that don't decide it leave the verdict, and the router's own count against it.
        dear = spread("defaults", "lookup", 6, 12, 0.50)
        dear[0].update(passed=False, stopped_by="timeout")
        self.assertEqual(self.verdict(spread("plugin", "lookup", 6, 12, 0.10) + dear)["verdict"], "WIN")
        ours = spread("plugin", "lookup", 6, 12, 0.10, solved=6)
        for r in ours:
            r.update(stopped_by=None if r["passed"] else "budget")
        self.assertEqual(self.verdict(ours + spread("defaults", "lookup", 6, 12, 0.50))["verdict"], "LOSE")

    def test_a_current_row_graded_by_another_check_stops_the_page(self):
        task = next(t for t in run.load_tasks() if t["id"] == "lookup-todo-count")
        today = {"verdict": "pass", "reason": "solved", "check_hash": run.check_hash(task["dir"] / "check.py")}
        good = full_row(task=task["id"], task_revision=task["revision"], grade=today)
        other = dict(good, grade=dict(today, check_hash="f" * 16))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "a.jsonl"
            path.write_text(json.dumps(good) + "\n", encoding="utf-8")
            self.assertEqual(len(analyze.load([path]).rows), 1)
            path.write_text(json.dumps(other) + "\n", encoding="utf-8")
            with self.assertRaises(SystemExit) as raised:
                analyze.load([path])
            self.assertIn(f"`lookup-todo-count`: a row graded by check ffffffffffffffff, today's is {today['check_hash']}",
                          str(raised.exception))
            path.write_text(json.dumps(dict(other, task_revision=0)) + "\n", encoding="utf-8")
            self.assertEqual(len(analyze.load([path]).stale), 1)  # an earlier revision is left out, not checked

    def test_batches_that_did_not_run_together_get_no_verdict(self):
        ours = spread("plugin", "lookup", 6, 12, 0.10, batch="b1")
        self.assertEqual(self.verdict(ours + spread("defaults", "lookup", 6, 12, 0.50, batch="b1"))["verdict"], "WIN")
        v = self.verdict(ours + spread("defaults", "lookup", 6, 12, 0.50, batch="b2"))
        self.assertEqual(v["verdict"], "REFUSED")
        self.assertIn("`lookup-0` in batch `b1` ran 12 times under `plugin` and 0 under `defaults`", v["reason"])

    def test_pass_rate_intervals_are_exact_binomial(self):
        self.assertAlmostEqual(analyze.exact_interval(10, 10)[0], 0.025 ** 0.1, places=6)
        self.assertEqual(analyze.exact_interval(10, 10)[1], 1.0)
        self.assertEqual(analyze.exact_interval(0, 10)[0], 0.0)
        low, high = analyze.exact_interval(3, 10)  # the textbook Clopper-Pearson interval
        self.assertAlmostEqual(low, 0.0667, places=3)
        self.assertAlmostEqual(high, 0.6525, places=3)

    def quality(self, data):
        summary = analyze.summarize(data, routers=frozenset({"plugin"}), router="plugin", draws=200, seed=1)
        return {s["class"]: s for s in summary}["lookup"]["quality"]

    def test_a_class_where_haiku_high_keeps_up_with_defaults_is_saturated(self):
        data = [r for c, usd in (("plugin", 0.1), ("defaults", 0.3), ("haiku-medium", 0.1))
                for r in spread(c, "lookup", 6, analyze.MIN_RUNS, usd)]
        self.assertIs(self.quality(data)["saturated"], True)
        recorded = [full_row(task=r["task"], config=r["config"], total_cost_usd=r["total_cost_usd"],
                             **{"class": "lookup"}) for r in data]
        page = analyze.build_page(dataclasses.replace(analyze.load([]), rows=recorded))
        # The all-tasks row is the one a verdict is read from, so its saturation is printed and counted too.
        self.assertIn("2 of 2 rows below are saturated (1 of 1 `all tasks` rows): on their tasks the cheapest forced "
                      "baseline, `haiku-medium` (every subagent on Haiku), wasn't shown to solve fewer runs than "
                      "`defaults` (subagents on the session model), so an equal pass rate there says nothing about "
                      "quality.", page)
        quality = page.split("### Do the tasks tell models apart")[1].split("###")[0]
        # The test is one-sided: it asks only whether haiku-medium solved fewer, never whether the gap is chance.
        for row in ("lookup", "all tasks"):
            self.assertIn(f"- {row}: saturated, `haiku-medium` solved 60 of 60 and `defaults` 60 of 60 (exact one-sided "
                          "p = 1.000), so `haiku-medium` wasn't shown to solve fewer and these tasks can't tell models "
                          "apart.", quality)
        self.assertNotIn("could be chance", page)
        # The margin and the intervals are points of pass rate, never a share of it.
        self.assertIn("its pass rate shown no more than 10 points behind", page)
        self.assertIn("is saturated when an exact one-sided test (5%, at least 10 runs of each) doesn't show "
                      "`haiku-medium` (every subagent on Haiku) solving fewer runs than `defaults`", page)
        self.assertRegex(page, r"pass rate -\d+ to \+\d+ points \(95% intervals")
        self.assertNotRegex(page, r"[+-]\d+% to")
        n = analyze.MIN_RUNS
        behind = (rows("plugin", "lookup", [0.3] * n, [True] * n) + rows("defaults", "lookup", [0.4] * n, [True] * n)
                  + rows("haiku-medium", "lookup", [0.2] * n, [True] * 4 + [False] * 6))
        self.assertIs(self.quality(behind)["saturated"], False)
        self.assertIsNone(self.quality([r for r in behind if r["config"] != "defaults"])["saturated"])

    def test_the_saturation_cut_off_sits_between_6_and_7_of_10_against_10_of_10(self):
        n = analyze.MIN_RUNS
        for solved, saturated in ((6, False), (7, True)):  # exact one-sided p = 0.043 and 0.105
            data = (rows("plugin", "lookup", [0.3] * n, [True] * n) + rows("defaults", "lookup", [0.4] * n, [True] * n)
                    + rows("haiku-medium", "lookup", [0.2] * n, [True] * solved + [False] * (n - solved)))
            found = self.quality(data)
            self.assertIs(found["saturated"], saturated, solved)
            self.assertIn(f"p = {0.043 if solved == 6 else 0.105:.3f}", found["reason"])

    def test_baselines_that_cost_the_same_per_solved_task_as_the_router_do_not_outrank_it(self):
        data = [r for c, usd in (("plugin", 0.10), ("defaults", 0.50), ("haiku-medium", 0.10))
                for r in spread(c, "lookup", 6, 12, usd)]
        row = analyze.summarize(data, routers=frozenset({"plugin"}), router="plugin", draws=200, seed=1)
        self.assertEqual({s["class"]: s["rank"] for s in row}["lookup"], 1)

    def test_a_cells_draws_do_not_depend_on_the_other_cells(self):
        n = analyze.MIN_RUNS
        plugin = rows("plugin", "lookup", [0.1, 0.2, 0.3, 0.4, 0.5, 0.9, 0.15, 0.35, 0.6, 0.7], [True] * n)
        alone = self.summary(plugin)["lookup"]["configs"]["plugin"]
        beside = self.summary(plugin + rows("defaults", "lookup", [0.2, 0.9] * (n // 2), [True] * n))["lookup"]["configs"]["plugin"]
        self.assertEqual(alone["cps_ci"], beside["cps_ci"])
        elsewhere = analyze.summarize(plugin, routers=frozenset({"plugin"}), draws=500, seed=1, session="sonnet")
        self.assertNotEqual(elsewhere[0]["configs"]["plugin"]["cps_ci"], alone["cps_ci"])

    def test_a_task_splits_the_models_when_the_strong_one_solves_most_and_the_weak_one_few(self):
        def task_rows(task, strong, weak):
            return [{"task": task, "config": c, "passed": p} for c, ps in (("defaults", strong), ("haiku-medium", weak))
                    for p in ps]
        data = (task_rows("a", [True, True, False], [False, True, False])   # 2 of 3 and 1 of 3: splits
                + task_rows("b", [True, True, True], [True, False, False])  # 1 of 3: splits
                + task_rows("c", [True, False, False], [False, False, False])  # strong under 2 of 3
                + task_rows("d", [True, True, True], [True, True, False]))  # weak over 1 of 3
        self.assertEqual(analyze.splitting_tasks(data), ["a", "b"])
        self.assertIsNone(analyze.splitting_tasks([r for r in data if r["config"] == "defaults"]))

    def test_a_class_with_no_router_or_baseline_has_no_verdict(self):
        row = self.summary(rows("defaults", "lookup", [0.3], [True]))["lookup"]
        self.assertEqual((row["verdicts"], row["status"]), ({}, "REFUSED"))

    @staticmethod
    def page_args(tmp):
        res = Path(tmp) / "results"
        res.mkdir(exist_ok=True)
        data = rows("plugin", "lookup", [0.1, 0.2], [True, False]) + rows("defaults", "lookup", [0.3, 0.4], [True, True])
        records = [dict(r, main_model="fixture-model", started_at="2026-11-22T10:00:00+00:00", claude_version="2.1.330",
                        models={}) for r in data]
        path = res / "a-lookup-2026-11-22.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
        return path, Path(tmp) / "page.md"

    def check(self, *args):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = analyze.main([*map(str, args), "--check"])
        return code, err.getvalue()

    def test_check_fails_on_a_stale_page_and_passes_on_a_fresh_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, out = self.page_args(tmp)
            self.assertEqual(analyze.main([str(path), "--out", str(out)]), 0)
            self.assertEqual(self.check(path, "--out", out), (0, ""))
            fresh = out.read_text(encoding="utf-8")
            out.write_text(fresh + "x", encoding="utf-8")
            code, err = self.check(path, "--out", out)
            self.assertEqual(code, 1)
            self.assertIn("page.md: out of date, run python3 bench/analyze.py", err)
            self.assertEqual(out.read_text(encoding="utf-8"), fresh + "x")
            out.unlink()
            self.assertEqual(self.check(path, "--out", out)[0], 1)
            self.assertFalse(out.exists())

    def test_the_page_keeps_the_head_docs_assets_wrote(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, out = self.page_args(tmp)
            out.write_text("<!-- Page head, x -->\nhead\n<!-- End of page head. -->\n\n# old\n", encoding="utf-8")
            analyze.main([str(path), "--out", str(out)])
            page = out.read_text(encoding="utf-8")
            self.assertTrue(page.startswith("<!-- Page head, x -->\nhead\n<!-- End of page head. -->\n\n# Benchmarks\n"))
            self.assertEqual(self.check(path, "--out", out), (0, ""))
            out.unlink()
            analyze.main([str(path), "--out", str(out)])
            self.assertTrue(out.read_text(encoding="utf-8").startswith("# Benchmarks\n"))

    def test_an_unreadable_page_is_stale(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, out = self.page_args(tmp)
            out.write_bytes(b"\xff\xfe\x00 not utf-8")
            code, err = self.check(path, "--out", out)
        self.assertEqual(code, 1)
        self.assertIn("out of date", err)

    def test_one_results_file_in_two_spellings_counts_its_aside_lines_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, _ = self.page_args(tmp)
            (path.parent / "limited").mkdir()
            line = json.dumps({"task": "t", "config": "plugin", "started_at": "2026-11-22T10:00:00+00:00",
                               "limited_reason": "network", "schema": run.ROW_SCHEMA})
            (path.parent / "limited" / "a.jsonl").write_text(line + "\n", encoding="utf-8")
            aside = path.parent / "limited" / "a.jsonl"
            results = analyze.load([path, path.parent / ".." / path.parent.name / path.name, aside,
                                    path.parent / ".." / path.parent.name / "limited" / "a.jsonl"])
        self.assertEqual(len(results.files), 2)
        self.assertEqual(len(results.aside), 1)

    def test_the_task_list_comes_from_the_rows(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, out = self.page_args(tmp)
            analyze.main([str(path), "--out", str(out)])
            page = out.read_text(encoding="utf-8")
        tasks = page.split("## Task set")[1].split("## ")[0]
        self.assertIn("The tables count runs of these 1 tasks:\n\n- `lookup-1` (lookup)", tasks)
        never = next(line for line in tasks.splitlines() if line.startswith("Defined under `bench/tasks/`"))
        self.assertIn("`lookup-todo-count`", never)
        self.assertNotIn("`lookup-1`", never)

    def test_check_reads_the_page_as_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, out = self.page_args(tmp)
            analyze.main([str(path), "--out", str(out)])
            out.write_bytes(out.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            self.assertEqual(self.check(path, "--out", out), (0, ""))

    def test_argv_order_and_repeats_do_not_change_the_page(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, out = self.page_args(tmp)
            b = a.with_name("b-lookup-2026-11-22.jsonl")
            later = a.read_text(encoding="utf-8").replace("0.3", "0.35").replace("0.1", "0.15").splitlines()
            b.write_text("".join(json.dumps(dict(r, run=r["run"] + 10)) + "\n" for r in map(json.loads, later)), encoding="utf-8")
            pages = []
            for argv in ([b, a], [a, b], [a, b, a]):
                analyze.main([*map(str, argv), "--out", str(out)])
                pages.append(out.read_text(encoding="utf-8"))
            self.assertEqual(pages[0], pages[1])
            self.assertEqual(pages[1], pages[2])

    def test_a_row_below_the_current_schema_is_refused_naming_its_file_and_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, out = self.page_args(tmp)
            good = path.read_text(encoding="utf-8")
            for name, row in (("older.jsonl", {"schema": run.ROW_SCHEMA - 1}), ("unmarked.jsonl", {"schema": None})):
                with self.subTest(name):
                    bad = path.with_name(name)
                    line = json.loads(good.splitlines()[0])
                    bad.write_text(good + json.dumps({k: v for k, v in dict(line, **row).items() if v is not None}) + "\n",
                                   encoding="utf-8")
                    with self.assertRaises(SystemExit) as raised:
                        analyze.main([str(path), str(bad), "--out", str(out)])
                    self.assertIn(f"{bad.resolve()}:5: row schema {row['schema'] or 'missing'}", str(raised.exception))
                    self.assertFalse(out.exists())
                    bad.unlink()
            limited = path.parent / "limited"
            limited.mkdir()
            (limited / path.name).write_text(json.dumps({"task": "t", "limited_reason": "limit"}) + "\n", encoding="utf-8")
            with self.assertRaises(SystemExit) as raised:
                analyze.load([path, limited / path.name])
            self.assertIn(f"{(limited / path.name).resolve()}:1", str(raised.exception))
        self.assertEqual(full_row()["schema"], run.ROW_SCHEMA)  # what the runner writes is never refused

    def test_a_bad_row_or_an_empty_file_stops_the_build_and_the_check_naming_its_file_and_line(self):
        def drop(field):
            return lambda r: {k: v for k, v in r.items() if k != field}
        cases = {"duplicate": (lambda r: r, "a second row of task `lookup-1`, config `plugin`, run 0"),
                 "nan": (lambda r: dict(r, total_cost_usd=float("nan")), "total_cost_usd NaN"),
                 "infinite": (lambda r: dict(r, total_cost_usd=float("inf")), "total_cost_usd Infinity"),
                 "negative": (lambda r: dict(r, total_cost_usd=-1.0), "total_cost_usd -1.0"),
                 "text cost": (lambda r: dict(r, total_cost_usd="0.1"), 'total_cost_usd "0.1"'),
                 "no run": (drop("run"), "no `run`"), "no passed": (drop("passed"), "no `passed`"),
                 "no cost": (drop("total_cost_usd"), "no `total_cost_usd`"), "no config": (drop("config"), "no `config`")}
        with tempfile.TemporaryDirectory() as tmp:
            path, out = self.page_args(tmp)
            good = path.read_text(encoding="utf-8")
            first = json.loads(good.splitlines()[0])
            for name, (change, said) in {**cases, "empty": (None, "no rows")}.items():
                bad = path.with_name("bad.jsonl")
                bad.write_text("" if change is None else json.dumps(change(first)) + "\n", encoding="utf-8")
                for check in ((), ("--check",)):
                    with self.subTest(name, check=check), self.assertRaises(SystemExit) as raised:
                        analyze.main([str(path), str(bad), "--out", str(out), *check])
                    message = str(raised.exception)
                    self.assertTrue(message.startswith(f"{bad.resolve()}{'' if change is None else ':1'}: "), message)
                    self.assertIn(said, message)
                    self.assertNotIn("\n", message)
                    self.assertFalse(out.exists())

    def test_with_no_rows_the_page_is_short_and_says_no_round_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "page.md"
            pages = []
            # A shell passes a pattern that matched nothing as it is, or with nullglob drops it.
            for argv in ([str(Path(tmp) / "results" / "*.jsonl")], []):
                with self.subTest(argv=argv):
                    self.assertEqual(analyze.main([*argv, "--out", str(out)]), 0)
                    self.assertEqual(self.check(*argv, "--out", out), (0, ""))
                    pages.append(out.read_text(encoding="utf-8"))
            full = analyze.build_page(analyze.load([self.page_args(tmp)[0]]))
        page = pages[0]
        self.assertEqual(pages[0], pages[1])
        self.assertIn("No round has been recorded yet.", page.split("\n\n")[1])
        for text in ("## How to read it", "WIN, at a look only", "LOSE: the router's pass rate", "## Configurations",
                     "- `plugin`: Model Router as shipped, with its default options, loaded with --plugin-dir", "- `defaults`: No plugin",
                     "python3 bench/run.py --tasks <ids>"):
            self.assertIn(text, page)
        for gone in ("## Results", "## Setup", "## Task set", "runs, $", "schema", "sandbox"):
            self.assertNotIn(gone, page)
        self.assertLess(len(page), len(full))

    def test_a_page_built_from_rows_has_no_round_sections_and_analyze_names_no_removed_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, _ = self.page_args(tmp)
            page = analyze.build_page(analyze.load([path]))
        self.assertNotIn("## Exploratory rounds", page)
        self.assertNotIn("## Decision rounds", page)
        self.assertNotRegex((ROOT / "bench" / "analyze.py").read_text(encoding="utf-8"), r"(?i)pilot|decision-rounds")

    def test_main_reads_configurations_and_tasks_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, out = self.page_args(tmp)
            with unittest.mock.patch.object(run, "load_configs", wraps=run.load_configs) as configs, \
                    unittest.mock.patch.object(run, "load_tasks", wraps=run.load_tasks) as tasks:
                analyze.main([str(path), "--out", str(out)])
        self.assertEqual((configs.call_count, tasks.call_count), (1, 1))

    def test_each_session_model_gets_its_own_table_and_router(self):
        real = full_row(task="bugfix-median", **{"class": "bugfix"})
        n = analyze.MIN_RUNS
        sonnet = [dict(real, main_model="sonnet", config=c, total_cost_usd=usd, passed=True)
                  for c, usd in (("plugin", 0.3), ("defaults", 0.2)) for _ in range(n)]
        opus = [dict(real, main_model="claude-opus-5-5", config=c, total_cost_usd=usd, passed=True)
                for c, usd in (("plugin", 0.5), ("plugin-variant", 0.4), ("defaults", 0.9)) for _ in range(n)]
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp) / "results"
            res.mkdir()
            write_rows(res / "a-bugfix-2026-11-22.jsonl", sonnet + opus)
            out = Path(tmp) / "page.md"
            analyze.main([str(res / "a-bugfix-2026-11-22.jsonl"), "--out", str(out)])
            page = out.read_text(encoding="utf-8")
            analyze.main([str(res / "a-bugfix-2026-11-22.jsonl"), "--out", str(out), "--router", "plugin-variant"])
            chosen = out.read_text(encoding="utf-8")
        opus_part = page.split("## Results: session model `claude-opus-5-5`")[1].split("## Results: session model")[0]
        sonnet_part = page.split("## Results: session model `sonnet`")[1].split("## How to read it")[0]
        self.assertIn("router: `plugin`", opus_part)
        self.assertIn("$0.9000 per solved", opus_part)  # Opus defaults, not pooled with Sonnet's
        self.assertIn("bugfix: no difference shown against `defaults`", opus_part)
        self.assertIn("router: `plugin`", sonnet_part)
        self.assertIn("bugfix: no difference shown against `defaults`", sonnet_part)
        self.assertNotIn("$0.9000", sonnet_part)
        self.assertIn("router: `plugin-variant`", chosen.split("## Results: session model `claude-opus-5-5`")[1])

    def test_the_page_says_each_run_has_its_own_config_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = analyze.build_page(analyze.load([self.page_args(tmp)[0]]))
        self.assertIn("Each run starts in a fresh copy of the task's files, outside any repository, with a Claude "
                      "Code config folder of its own inside that copy", page)
        self.assertRegex(page, r"The router keeps state \([^)]*\) inside the run's own config folder")
        self.assertIn("- Sessions are saved in the run's own config folder", page)

    def test_the_page_says_the_router_names_a_model_for_a_call_that_names_none(self):
        # README "What it can't do": the router names a model on every subagent call that names none.
        page = analyze.build_page(analyze.load([]))
        self.assertIn("a model for a call that names none", page)
        self.assertNotIn("stays on its parent's", page)

    def test_the_page_reports_latency_cache_level_accuracy_and_escalation(self):
        real = full_row(task="bugfix-median", **{"class": "bugfix"})
        usage = {"m": {"inputTokens": 10, "cacheReadInputTokens": 80, "cacheCreationInputTokens": 10}}
        first = {"agent": "model-router:implementer", "level": "standard", "escalated_from": None}
        redo = {"agent": "general-purpose", "level": "complex", "escalated_from": "standard"}
        # A marked redo of a call with no run on record names the level it would get unmarked, which never ran.
        unmarked = dict(redo, on_record=False)
        call = {"agent": "general-purpose", "named_model": None, "named_effort": None, "ran_on": None}
        base = dict(real, main_model="sonnet", models=usage, cache_read_tokens=80, cache_write_tokens=10, fresh_input_tokens=10)
        router = [dict(base, config="plugin", wall_ms=10000, passed=True, routed=[first],
                       agent_calls=[dict(call, named_model="sonnet")]),
                  dict(base, config="plugin", wall_ms=20000, passed=False, routed=[first, redo, unmarked],
                       agent_calls=[call, dict(call, named_model="opus", named_effort="high"), call],
                       permission_denials=[{"tool": "Bash", "input": "python3 -m unittest"}]),
                  dict(base, config="plugin", wall_ms=40000, passed=True)]  # no record, so no `routed`
        # No `wall_ms`: Claude Code's duration_ms alone is not taken as wall time.
        plain = [dict(base, config="defaults", duration_ms=5000, passed=True) for _ in range(2)]
        for r in plain:
            r.pop("wall_ms")
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp) / "results"
            res.mkdir()
            write_rows(res / "a-bugfix-2026-11-22.jsonl", router + plain)
            out = Path(tmp) / "page.md"
            analyze.main([str(res / "a-bugfix-2026-11-22.jsonl"), "--out", str(out)])
            page = out.read_text(encoding="utf-8")
        metrics = page.split("### Run metrics")[1].split("##")[0]
        row = next(line for line in metrics.splitlines() if line.startswith("| bugfix "))
        # Nearest-rank p50 and p90 of 10, 20 and 40 s; cache reads 80 of 100 input tokens.
        self.assertIn("p50 20 s, p90 40 s, cache 80%, Bash denied in 1 of 3, model named on 2 of 4 Agent calls and "
                      "effort on 1, accuracy by level: standard 1/1 (1 of 3 runs; 2 left out for no spawn, spawns at more than one level or no record), escalated 1 of 4 spawns", row)
        self.assertIn("latency n/a, cache 80%, Bash denied in 0 of 2, model named on 0 of 0 Agent calls and effort "
                      "on 0, not routed", row)
        self.assertIn("- Runs with a Bash denial, by configuration: `defaults` 0 of 2; `plugin` 1 of 3.", page)
        never = next(line for line in page.splitlines() if line.startswith("Defined in `bench/configs.json` but"))
        self.assertIn("`haiku-medium`", never)
        self.assertNotIn("`defaults`", never)

    def test_a_page_whose_only_set_aside_rows_were_rejected_by_the_api_prints_a_full_sentence(self):
        base = full_row(task="bugfix-median", main_model="sonnet", started_at="2026-11-22T10:00:00+00:00",
                        **{"class": "bugfix"})
        lost = dict(base, config="plugin", started_at="2026-11-22T09:00:00+00:00")
        for reasons, want in ((["api_rejected"] * 2, "2 had a request the API rejected with a 4xx status, at no cost. "),
                              (["api_rejected", "mystery"], "1 had a request the API rejected with a 4xx status, at no "
                               "cost, 1 for a reason this page has no wording for (`limited_reason` on the row). "),
                              (["mystery"], "before or during the task: 1 for a reason this page has no wording for")):
            with self.subTest(reasons=reasons), tempfile.TemporaryDirectory() as tmp:
                res = Path(tmp) / "results"
                (res / "limited").mkdir(parents=True)
                (res / "a-bugfix-2026-11-22.jsonl").write_text(json.dumps(dict(base, config="plugin")) + "\n")
                (res / "limited" / "a-bugfix-2026-11-22.jsonl").write_text(
                    "".join(json.dumps(dict(lost, limited_reason=r)) + "\n" for r in reasons))
                out = Path(tmp) / "page.md"
                analyze.main([str(res / "a-bugfix-2026-11-22.jsonl"), str(res / "limited" / "a-bugfix-2026-11-22.jsonl"),
                              "--out", str(out)])
                page = out.read_text(encoding="utf-8")
            self.assertIn(f"{len(reasons)} run(s) are set aside, outside the results, because the API stopped serving "
                          "them, before or during the task: ", page)
            self.assertIn(want, page)
            self.assertNotIn("task: .", page)
            self.assertNotIn(", ,", page)

    def test_the_page_reads_set_aside_rows_only_from_the_files_it_is_given(self):
        base = full_row(task="bugfix-median", main_model="sonnet", **{"class": "bugfix"})
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp) / "results"
            (res / "limited").mkdir(parents=True)
            given, aside, out = res / "a.jsonl", res / "limited" / "a.jsonl", Path(tmp) / "page.md"
            given.write_text(json.dumps(dict(base, config="plugin")) + "\n")
            alone = analyze.build_page(analyze.load([given]))
            aside.write_text(json.dumps(dict(base, config="plugin", limited_reason="network")) + "\n")
            self.assertEqual(analyze.build_page(analyze.load([given])), alone)
            self.assertEqual(analyze.main([str(given), "--out", str(out)]), 0)
            self.assertEqual(analyze.main([str(given), "--out", str(out), "--check"]), 0)
            self.assertEqual(len(analyze.load([given, aside]).aside), 1)
            self.assertIn("1 run(s) are set aside", analyze.build_page(analyze.load([given, aside])))

    def test_the_page_names_set_aside_runs_agent_spend_and_batches(self):
        base = full_row(task="bugfix-median", main_model="sonnet", started_at="2026-11-22T10:00:00+00:00",
                        **{"class": "bugfix"})
        lost = dict(base, config="plugin", task="bugfix-median", started_at="2026-11-22T09:00:00+00:00")
        cost = lost["total_cost_usd"]
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp) / "results"
            (res / "limited").mkdir(parents=True)
            write_rows(res / "old-bugfix-2026-11-22.jsonl", [dict(base, config="defaults", batch="old")] * 3)
            write_rows(res / "new-bugfix-2026-11-22.jsonl", [dict(base, config="plugin", task="bugfix-median", batch="new",
                       agent_costs={"main": 0.03, "model-router:implementer": 0.01})] * 2)
            write_rows(res / "limited" / "new-network.jsonl", [dict(lost, limited_reason="network"),
                                                               dict(lost, config="defaults", limited_reason="network")])
            write_rows(res / "limited" / "new-bugfix-2026-11-22.jsonl",
                       [dict(lost, task="bugfix-pagination", limited_reason="limit"),
                        dict(lost, task="bugfix-pagination", limited_reason="api_error"),
                        dict(lost, task="bugfix-pagination", limited_reason="plugin_not_loaded"),
                        dict(lost, task="bugfix-pagination", limited_reason="router_silent"),
                        dict(lost, task="bugfix-pagination", limited_reason="plugin_changed")])
            out = Path(tmp) / "page.md"
            analyze.main([str(p) for p in sorted(res.glob("**/*.jsonl"))] + ["--out", str(out)])
            page = out.read_text(encoding="utf-8")
        self.assertIn("4 run(s) are set aside, outside the results, because the API stopped serving them, before or "
                      "during the task: 2 lost the network, 1 hit a rate, session or weekly limit or a 5xx server error, "
                      "1 got an account error (a bad or revoked key, no credit, a spend limit or a model the account can't use), whatever was "
                      f"spent. By configuration: `defaults` 1 for ${cost:.2f}, `plugin` 3 for ${3 * cost:.2f}. 2 of them "
                      "were run again later", page)
        self.assertNotIn("Router spend by agent type", page)  # `agent_costs` lumps agents with no estimate into `main`
        self.assertIn("`defaults` old (3); `plugin` new (2)", page)
        self.assertIn("1 router run(s) are set aside, outside the results, because the plugin did not load", page)
        self.assertIn(f"(https://code.claude.com/docs/en/headless). By configuration: `plugin` 1 for ${cost:.2f}. Their "
                      "raw lines", page)
        self.assertIn("1 router run(s) are set aside, outside the results, because a subagent ran but the router has no "
                      "call on record", page)
        self.assertIn("because a file of the plugin copy", page)

    def test_the_page_says_per_session_model_how_the_runs_were_paid_for(self):
        base = full_row(task="bugfix-median", config="defaults", **{"class": "bugfix"})
        older = {k: v for k, v in base.items() if k != "auth"}  # a row from before the field was written
        data = ([dict(base, main_model="sonnet", auth="ANTHROPIC_API_KEY")] * 3
                + [dict(base, main_model=OPUS, auth="none")] * 2 + [dict(older, main_model=OPUS)])
        page = analyze.build_page(dataclasses.replace(analyze.load([]), rows=data))
        self.assertIn(f"- How the runs were paid for, by session model (`auth`, the `apiKeySource` of the run's "
                      f"`system/init` event): `{OPUS}`: no API key, so a login token, a bearer token or a cloud provider (`none`) in 2 "
                      "runs; not recorded in 1 run; `sonnet`: an API key (`ANTHROPIC_API_KEY`) in 3 runs.", page)

    def test_the_page_gives_each_configurations_cache_read_share_and_never_reads_a_missing_field_as_zero(self):
        base = full_row(task="bugfix-median", main_model="sonnet", **{"class": "bugfix"})
        warm = dict(base, cache_read_tokens=80, cache_write_tokens=15, fresh_input_tokens=5)
        older = {k: v for k, v in base.items() if k not in ("cache_read_tokens", "cache_write_tokens",
                                                           "fresh_input_tokens")}
        data = [dict(warm, config="defaults"), dict(warm, config="defaults", cache_read_tokens=0),
                dict(older, config="plugin"), dict(older, config="haiku-medium"), dict(warm, config="haiku-medium")]
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp) / "a-bugfix-2026-11-22.jsonl"
            write_rows(res, data)
            page = analyze.build_page(analyze.load([res]))
        line = next(line for line in page.splitlines() if line.startswith("- Input tokens read from the prompt cache"))
        self.assertIn("`defaults` 67% (2 runs)", line)  # 80 of 120
        self.assertIn("`haiku-medium` 80% (1 of 2 runs)", line)
        self.assertIn("`plugin` not recorded", line)
        self.assertNotIn("`plugin` 0%", line)
        self.assertIn("the account's prompt cache is warm across runs", line)
        self.assertNotIn("may read what earlier ones wrote", page)

    def test_the_page_names_the_task_shapes_no_run_covered_and_says_an_agent_team_cannot_run(self):
        base = full_row(task="bugfix-median", main_model="sonnet", **{"class": "bugfix"})
        data = [dict(base, config="defaults"), dict(base, config="plugin")]
        page = analyze.build_page(dataclasses.replace(analyze.load([]), rows=data))
        self.assertIn("Not covered yet: the fan-out, plan-then-build, redo and workflow shapes", page)
        self.assertIn("An agent-team shape can't run", page)

    def test_the_run_metrics_cache_cell_agrees_with_the_cache_line_on_rows_without_the_counts(self):
        base = full_row(task="bugfix-median", main_model="sonnet", **{"class": "bugfix"})
        warm = dict(base, cache_read_tokens=80, cache_write_tokens=15, fresh_input_tokens=5)
        older = {k: v for k, v in base.items() if k not in analyze.CACHE_FIELDS}
        data = [dict(older, config="plugin"), dict(older, config="haiku-medium"), dict(warm, config="haiku-medium")]
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp) / "a-bugfix-2026-11-22.jsonl"
            res.write_text("".join(json.dumps(dict(r, run=n)) + "\n" for n, r in enumerate(data)))
            page = analyze.build_page(analyze.load([res]))
        line = next(line for line in page.splitlines() if line.startswith("- Input tokens read from the prompt cache"))
        self.assertIn("`plugin` not recorded", line)
        self.assertIn("`haiku-medium` 80% (1 of 2 runs)", line)
        metrics = page.split("### Run metrics")[1].split("##")[0]
        self.assertIn("cache n/a", metrics)
        self.assertIn("cache 80% (1 of 2 runs)", metrics)


FIXTURE = ROOT / "tests" / "fixtures" / "claude-2.1.330-result.json"
AUTH = {"ANTHROPIC_API_KEY": "sk-test"}  # main refuses to start without a token or a key

# What run.router_kept gives for a run in which the router saw two calls and one was a redo.
KEPT = {"agents": {"model-router:implementer": {"calls": 1, "changed": 1, "levels": {"standard": 1}},
                   "model-router:verifier": {"calls": 1, "changed": 0, "levels": {"complex": 1}}}, "redos": 1, "told": ["table", "work"]}
PRICED = {"main": 0.03, "agents": {"a1": 0.07, "a2": 0.01}, "overlap": 0.0}
AGENT_TYPES = {"a1": "model-router:implementer", "a2": "model-router:verifier"}


def stub(tmp: Path, source: str) -> list[str]:
    """A stub claude run as `python stub.py`, the same on every OS."""
    path = Path(tmp) / "stub.py"
    path.write_text(source, encoding="utf-8")
    return [sys.executable, str(path)]


def run_options(claude, **extra):
    """The options run.run_one takes, for a stub claude."""
    return {"claude": claude, "model": "sonnet", "budget": 0.5, "timeout": 60,
            "plugin_dir": str(run.PLUGIN), "claude_version": "9.9.9 (stub)", "commit": None, **extra}


class SequentialLooks(unittest.TestCase):
    """The group-sequential reading: each look on the first runs of each task, the first look that ends the study decides."""

    def pair_rows(self, tasks, runs, ours_cost=0.10, theirs_cost=0.50, ours_pass=None):
        """`runs` runs of each of `tasks` tasks under plugin and defaults; `ours_pass(task, run)` says whether the router solved it."""
        def side(config, usd, passed):
            return [dict(r, task=f"lookup-{t}") for t in range(tasks)
                    for r in rows(config, "lookup", [usd] * runs, [passed(t, n) for n in range(runs)], f"lookup-{t}")]
        return side("plugin", ours_cost, ours_pass or (lambda t, n: True)), side("defaults", theirs_cost, lambda t, n: True)

    def read(self, ours, theirs, draws=1000):
        return analyze.sequential(ours, theirs, "seed", draws)

    def test_student_t_quantiles_match_the_tables(self):
        for p, df, want in ((0.975, 5, 2.5706), (0.975, 23, 2.0687), (0.95, 1, 6.3138), (0.995, 10, 3.1693),
                            (0.9, 2, 1.8856), (0.975, 1000, 1.9623)):
            self.assertAlmostEqual(analyze.t_quantile(p, df), want, places=3, msg=f"t({p}, {df})")
        # The same tail as a normal quantile: wider than z for few tasks, near it for many.
        self.assertGreater(analyze._t_bound(2.9, 5), 2.9)
        self.assertAlmostEqual(analyze._t_bound(2.0, 100000), 2.0, places=2)

    def test_the_cost_test_reports_its_degrees_of_freedom_and_the_bound_is_a_t_bound(self):
        ours = [dict(r, task=f"t{n}") for n, usd in enumerate((1.0, 2.0, 4.0)) for r in rows("plugin", "lookup", [usd], [True])]
        theirs = [dict(r, task=f"t{n}") for n in range(3) for r in rows("defaults", "lookup", [2.0], [True])]
        self.assertEqual(analyze.cost_test(ours, theirs)[2], 2)
        # The z test says cheaper (mean -0.2, se 0.1 gives -0.2 + 2.0 * 0.1 = 0); a t bound over 5 degrees of freedom does not.
        p = analyze.Paired((-0.1, 0.1), (-1.0, 0.0), 0.0, 0.02, (-0.45, 0.2, 5), 10)
        self.assertEqual(_verdict(p, (9, 10, 9, 10))[0], "NONE")
        wide = analyze.Paired((-0.1, 0.1), (-1.0, 0.0), 0.0, 0.02, (-0.45, 0.2, 100000), 10)
        self.assertEqual(_verdict(wide, (9, 10, 9, 10))[0], "WIN")

    def test_paired_gives_the_observed_gap_the_bootstraps_spread_and_the_fewest_runs(self):
        ours, theirs = self.pair_rows(24, 4)
        got = analyze._paired(ours, theirs, random.Random(1), 2000)
        # Every run solved on both sides: the spread is the added solved and failed run alone.
        self.assertEqual((got.gap, got.runs), (0.0, 4))
        self.assertAlmostEqual(got.sd, math.sqrt(2 * (5 / 6) * (1 / 6) / 6 / 24), delta=0.003)  # 0.044
        self.assertAlmostEqual(got.sd, 0.044, delta=0.003)
        short = analyze._paired(ours[:-1], theirs[:-1], random.Random(1), 200)
        self.assertEqual(short.runs, 3)  # the task with 3 runs sets it
        worse, _ = self.pair_rows(24, 4, ours_pass=lambda t, n: n < 3)
        got = analyze._paired(worse, theirs, random.Random(1), 500)
        self.assertAlmostEqual(got.gap, -0.25)
        self.assertAlmostEqual(sum(got.pass_ci) / 2, -0.25, delta=0.02)

    def test_the_first_look_cannot_win_with_24_tasks_all_solved_and_the_second_can(self):
        # sd 0.044 at 4 runs: 2.9 * 0.044 = 0.127 is past the 10-point margin; at 6 runs sd is 0.034 and 2.5 * 0.034 = 0.084 is inside.
        four = self.read(*self.pair_rows(24, 4))
        self.assertEqual(four[0], "NONE")
        self.assertIn("cheaper beyond noise, but the", four[1])
        six = self.read(*self.pair_rows(24, 6))
        self.assertEqual(six[0], "WIN")
        self.assertIn("at look 6 (z 2.5)", six[1])

    def test_a_look_is_read_on_the_first_runs_of_each_task_and_the_first_look_that_decides_wins(self):
        # The router fails every run after the sixth, which no look reads: the WIN at look 6 stands.
        ours, theirs = self.pair_rows(24, 12, ours_pass=lambda t, n: n < 6)
        code, reason, paired = self.read(ours, theirs)
        self.assertEqual((code, paired.runs), ("WIN", 6))
        self.assertTrue(reason.endswith("read at look 6, on the first 6 of 12 runs of each task"), reason)
        # And nothing after run 10 is read when no look decided earlier.
        ours, theirs = self.pair_rows(6, 14, ours_pass=lambda t, n: n < 10)
        self.assertEqual(self.read(ours, theirs)[2].runs, 10)

    def test_futility_stops_at_a_look_before_any_later_loss_can_show(self):
        # 2 of 6 tasks lose a run at look 4 (an 8.3 point gap, 22 of 24 against 24 of 24, no LOSE yet); every later run
        # fails, which would LOSE at look 6.
        ours, theirs = self.pair_rows(6, 10, ours_pass=lambda t, n: n < 4 and not (t < 2 and n == 0))
        code, reason, paired = self.read(ours, theirs)
        self.assertEqual((code, paired.runs), ("NONE", 4))
        self.assertTrue(reason.startswith("futility stop at 4 runs of each task"), reason)

    def test_a_loss_is_read_at_a_look_and_before_the_first_there_is_none(self):
        ours, theirs = self.pair_rows(5, 4, ours_pass=lambda t, n: n < 3)
        self.assertEqual(self.read(ours, theirs)[0], "LOSE")
        # 10 of 15 against 15 of 15 would pass the exact test, but 3 runs of each task is before the first look.
        ours, theirs = self.pair_rows(5, 3, ours_pass=lambda t, n: n < 2)
        code, reason, _ = self.read(ours, theirs)
        self.assertEqual(code, "NONE")
        self.assertIn("no look yet", reason)

    def test_the_page_says_the_harm_screen_is_read_at_the_looks_on_the_same_runs(self):
        page = analyze.build_page(analyze.load([]))
        self.assertIn("screen for harm outside the", page)
        self.assertIn("on the same first runs", page)
        self.assertIn("Student t bound", page)


class ControlArms(unittest.TestCase):
    """The forced-model arms are shown as references and never judged as baselines."""

    def data(self):
        return (spread("plugin", "lookup", 6, 12, 0.10) + spread("defaults", "lookup", 6, 12, 0.50)
                + spread("haiku-medium", "lookup", 6, 12, 0.02))

    def test_a_forced_model_control_sets_neither_the_status_nor_the_rank(self):
        kwargs = {"routers": frozenset({"plugin"}), "router": "plugin", "draws": 500, "seed": 1}
        judged = analyze.summarize(self.data(), **kwargs)[0]
        self.assertEqual((judged["status"], judged["rank"]), ("LOSE", 2))  # as a baseline, forced Haiku wins on cost
        row = analyze.summarize(self.data(), controls=frozenset({"haiku-medium"}), **kwargs)[0]
        self.assertEqual((row["status"], row["rank"]), ("WIN", 1))
        self.assertTrue(row["verdicts"]["haiku-medium"]["control"])
        self.assertNotIn("control", row["verdicts"]["defaults"])
        self.assertIn("for reference, against forced", row["reason"])
        self.assertIn("haiku-medium", row["configs"])  # its cell is still printed
        every = analyze.overall(self.data(), controls=frozenset({"haiku-medium"}), **kwargs)
        self.assertEqual((every["status"], every["rank"]), ("WIN", 1))

    def test_configs_json_marks_exactly_the_forced_model_arms_as_controls(self):
        configs = {c["id"]: c for c in run.load_configs()}
        marked = {name for name, c in configs.items() if c.get("control")}
        self.assertEqual(marked, {"haiku-high", "haiku-medium", "sonnet-medium", "opus-high"})
        self.assertTrue(all(not configs[n].get("plugin") and not configs[n].get("judged") and
                            configs[n]["env"].get("CLAUDE_CODE_SUBAGENT_MODEL_FORCE") for n in marked))
        self.assertEqual(analyze.load([]).controls, frozenset(marked))
        self.assertIn("it sets no status and no rank", analyze.build_page(analyze.load([])))

    def test_the_page_prints_a_control_line_beside_the_judged_ones(self):
        configs = run.load_configs()
        results = analyze.Results([], [dict(r, main_model="m") for r in self.data()], [], [], [], configs,
                                  run.load_tasks(), analyze.router_ids(configs),
                                  frozenset(c["id"] for c in configs if c.get("control")))
        page = analyze.render_sessions(analyze.sessions(results), {}, results.routers)
        line = next(x for x in page.splitlines() if x.startswith("- lookup: "))
        self.assertIn("WIN against `defaults`", line)
        self.assertIn("for reference, against forced", line)
        self.assertIn("against `haiku-medium`", line.split("for reference")[1])


def _verdict(p, solved):
    return analyze._at(p, solved)[:2]


class PromptShapes(unittest.TestCase):
    def test_rows_of_different_prompt_shapes_are_never_pooled_or_paired(self):
        new = spread("plugin", "lookup", 2, 4, 0.1, prompt_shape="coordinate")
        same = spread("defaults", "lookup", 2, 4, 0.5, prompt_shape="coordinate")
        old = spread("defaults", "lookup", 2, 4, 0.5)  # a row from the one-subagent prompt has no prompt_shape
        self.assertIsNone(analyze._refusal("plugin", new, "defaults", same))
        # Different shapes on the two sides: each side has one.
        self.assertIn("`defaults` (none)", analyze._refusal("plugin", new, "defaults", old))
        # One side with two shapes pooled in a task.
        pooled = [dict(r, prompt_shape="coordinate") if r["run"] % 2 else r for r in old]
        self.assertIn("`defaults` (coordinate, none)", analyze._refusal("plugin", new, "defaults", pooled))
        self.assertIsNone(analyze._refusal("plugin", old, "defaults", spread("defaults", "lookup", 2, 4, 0.5)))

    def test_an_arm_with_rows_of_another_prompt_shape_is_not_resumed_into(self):
        configs = {c["id"]: c for c in run.load_configs()}
        tasks = {t["id"]: t for t in run.load_tasks()}
        task = "lookup-retry-limit"
        want = run.prompt_shape(configs["plugin"], tasks[task])
        settings = run.arm_settings(configs["plugin"], OPUS, 900, 2.0)
        row = dict(settings, config="plugin", task=task)
        self.assertEqual(run.settings_mismatch([dict(row, prompt_shape=want)], configs, tasks, OPUS, 900, 2.0), [])
        old = run.settings_mismatch([row], configs, tasks, OPUS, 900, 2.0)
        self.assertEqual(old, [("plugin", f"prompt_shape on `{task}`", "none", want)])
        self.assertEqual(run.prompt_shape(configs["plugin-plain"], tasks[task]), "plain")


class AccuracyAndBeyond(unittest.TestCase):
    def test_a_coordinate_run_counts_toward_a_level_when_every_spawn_got_it_and_the_page_counts_the_rest(self):
        spawn = lambda level: {"agent": "general-purpose", "level": level}  # noqa: E731
        cell = [dict(config="plugin", passed=True, routed=[spawn("standard")] * 3),
                dict(config="plugin", passed=False, routed=[spawn("standard"), spawn("standard")]),
                dict(config="plugin", passed=True, routed=[spawn("lookup"), spawn("standard")]),
                dict(config="plugin", passed=True, routed=[]),
                dict(config="plugin", passed=True)]
        text = analyze._metric_text(cell, True)
        self.assertIn("standard 1/2 (2 of 5 runs; 3 left out", text)

    def test_the_page_shows_omitted_files_and_says_scope_is_not_measured(self):
        stats = {"lines": 40, "files_changed": 2, "files_added": 0, "files_removed": 0, "omitted": 1, "outside_scope": None}
        rows_ = [dict(config="plugin", passed=True, diff_stats=stats, quality_error=None),
                 dict(config="plugin", passed=True, diff_stats=stats, quality_error="TimeoutError: cap")]
        line = "\n".join(analyze._beyond(rows_))
        self.assertIn("2 changed files too big", line)
        self.assertIn("files outside the task's scope not measured", line)
        self.assertIn("1 of 2 runs have a quality error", line)


class AnchoredRules(unittest.TestCase):
    def test_file_rules_name_the_work_folder_by_absolute_path_in_both_spellings(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = Path(tmp) / "link"
            link.symlink_to(Path(tmp).resolve() / "real", target_is_directory=True)
            (Path(tmp) / "real").mkdir()
            work = link / "work"
            options = {"claude": ["claude"], "model": "m", "budget": 1, "scratch": str(link)}
            (link / "work").mkdir()
            cmd, _ = run.command("x", {"id": "d"}, options, {}, "workflow")
            tools = cmd[cmd.index("--allowedTools") + 1:]
            spelled, real = (run._rule_path(str(p)).lstrip("/") for p in (work.absolute(), work.resolve()))
            self.assertNotEqual(spelled, real)
            temp = [f"Read(//{str(p).lstrip('/')}/**)" for p in (link / f"claude-{os.getuid()}",
                                                                 Path(tmp).resolve() / "real" / f"claude-{os.getuid()}")
                    ] if hasattr(os, "getuid") else []
            self.assertEqual(tools, ["Bash", f"Edit(//{spelled}/**)", f"Edit(//{real}/**)", "Workflow",
                                     f"Read(//{spelled}/**)", f"Read(//{real}/**)", *temp])
            self.assertFalse([t for t in tools if "./" in t])


class Recorder(unittest.TestCase):
    task = {"id": "t", "class": "lookup"}
    config = {"id": "plugin", "plugin": True}
    options = {"model": "sonnet", "budget": 0.5, "claude_version": "2.1.330", "commit": "abc", "dirty": False}
    facts = {"started_at": "2026-11-23T00:00:00+00:00", "wall_ms": 7000, "exit_code": 0, "stderr": "",
             "grade": {"verdict": "pass", "reason": "solved", "check_hash": "0123456789abcdef"},
             "final_answer": {"reply": "DONE", "files": {}, "removed": [], "omitted": []},
             "router": None, "agent_types": {}, "kept": None}

    def row(self, result, **facts):
        return run.record(self.task, self.config, self.options, result, {**self.facts, **facts})

    def test_a_router_row_records_the_version_of_the_plugin_copy_it_loaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / ".claude-plugin").mkdir()
            (Path(tmp) / ".claude-plugin" / "plugin.json").write_bytes(b'{"name": "model-router", "version": "9.9.9"}')
            options = dict(self.options, plugin_dir=tmp, plugin_hash="ab12")
            self.assertEqual(run.record(self.task, self.config, options, {}, self.facts)["plugin_version"], "9.9.9")
            plain = run.record(self.task, {"id": "defaults", "plugin": False}, options, {}, self.facts)
            self.assertIsNone(plain["plugin_version"])
            for version in ('""', '["9.9.9"]', "9"):
                with self.subTest(version=version):
                    (Path(tmp) / ".claude-plugin" / "plugin.json").write_bytes(b'{"version": %s}' % version.encode())
                    self.assertIsNone(run.plugin_version(tmp))
        self.assertIsNone(self.row({})["plugin_version"])  # no copy to read, and the paid run's row is still written
        shipped = json.loads((run.PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))["version"]
        self.assertEqual(run.plugin_version(str(run.PLUGIN)), shipped)

    def test_a_row_records_which_credential_paid(self):
        init = {"type": "system", "subtype": "init", "apiKeySource": "ANTHROPIC_API_KEY"}
        self.assertEqual(self.row({}, init=init)["auth"], "ANTHROPIC_API_KEY")
        self.assertIsNone(self.row({}, init={})["auth"])  # the stream never began
        self.assertIsNone(self.row({})["auth"])

    def test_a_real_2_1_330_result_becomes_a_row(self):
        row = self.row(json.loads(FIXTURE.read_text(encoding="utf-8")))
        self.assertNotIn("subagents", row)  # subagent_stats is in no documented result type
        self.assertEqual(row["agents_started"], {})
        self.assertEqual((row["subtype"], row["is_error"], row["num_turns"], row["api_error_status"]),
                         ("success", False, 1, None))
        self.assertEqual((row["duration_ms"], row["duration_api_ms"], row["wall_ms"]), (1026, 5062, 7000))
        self.assertEqual(row["permission_denials"], [])
        self.assertEqual(row["models"], {"claude-haiku-5-5": {
            "inputTokens": 8, "outputTokens": 300, "cacheReadInputTokens": 51466, "cacheCreationInputTokens": 19374,
            "costUSD": 0.0037657349999999997, "costBasis": "list"}})
        self.assertEqual((row["total_cost_usd"], row["cost_known"], row["answer"]),
                         (0.0037657349999999997, True, "DONE"))
        self.assertEqual((row["passed"], row["grade"]), (True, self.facts["grade"]))
        self.assertEqual(row["final_answer"], self.facts["final_answer"])
        broken = self.row(json.loads(FIXTURE.read_text(encoding="utf-8")),
                          grade={"verdict": "broken", "reason": "NameError: x", "check_hash": "f" * 16})
        self.assertEqual((broken["passed"], broken["grade"]["verdict"]), (False, "broken"))

    def test_a_row_counts_the_whole_runs_cache_reads_writes_and_fresh_input(self):
        def tokens(result):
            row = self.row(result)
            return row["cache_read_tokens"], row["cache_write_tokens"], row["fresh_input_tokens"]
        self.assertEqual(tokens(json.loads(FIXTURE.read_text(encoding="utf-8"))), (51466, 19374, 8))
        both = {"modelUsage": {"claude-opus-5-5": {"inputTokens": 10, "cacheReadInputTokens": 100,
                                                   "cacheCreationInputTokens": 50},
                               "claude-haiku-5-5": {"inputTokens": 1, "cacheReadInputTokens": 7}}}
        self.assertEqual(tokens(both), (107, 50, 11))  # subagents' models are in modelUsage too
        self.assertEqual(tokens({}), (None, None, None))  # no result line: not known, not zero

    def test_a_zeroed_cost_on_an_error_counts_the_whole_budget(self):
        base = json.loads(FIXTURE.read_text(encoding="utf-8"))
        zeroed = self.row(dict(base, subtype="error_during_execution", is_error=True, total_cost_usd=0))
        self.assertEqual((zeroed["total_cost_usd"], zeroed["cost_known"]), (0.5, False))
        free = self.row(dict(base, subtype="success", total_cost_usd=0))
        self.assertEqual((free["total_cost_usd"], free["cost_known"]), (0, True))
        base.pop("total_cost_usd")
        self.assertEqual(self.row(base)["cost_known"], False)
        self.assertEqual(self.row(base)["total_cost_usd"], 0.5)

    def test_a_refused_run_that_reports_zero_cost_cost_nothing(self):
        base = json.loads(FIXTURE.read_text(encoding="utf-8"))
        limited = self.row(dict(base, subtype="error_during_execution", is_error=True, api_error_status=429,
                                total_cost_usd=0))
        self.assertEqual((limited["total_cost_usd"], limited["cost_known"]), (0, True))
        offline = self.row(dict(base, subtype="error_during_execution", is_error=True, total_cost_usd=0,
                                result="API Error: Can't reach the API server"), exit_code=1)
        self.assertEqual((offline["total_cost_usd"], offline["cost_known"]), (0, True))

    def test_what_the_router_kept_gives_a_row_for_each_call_and_the_redos(self):
        self.assertEqual(run.routed_calls(KEPT), [{"agent": "model-router:implementer", "level": "standard"},
                                                  {"agent": "model-router:verifier", "level": "complex"}])
        # A call the router gave no level, as one on a model outside its registry, still has its row.
        self.assertEqual(run.routed_calls({"agents": {"x": {"calls": 3, "changed": 0, "levels": {"lookup": 1}}}}),
                         [{"agent": "x", "level": "lookup"}, {"agent": "x", "level": None}, {"agent": "x", "level": None}])
        row = self.row({"total_cost_usd": 0.11}, router=KEPT, agent_types=AGENT_TYPES, transcript_spend=PRICED)
        self.assertEqual(row["agent_costs"], {"model-router:implementer": 0.07, "model-router:verifier": 0.01, "main": 0.03})
        self.assertEqual((len(row["routed"]), row["redos"], row["router_told"]), (2, 1, ["table", "work"]))
        row = self.row({}, router=None)
        self.assertEqual([row[k] for k in ("agent_costs", "routed", "redos", "router_told")], [None] * 4)

    def test_a_run_whose_router_kept_nothing_gives_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"CLAUDE_CONFIG_DIR": tmp, "CLAUDE_CODE_PROJECT_DIR_NAME": "run"}
            self.assertIsNone(run.router_kept(env))
            store = Path(tmp) / "plugins" / "store" / "model-router_inline-1.json"
            store.parent.mkdir(parents=True)
            store.write_text(json.dumps({"usage:2026-12-23": {"agents": KEPT["agents"], "redos": {"lookup": 1}}}), encoding="utf-8")
            self.assertEqual(run.router_kept(env), {**KEPT, "told": []})

    def test_the_schedule_is_shuffled_by_its_seed_and_numbers_runs(self):
        tasks, configs = [{"id": "t"}, {"id": "u"}], [{"id": "a"}, {"id": "b"}, {"id": "c"}]

        def order(seed):
            return [(i, t["id"], c["id"]) for i, t, c in run.schedule(tasks, configs, 2, 1, seed)]
        self.assertEqual(order(3), order(3))
        self.assertNotEqual(order(3), order(4))
        self.assertEqual(sorted(order(3)), sorted((i, t, c) for i in (1, 2) for t in "tu" for c in "abc"))

    def test_a_claude_prefix_passes_through_whole(self):
        options = {"claude": ["C:/Program Files/Python313/python.exe", "stub.py"], "model": "sonnet", "budget": 0.5}
        cmd, _ = run.command("x", {"id": "d", "env": {}}, options, {})
        self.assertEqual(cmd[:3], ["C:/Program Files/Python313/python.exe", "stub.py", "-p"])


VERSIONED_STUB = '''import json, os, shutil, sys
from pathlib import Path
if "--version" in sys.argv:
    print("<v>.0.0 (stub)"); sys.exit(0)
link = Path(shutil.which("claude"))
if os.readlink(link).endswith("claude-1"):
    link.with_name("next").symlink_to(Path(os.readlink(link)).with_name("claude-2"))
    os.replace(link.with_name("next"), link)
Path("ANSWER.json").write_text('{"file": "app/settings.py", "function": "read_retry_limit"}')
print(json.dumps({"type": "result", "result": "read_retry_limit in app/settings.py (v<v>)", "total_cost_usd": 0.01,
                  "modelUsage": {}}))
'''


# Starts a background job that holds none of its pipes, as a session's shell can, then hangs, stops at the budget cap
# or finishes.
ORPHAN_STUB = '''#!/usr/bin/env python3
import json, os, subprocess, sys, time
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
if os.environ.get("STUB_CWD"):
    with open(os.environ["STUB_CWD"], "w") as fh:
        fh.write(os.getcwd())
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
with open(os.environ["STUB_CHILD"], "w") as fh:
    fh.write(str(child.pid))
how = os.environ.get("STUB_HOW", "hang")
if how == "hang":
    time.sleep(60)
capped = how == "cap"
print(json.dumps({"type": "result", "subtype": "error_max_budget_usd" if capped else "success", "is_error": capped,
                  "result": "", "total_cost_usd": 0.5 if capped else 0.01, "modelUsage": {}}))
sys.exit(1 if capped else 0)
'''

# Leaves a background job that ignores SIGTERM, then finishes at once once the job is ready.
IGNORING_JOB_STUB = '''#!/usr/bin/env python3
import json, os, subprocess, sys, time
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
job = ("import os, signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); "
       "open(os.environ['STUB_CHILD'], 'w').write(str(os.getpid())); time.sleep(60)")
subprocess.Popen([sys.executable, "-c", job], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
while not (os.path.exists(os.environ["STUB_CHILD"]) and open(os.environ["STUB_CHILD"]).read()):
    time.sleep(0.02)
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "", "total_cost_usd": 0.01,
                  "modelUsage": {}}))
'''


# A session that logs in with a login token (apiKeySource `none`), then answers.
LOGIN_STUB = '''#!/usr/bin/env python3
import json, sys
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
print(json.dumps({"type": "system", "subtype": "init", "apiKeySource": "none", "plugins": []}))
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "api_error_status": None, "total_cost_usd": 0.01,
                  "result": "read_retry_limit in app/settings.py", "modelUsage": {}}))
'''


def ended(pid: int, seconds: float) -> bool:
    """Whether process `pid` ends within `seconds`, else it is killed; on Windows os.kill would end it, so tasklist looks."""
    deadline = time.monotonic() + seconds
    while True:
        if os.name == "nt":
            alive = f" {pid} " in subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True,
                                                 text=True).stdout
        else:
            try:
                os.kill(pid, 0)
                alive = True
            except ProcessLookupError:
                alive = False
        if not alive:
            return True
        if time.monotonic() > deadline:
            if os.name == "nt":
                subprocess.run(["taskkill", "/F", "/PID", str(pid)], capture_output=True)
            else:
                os.kill(pid, signal.SIGKILL)
            return False
        time.sleep(0.05)


HANGING_STUB = '''#!/usr/bin/env python3
import sys, time
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
print('{"result": "half an ans', flush=True)
time.sleep(30)
'''

# Leaves a passing FINDING.json, then hangs, stops at the budget cap as Claude Code does, or finishes.
STOPPED_STUB = '''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
Path("FINDING.json").write_text(json.dumps({"file": "db/users.py", "line": 6}))
how = os.environ["STUB_HOW"]
if how == "hang":
    time.sleep(30)
capped = how == "cap"
print(json.dumps({"type": "result", "subtype": "error_max_budget_usd" if capped else "success", "is_error": capped,
                  "result": "", "total_cost_usd": 0.5 if capped else 0.1, "modelUsage": {}}))
sys.exit(1 if capped else 0)
'''


class Runner(unittest.TestCase):
    def test_each_run_starts_clean_and_only_the_configuration_differs(self):
        base = {"PATH": "/bin", "CLAUDE_CODE_SUBAGENT_MODEL": "opus", "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1",
                "CLAUDE_CODE_EFFORT_LEVEL": "max", "CLAUDE_CODE_SUBAGENT_EFFORT": "low", "CLAUDECODE": "1",
                "CLAUDE_CODE_SESSION_ID": "parent", "CLAUDE_CODE_MESSAGING_SOCKET": "/tmp/s.sock",
                "CLAUDE_PLUGIN_ROOT": "/elsewhere", "CLAUDE_CODE_USE_BEDROCK": "1"}
        configs = {c["id"]: c for c in run.load_configs()}
        options = {"model": "sonnet", "budget": 0.5, "claude": ["claude"], "plugin_dir": "/p/model-router"}
        cmd, env = run.command("do it", configs["haiku-high"], options, base)
        self.assertEqual((env["CLAUDE_CODE_SUBAGENT_MODEL"], env["CLAUDE_CODE_SUBAGENT_MODEL_FORCE"],
                          env["CLAUDE_CODE_SUBAGENT_EFFORT"]), ("haiku", "1", "high"))
        for name in ("CLAUDE_CODE_EFFORT_LEVEL", "CLAUDECODE", "CLAUDE_CODE_SESSION_ID",
                     "CLAUDE_CODE_MESSAGING_SOCKET", "CLAUDE_PLUGIN_ROOT"):
            self.assertNotIn(name, env)
        self.assertEqual((env["PATH"], env["CLAUDE_CODE_USE_BEDROCK"]), ("/bin", "1"))
        self.assertEqual((env["CLAUDE_CODE_DISABLE_CLAUDE_MDS"], env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"]), ("1", "1"))
        self.assertNotIn("--plugin-dir", cmd)
        self.assertEqual(cmd[cmd.index("--max-budget-usd") + 1], "0.5")
        self.assertEqual(cmd[cmd.index("--model") + 1], "sonnet")
        self.assertEqual(cmd[cmd.index("--setting-sources") + 1], "project")

        for config in ("plugin", "defaults"):
            cmd, env = run.command("do it", configs[config], options, base)
            self.assertEqual("--plugin-dir" in cmd, config == "plugin")
            self.assertNotIn("CLAUDE_CODE_SUBAGENT_MODEL", env)
            self.assertNotIn("CLAUDE_CODE_SUBAGENT_MODEL_FORCE", env)
        self.assertEqual(cmd[1:3], ["-p", "do it"])

    def test_a_shell_s_model_pins_betas_headers_and_endpoint_do_not_reach_a_run(self):
        steering = {"ANTHROPIC_MODEL": "opus", "ANTHROPIC_DEFAULT_HAIKU_MODEL": "h", "ANTHROPIC_DEFAULT_SONNET_MODEL": "s",
                    "ANTHROPIC_DEFAULT_OPUS_MODEL": "o", "ANTHROPIC_SMALL_FAST_MODEL": "f", "ANTHROPIC_BETAS": "b",
                    "ANTHROPIC_CUSTOM_HEADERS": "x: y", "ANTHROPIC_CUSTOM_MODEL_OPTION": "m",
                    "ANTHROPIC_CUSTOM_MODEL_OPTION_NAME": "n", "DISABLE_PROMPT_CACHING": "1",
                    "DISABLE_PROMPT_CACHING_HAIKU": "1", "MAX_THINKING_TOKENS": "1024"}
        config = {"id": "defaults", "env": {}}
        options = {"model": "sonnet", "budget": 0.5, "claude": ["claude"]}
        # A gateway's base URL stays, so its token goes only to it.
        shell = {"PATH": "/bin", "ANTHROPIC_API_KEY": "k", "ANTHROPIC_BASE_URL": "http://gateway", **steering}
        for switches in ({}, {"CLAUDE_CODE_USE_BEDROCK": "0"}, {"CLAUDE_CODE_USE_VERTEX": "false"},
                         {"CLAUDE_CODE_USE_POWERSHELL_TOOL": "1"}):
            _, env = run.command("do it", config, options, {**shell, **switches})
            self.assertEqual(sorted(set(steering) & set(env)), [], switches)
            self.assertEqual((env["PATH"], env["ANTHROPIC_API_KEY"], env["ANTHROPIC_BASE_URL"]),
                             ("/bin", "k", "http://gateway"))
        # A provider takes its model IDs from the pins, so a provider switch keeps them.
        for switch in ({"CLAUDE_CODE_USE_BEDROCK": "1"}, {"CLAUDE_CODE_USE_MANTLE": "True"},
                       {"CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD": " yes "}):
            _, env = run.command("do it", config, options, {**switch, **steering})
            self.assertEqual(sorted(steering), sorted(set(steering) & set(env)), switch)

    def test_a_shell_s_eval_variables_do_not_reach_a_run_but_a_configuration_s_own_do(self):
        options = {"model": "sonnet", "budget": 0.5, "claude": ["claude"], "plugin_dir": "/p/model-router",
                   "frozen": shipped_copies("/p/model-router")}
        shell = {"PATH": "/bin", "EVAL_SOMETHING": "off", "eval_other": "x"}
        for config in run.load_configs():
            _, env = run.command("do it", config, options, shell)
            self.assertEqual(sorted(k for k in env if k.upper().startswith("EVAL_")), [], config["id"])
        config = {"id": "pinned", "env": {"EVAL_SOMETHING": "strict"}}
        _, env = run.command("do it", config, options, shell)
        self.assertEqual(sorted(k for k in env if k.upper().startswith("EVAL_")), ["EVAL_SOMETHING"])
        self.assertEqual(env["EVAL_SOMETHING"], "strict")

    def test_token_auth_and_test_pipes_still_work(self):
        configs = {c["id"]: c for c in run.load_configs()}
        options = {"model": "sonnet", "budget": 0.5, "claude": ["claude"], "plugin_dir": "/p/model-router"}
        cmd, env = run.command("do it", configs["plugin"], options, {"CLAUDE_CODE_OAUTH_TOKEN": "t",
                                                                     "CLAUDE_CODE_OAUTH_TOKEN_FILE_DESCRIPTOR": "3"})
        self.assertEqual(env, {"CLAUDE_CODE_OAUTH_TOKEN": "t", **run.ISOLATION})
        tools = cmd[cmd.index("--allowedTools") + 1:]
        self.assertIn("Bash", tools)
        self.assertFalse([t for t in tools if t.startswith("Bash(")])

    def test_a_task_or_configuration_list_that_matches_nothing_is_an_error_naming_it(self):
        for flag, ids in (("--tasks", ["no-such-task"]), ("--configs", ["defualts", "plugn"])):
            with self.subTest(flag=flag), tempfile.TemporaryDirectory() as tmp:
                with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as caught, \
                        unittest.mock.patch.dict("os.environ", AUTH):
                    run.main([flag, *ids, "--max-total", "3", "--claude", *stub(tmp, LIMIT_STUB),
                              "--out", str(Path(tmp) / "out.jsonl")])
                self.assertEqual(caught.exception.code, 2)
                self.assertIn(", ".join(ids), err.getvalue())

    def test_the_runner_stops_before_a_run_could_pass_the_total_cap(self):
        self.assertTrue(run.can_start(spent=2.0, budget=0.5, max_total=3.0))
        self.assertFalse(run.can_start(spent=2.3, budget=0.5, max_total=3.0))

    def test_a_total_cap_below_twice_the_run_cap_is_refused_before_any_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.jsonl"
            with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as caught, \
                    unittest.mock.patch.dict("os.environ", AUTH):
                run.main(["--tasks", "lookup-retry-limit", "--configs", "defaults", "--budget", "2", "--max-total", "3.5",
                          "--claude", *stub(tmp, LIMIT_STUB), "--out", str(out)])
            self.assertEqual(caught.exception.code, 2)
            self.assertIn("--max-total 3.5 is below twice --budget 2, so no run can start; use --max-total 4 or more",
                          err.getvalue())
            self.assertFalse(out.exists())

    def start(self, tmp: str, *extra: str) -> tuple[int, str, Path, Path]:
        """`run.main` for lookup-retry-limit under `defaults` with a stub that answers; the stub's call count is a file."""
        out, calls = Path(tmp) / "out.jsonl", Path(tmp) / "calls"
        with contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()), \
                unittest.mock.patch.dict("os.environ", {**AUTH, "STUB_CALLS": str(calls), "STUB_LIMITED": "0"}):
            try:
                code = run.main(["--tasks", "lookup-retry-limit", "--configs", "defaults", "--max-total", "3", "--no-warm",
                                 "--claude", *stub(tmp, LIMIT_STUB), "--out", str(out), *extra])
            except SystemExit as stopped:
                code = stopped.code
        return code, err.getvalue(), out, calls

    def test_a_command_that_would_start_more_runs_than_max_runs_is_refused_before_any_run(self):
        # 2 tasks x 2 configurations x 13 runs is 52, over the default of 49.
        with tempfile.TemporaryDirectory() as tmp:
            code, err, out, calls = self.start(tmp, "--tasks", "lookup-retry-limit", "bugfix-pagination", "--configs",
                                               "defaults", "plugin", "--runs", "13")
            self.assertEqual(code, 2)
            self.assertIn("52 runs and --max-runs is 49", err)
            self.assertFalse(out.exists())
            self.assertFalse(calls.exists())

    def test_max_runs_counts_the_runs_left_so_a_stopped_round_can_go_on(self):
        defaults = next(c for c in run.load_configs() if c["id"] == "defaults")
        revision = next(t["revision"] for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
        done = {"schema": run.ROW_SCHEMA, "task": "lookup-retry-limit", "task_revision": revision, "config": "defaults",
                "run": 0, "claude_version": "9.9.9 (stub)", "grade": {"verdict": "pass"}, "total_cost_usd": 0.01,
                "auth": "ANTHROPIC_API_KEY", "prompt_shape": "coordinate", **run.arm_settings(defaults, "sonnet", 900, 0.5)}
        with tempfile.TemporaryDirectory() as tmp:
            code, err, out, calls = self.start(tmp, "--runs", "3", "--max-runs", "2")
            self.assertEqual((code, calls.exists()), (2, False))
            self.assertIn("3 runs and --max-runs is 2", err)
            out.write_text(json.dumps(done) + "\n", encoding="utf-8")
            code, err, out, calls = self.start(tmp, "--runs", "3", "--max-runs", "2")
            self.assertEqual(code, 0, err)
            self.assertEqual(len(out.read_text(encoding="utf-8").splitlines()), 3)
            self.assertEqual(calls.read_text(encoding="utf-8"), "2")

    def test_a_max_runs_below_one_is_refused(self):
        for value in ("0", "-1", "word"):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as tmp:
                code, err, out, calls = self.start(tmp, "--max-runs", value)
                self.assertEqual(code, 2)
                self.assertIn(f"must be a whole number above zero, not {value!r}", err)
                self.assertFalse(out.exists())

    def test_a_run_count_timeout_or_first_run_out_of_range_is_refused_before_any_run(self):
        for flag, value, rule in (("--runs", "0", "above zero"), ("--runs", "-1", "above zero"),
                                  ("--timeout", "0", "above zero"), ("--timeout", "-5", "above zero"),
                                  ("--first-run", "-1", "from zero"), ("--first-run", "word", "from zero")):
            with self.subTest(flag=flag, value=value), tempfile.TemporaryDirectory() as tmp:
                code, err, out, calls = self.start(tmp, flag, value)
                self.assertEqual(code, 2)
                self.assertIn(f"{flag}: must be a whole number {rule}, not {value!r}", err)
                self.assertFalse(out.exists())
                self.assertFalse(calls.exists())

    def test_a_budget_or_total_cap_that_is_not_a_finite_number_above_zero_is_refused_before_any_run(self):
        for flag, value in (("--budget", "nan"), ("--budget", "inf"), ("--budget", "0"), ("--budget", "-1"),
                            ("--budget", "word"), ("--max-total", "nan"), ("--max-total", "inf"),
                            ("--max-total", "0"), ("--max-total", "-1"), ("--max-total", "word")):
            with self.subTest(flag=flag, value=value), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "out.jsonl"
                args = {"--budget": "0.5", "--max-total": "3", flag: value}
                with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as caught, \
                        unittest.mock.patch.dict("os.environ", AUTH):
                    run.main(["--tasks", "lookup-retry-limit", "--configs", "defaults",
                              *(item for pair in args.items() for item in pair),
                              "--claude", *stub(tmp, LIMIT_STUB), "--out", str(out)])
                self.assertEqual(caught.exception.code, 2)
                self.assertIn(f"argument {flag}: must be a finite number above zero, not {value!r}", err.getvalue())
                self.assertFalse(out.exists())

    def test_a_resumed_run_paid_with_another_credential_goes_to_a_side_file(self):
        defaults = next(c for c in run.load_configs() if c["id"] == "defaults")
        revision = next(t["revision"] for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
        # The settings a run of this arm gets with the defaults --model, --timeout and --budget, so the file matches.
        base = {"schema": run.ROW_SCHEMA, "task": "lookup-retry-limit", "task_revision": revision, "config": "defaults", "run": 0,
                "claude_version": "9.9.9 (stub)", "grade": {"verdict": "pass"}, "total_cost_usd": 0.01,
                "prompt_shape": "coordinate", **run.arm_settings(defaults, "sonnet", 900, 0.5)}
        for name, paid, code in (("another credential", {"auth": "ANTHROPIC_API_KEY"}, 2), ("no auth recorded", {}, 0)):
            with self.subTest(name), tempfile.TemporaryDirectory() as tmp:
                out = Path(tmp) / "out.jsonl"
                side = Path(tmp) / "out.jsonl.other-credential"
                self.assertFalse(side.name.endswith(".jsonl"))  # the page reads results/*.jsonl
                out.write_text(json.dumps({**base, **paid}) + "\n", encoding="utf-8")
                before = out.read_text(encoding="utf-8")
                with contextlib.redirect_stderr(io.StringIO()) as err, contextlib.redirect_stdout(io.StringIO()), \
                        unittest.mock.patch.dict("os.environ", AUTH):
                    got = run.main(["--tasks", "lookup-retry-limit", "--configs", "defaults", "--first-run", "1",
                                    "--max-total", "3", "--no-warm", "--claude", *stub(tmp, LOGIN_STUB), "--out", str(out)])
                self.assertEqual(got, code)
                if code:
                    self.assertEqual(out.read_text(encoding="utf-8"), before)
                    [moved] = [json.loads(line) for line in side.read_text(encoding="utf-8").splitlines()]
                    self.assertEqual((moved["auth"], moved["config"]), ("none", "defaults"))
                    self.assertIn("`ANTHROPIC_API_KEY`", err.getvalue())
                    self.assertIn("`none`", err.getvalue())
                    self.assertIn(str(side), err.getvalue())
                    self.assertIn("pick a new --out", err.getvalue())
                else:
                    self.assertEqual(len(out.read_text(encoding="utf-8").splitlines()), 2)
                    self.assertFalse(side.exists())

    def test_a_run_that_times_out_is_a_failed_row_charged_the_whole_budget(self):
        with tempfile.TemporaryDirectory() as tmp:
            claude = stub(tmp, HANGING_STUB)
            task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
            options = run_options(claude, timeout=1)
            row = run.run_one(task, next(c for c in run.load_configs() if c["id"] == "defaults"), options)
        self.assertEqual((row["exit_code"], row["passed"], row["cost_known"], row["total_cost_usd"], row["answer"]),
                         (None, False, False, 0.5, ""))
        self.assertGreaterEqual(row["wall_ms"], 1000)


    def test_a_run_the_harness_stopped_is_not_solved_whatever_its_files_hold(self):
        task = next(t for t in run.load_tasks() if t["id"] == "security-sql-injection")
        defaults = next(c for c in run.load_configs() if c["id"] == "defaults")
        for how, stopped in (("hang", "timeout"), ("cap", "budget"), ("finish", None)):
            with self.subTest(how=how), tempfile.TemporaryDirectory() as tmp:
                options = run_options(stub(tmp, STOPPED_STUB), timeout=2 * SLOWDOWN)
                with unittest.mock.patch.dict("os.environ", {"STUB_HOW": how}):
                    row = run.run_one(task, defaults, options)
                self.assertEqual((row["stopped_by"], row["passed"]), (stopped, stopped is None), row["grade"])
                self.assertIn("FINDING.json", row["final_answer"]["files"])  # the files would have passed
                if stopped:
                    self.assertIn(f"the harness stopped the run ({stopped})", row["grade"]["reason"])


    def test_a_run_leaves_no_process_behind_however_it_ends(self):
        task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
        defaults = next(c for c in run.load_configs() if c["id"] == "defaults")
        real = subprocess.Popen.communicate

        def written(path: Path, seconds: float = 30) -> bool:
            deadline = time.monotonic() + seconds * SLOWDOWN
            while not (path.is_file() and path.read_text()) and time.monotonic() < deadline:
                time.sleep(0.05)
            return path.is_file() and bool(path.read_text())

        def interrupted(proc, *args, **kwargs):
            """Ctrl-C once the stub has started its child."""
            if "--output-format" not in proc.args:
                return real(proc, *args, **kwargs)
            written(child)
            raise KeyboardInterrupt

        for how, stub_how in (("timeout", "hang"), ("interrupt", "hang"), ("budget", "cap"), ("exit", "done")):
            with self.subTest(how=how), tempfile.TemporaryDirectory() as tmp:
                if os.name == "nt" and how in ("budget", "exit"):
                    self.skipTest("taskkill finds a process by its parent, which is gone once claude has exited")
                child = Path(tmp) / "child.pid"
                options = run_options(stub(tmp, ORPHAN_STUB), timeout=(3 if how == "timeout" else 60) * SLOWDOWN)
                with unittest.mock.patch.dict("os.environ", {"STUB_CHILD": str(child), "STUB_HOW": stub_how}), \
                        (unittest.mock.patch.object(subprocess.Popen, "communicate", interrupted) if how == "interrupt"
                         else contextlib.nullcontext()), \
                        (self.assertRaises(KeyboardInterrupt) if how == "interrupt" else contextlib.nullcontext()):
                    row = run.run_one(task, defaults, options)
                self.assertTrue(written(child))
                if how != "interrupt":
                    self.assertEqual(row["stopped_by"], {"exit": None}.get(how, how))
                pid = int(child.read_text())
                self.assertTrue(ended(pid, 10 * SLOWDOWN), f"the run's child {pid} outlived the run")

    @unittest.skipIf(os.name == "nt", "taskkill ends the tree at once, with no grace")
    def test_a_process_that_ignores_sigterm_is_killed_after_the_grace(self):
        code = "import signal, time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready', flush=True); time.sleep(60)"
        proc = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, start_new_session=True)
        self.addCleanup(proc.stdout.close)
        proc.stdout.readline()
        start = time.monotonic()
        with unittest.mock.patch.object(run, "GRACE", 0.5):
            run.end_session(proc)
        self.assertEqual(proc.wait(timeout=10 * SLOWDOWN), -signal.SIGKILL)
        self.assertGreaterEqual(time.monotonic() - start, 0.5)

    @unittest.skipIf(os.name == "nt", "taskkill ends the tree at once, with no grace")
    def test_the_wall_time_stops_when_the_session_exits_not_when_its_job_is_killed(self):
        task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
        defaults = next(c for c in run.load_configs() if c["id"] == "defaults")
        with tempfile.TemporaryDirectory() as tmp:
            child = Path(tmp) / "child.pid"
            options = run_options(stub(tmp, IGNORING_JOB_STUB), timeout=60 * SLOWDOWN)
            with unittest.mock.patch.dict("os.environ", {"STUB_CHILD": str(child)}):
                row = run.run_one(task, defaults, options)
            self.assertTrue(ended(int(child.read_text()), 10 * SLOWDOWN))
        # The job's SIGKILL comes GRACE seconds after the session exits, which the wall time must not count.
        self.assertLess(row["wall_ms"], 2000 * SLOWDOWN)

    # The group signals below are patched, so no real process is signalled.
    @unittest.skipIf(os.name == "nt", "the POSIX process group signals")
    def test_an_empty_group_is_checked_and_not_killed(self):
        sent = []

        def killpg(pgid, sig):
            sent.append(sig)
            if sig == 0:
                raise ProcessLookupError(3, "no such process group")

        with unittest.mock.patch.object(run.os, "killpg", killpg):
            run.end_session(unittest.mock.Mock(pid=4242))
        self.assertEqual(sent, [signal.SIGTERM, 0])

    @unittest.skipIf(os.name == "nt", "the POSIX process group signals")
    def test_a_group_that_may_not_be_signalled_is_left_alone(self):
        sent = []

        def killpg(pgid, sig):
            sent.append(sig)
            if sig == 0:
                raise PermissionError(1, "operation not permitted")

        with unittest.mock.patch.object(run.os, "killpg", killpg):
            run.end_session(unittest.mock.Mock(pid=4242))
        self.assertEqual(sent, [signal.SIGTERM, 0])

    @unittest.skipIf(os.name == "nt", "the POSIX process group signals")
    def test_the_group_is_checked_and_then_killed_with_no_pause_between(self):
        events = []

        with unittest.mock.patch.object(run.os, "killpg", lambda pgid, sig: events.append(sig)), \
                unittest.mock.patch.object(run.time, "sleep", lambda seconds: events.append("sleep")), \
                unittest.mock.patch.object(run, "GRACE", 0.05):
            run.end_session(unittest.mock.Mock(pid=4242))
        self.assertEqual(events[-2:], [0, signal.SIGKILL])

    @unittest.skipIf(os.name == "nt", "the POSIX process group signals")
    def test_an_interrupt_while_waiting_kills_only_a_group_that_is_still_there(self):
        for name, check_error, sent_after_term in (
                ("still there", None, [0, signal.SIGKILL]),
                ("gone", ProcessLookupError(3, "no such process group"), [0]),
                ("may not be signalled", PermissionError(1, "operation not permitted"), [0])):
            with self.subTest(name):
                sent = []

                def killpg(pgid, sig):
                    sent.append(sig)
                    if sig == 0 and check_error is not None:
                        raise check_error

                def interrupted(seconds):
                    raise KeyboardInterrupt

                with unittest.mock.patch.object(run.os, "killpg", killpg), \
                        unittest.mock.patch.object(run.time, "sleep", interrupted):
                    with self.assertRaises(KeyboardInterrupt):
                        run.end_session(unittest.mock.Mock(pid=4242))
                self.assertEqual(sent, [signal.SIGTERM, *sent_after_term])


    @unittest.skipIf(sys.platform == "win32", "needs a symlink and a shebang")
    def test_an_update_during_a_round_never_reaches_a_later_run(self):
        # The installer moves the claude symlink on PATH to each new version; the first run here does that.
        with tempfile.TemporaryDirectory() as tmp:
            bin_, out = Path(tmp) / "bin", Path(tmp) / "out.jsonl"
            bin_.mkdir()
            for version in ("1", "2"):
                path = Path(tmp) / f"claude-{version}"
                path.write_text(f"#!{sys.executable}\n" + VERSIONED_STUB.replace("<v>", version), encoding="utf-8")
                path.chmod(0o755)
            (bin_ / "claude").symlink_to(Path(tmp) / "claude-1")
            env = {**AUTH, "PATH": f"{bin_}{os.pathsep}{os.environ['PATH']}"}
            with unittest.mock.patch.dict("os.environ", env), contextlib.redirect_stdout(io.StringIO()), \
                    contextlib.redirect_stderr(io.StringIO()):
                code = run.main(["--tasks", "lookup-retry-limit", "--configs", "defaults", "--runs", "2",
                                 "--max-total", "3", "--no-warm", "--claude", "claude", "--out", str(out)])
            rows = [json.loads(line) for line in out.read_text().splitlines()]
            self.assertEqual(os.readlink(bin_ / "claude"), str(Path(tmp) / "claude-2"))
        self.assertEqual(code, 0)
        self.assertEqual([(r["claude_version"], r["answer"][-4:]) for r in rows], [("1.0.0 (stub)", "(v1)")] * 2)

    @unittest.skipUnless(hasattr(signal, "SIGTERM"), "no SIGTERM")
    def test_a_runner_called_in_process_gives_back_the_sigterm_handler_it_found(self):
        before = signal.getsignal(signal.SIGTERM)
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stderr(io.StringIO()), \
                self.assertRaises(SystemExit):
            run.main(["--tasks", "no-such-task", "--max-total", "3", "--out", str(Path(tmp) / "o.jsonl")])
        self.assertIs(signal.getsignal(signal.SIGTERM), before)

    @unittest.skipIf(sys.platform == "win32", "Windows ends a process without running its signal handlers")
    def test_a_runner_sent_sigterm_leaves_no_child_no_scratch_and_writes_the_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            child, cwd, out, temp = (Path(tmp) / n for n in ("child.pid", "cwd.txt", "out.jsonl", "temp"))
            temp.mkdir()
            env = {**os.environ, **AUTH, "STUB_CHILD": str(child), "STUB_CWD": str(cwd), "TMPDIR": str(temp)}
            runner = subprocess.Popen([sys.executable, str(run.BENCH / "run.py"), "--tasks", "lookup-retry-limit",
                                       "--configs", "defaults", "--max-total", "3", "--no-warm", "--claude", *stub(tmp, ORPHAN_STUB),
                                       "--out", str(out)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            deadline = time.monotonic() + 30 * SLOWDOWN
            while time.monotonic() < deadline:
                if child.is_file() and child.read_text():
                    break
                time.sleep(0.05)
            runner.send_signal(signal.SIGTERM)
            _, err = runner.communicate(timeout=60 * SLOWDOWN)
            self.assertEqual(runner.returncode, 143, err)
            self.assertNotIn("Traceback", err)
            pid = int(child.read_text())
            self.assertTrue(ended(pid, 10 * SLOWDOWN), f"the run's child {pid} outlived the runner")
            self.assertFalse(Path(cwd.read_text()).parent.exists())  # the run's scratch folder
            self.assertEqual(list(temp.iterdir()), [])  # the frozen plugin copy
            [row] = [json.loads(line) for line in out.read_text().splitlines()]
            self.assertEqual((row["grade"]["verdict"], row["stopped_by"]), ("stopped", "signal"))
            self.assertIn("on record with `stopped_by` `signal`", err)

    @unittest.skipIf(sys.platform == "win32", "Windows ends a process without running its signal handlers")
    def test_a_runner_sent_sigterm_in_a_warm_up_names_no_run_on_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            child, out = Path(tmp) / "child.pid", Path(tmp) / "out.jsonl"
            env = {**os.environ, **AUTH, "STUB_CHILD": str(child)}
            runner = subprocess.Popen([sys.executable, str(run.BENCH / "run.py"), "--tasks", "lookup-retry-limit",
                                       "--configs", "defaults", "--max-total", "3", "--claude", *stub(tmp, ORPHAN_STUB),
                                       "--out", str(out)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            deadline = time.monotonic() + 30 * SLOWDOWN
            while time.monotonic() < deadline:
                if child.is_file() and child.read_text():
                    break
                time.sleep(0.05)
            runner.send_signal(signal.SIGTERM)
            _, err = runner.communicate(timeout=60 * SLOWDOWN)
            self.assertEqual(runner.returncode, 143, err)
            self.assertFalse(out.exists())
            self.assertIn("stopped: SIGTERM", err)
            self.assertNotIn("stopped_by", err)


class RoundArms(unittest.TestCase):
    """The keys a round's arms set on a configuration: effort, model, prompt, patch, and a file of extra arms."""
    options = {"model": "claude-opus-5-5", "budget": 0.5, "claude": ["claude"], "plugin_dir": "/p/model-router"}
    task = {"id": "t", "class": "lookup", "brief": "Do x."}
    OLD, NEW = "Version 2.0, January 2004", "Version 2.0, patched"  # once in the plugin's LICENSE

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def arms(self, *arms):
        path = self.dir / "arms.json"
        path.write_text(json.dumps(list(arms)), encoding="utf-8")
        return path

    def main(self, arms, configs, *argv, out="out.jsonl", source=None):
        seen = self.dir / "seen.json"
        loaded = json.dumps([{"name": "model-router", "path": "/p"}])
        env = {"STUB_SEEN": str(seen), "STUB_PLUGINS": loaded, **AUTH}
        temp = self.dir / "temp"
        temp.mkdir(exist_ok=True)
        with unittest.mock.patch.dict("os.environ", env), unittest.mock.patch.object(tempfile, "tempdir", str(temp)), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                code = run.main(["--tasks", "lookup-retry-limit", "--max-total", "9", "--claude", *stub(self.dir, source or STREAM_STUB),
                                 "--out", str(self.dir / out), "--extra-configs", str(arms),
                                 "--configs", *configs, *argv])
            except SystemExit as exc:
                code = exc.code
        path = self.dir / out
        rows = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
        return code, rows, err.getvalue(), seen.exists(), list(temp.iterdir())

    def test_a_configurations_effort_is_sent_as_the_session_effort_and_recorded(self):
        for effort in run.EFFORTS:
            cmd, env = run.command("x", {"id": "e", "plugin": True, "effort": effort}, self.options, {})
            self.assertEqual(cmd[cmd.index("--effort") + 1], effort)
            self.assertLess(cmd.index("--effort"), cmd.index("--allowedTools"))
            self.assertNotIn("CLAUDE_CODE_EFFORT_LEVEL", env)  # that variable would fix every subagent's effort too
        options = dict(self.options, frozen=shipped_copies("/p"))
        for config in run.load_configs():
            self.assertNotIn("--effort", run.command("x", config, options, {})[0], config["id"])
        result = json.loads(FIXTURE.read_text(encoding="utf-8"))
        facts = dict(Recorder.facts)
        row = run.record(Recorder.task, {"id": "e", "effort": "max"}, Recorder.options, result, facts)
        self.assertEqual(row["session_effort"], "max")
        self.assertIsNone(run.record(Recorder.task, Recorder.config, Recorder.options, result, facts)["session_effort"])

    def test_a_configurations_model_replaces_the_rounds_model_for_that_arm_and_its_row(self):
        for config, want in (({"id": "a", "model": "claude-sonnet-5-5"}, "claude-sonnet-5-5"), ({"id": "b"}, "claude-opus-5-5")):
            cmd, _ = run.command("x", config, self.options, {})
            self.assertEqual(cmd[cmd.index("--model") + 1], want)
            row = run.record(Recorder.task, config, dict(Recorder.options, model="claude-opus-5-5"),
                             json.loads(FIXTURE.read_text(encoding="utf-8")), Recorder.facts)
            self.assertEqual(row["main_model"], want)

    def test_a_plain_prompt_is_the_brief_alone_whatever_shape_the_task_has(self):
        plain = {"id": "p", "prompt": "plain"}
        for shape in (None, *run.SHAPES):
            task = dict(self.task, **({"shape": shape} if shape else {}))
            self.assertEqual(run.prompt(task, plain), "Do x.")
            self.assertEqual(run.prompt(task, {"id": "d"}), run.prompt(task))
        self.assertIn("You coordinate the task below", run.prompt(self.task, {"id": "d"}))
        result = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(run.record(Recorder.task, plain, Recorder.options, result, Recorder.facts)["prompt"], "plain")
        self.assertEqual(run.record(Recorder.task, {"id": "d"}, Recorder.options, result, Recorder.facts)["prompt"], "delegate")

    def test_a_run_sends_its_configurations_prompt(self):
        task = next(t for t in run.load_tasks() if t["id"] == "fanout-three-lookups")
        for config, want in (({"id": "p", "prompt": "plain"}, task["brief"]), ({"id": "d"}, run.prompt(task))):
            with self.subTest(config=config["id"]), tempfile.TemporaryDirectory() as tmp:
                seen = Path(tmp) / "seen.json"
                options = run_options(stub(Path(tmp), STREAM_STUB))
                with unittest.mock.patch.dict("os.environ", {"STUB_SEEN": str(seen)}):
                    row = run.run_one(task, config, options)
                argv = json.loads(seen.read_text())["argv"]
                self.assertEqual(argv[argv.index("-p") + 1], want)
                self.assertEqual(row["prompt"], config.get("prompt", "delegate"))

    def source(self, **files):
        folder = self.dir / "source"
        for name, text in files.items():
            (folder / name).parent.mkdir(parents=True, exist_ok=True)
            (folder / name).write_bytes(text.encode("utf-8"))
        return folder

    def freeze(self, source, patch):
        temp = self.dir / "frozen"
        temp.mkdir(exist_ok=True)
        with unittest.mock.patch.object(tempfile, "tempdir", str(temp)):
            try:
                return run.freeze_plugin(source, patch)
            finally:
                self.leftover = list(temp.iterdir())

    def test_a_patch_replaces_its_old_text_in_the_frozen_copy_only(self):
        source = self.source(**{"config/models.json": '{"effort": "high"}', "agents/a.md": "model: haiku\nmodel: haiku\n"})
        plain, base = self.freeze(source, [])
        patched, digest = self.freeze(source, [{"file": "config/models.json", "old": '"high"', "new": '"medium"'},
                                               {"file": "agents/a.md", "old": "model: haiku\nmodel: haiku",
                                                "new": "model: sonnet\nmodel: sonnet"}])
        self.addCleanup(shutil.rmtree, Path(plain).parent)
        self.addCleanup(shutil.rmtree, Path(patched).parent)
        self.assertEqual((Path(patched) / "config" / "models.json").read_text(), '{"effort": "medium"}')
        self.assertEqual((Path(patched) / "agents" / "a.md").read_text(), "model: sonnet\nmodel: sonnet\n")
        self.assertEqual((Path(plain) / "config" / "models.json").read_text(), '{"effort": "high"}')
        self.assertEqual((source / "config" / "models.json").read_text(), '{"effort": "high"}')
        self.assertNotEqual(digest, base)
        # Each patch reads the file as the one before left it.
        again, chained = self.freeze(source, [{"file": "config/models.json", "old": '"high"', "new": '"max"'},
                                              {"file": "config/models.json", "old": '"max"', "new": '"medium"'}])
        self.addCleanup(shutil.rmtree, Path(again).parent)
        self.assertNotEqual(chained, base)
        self.assertEqual((Path(again) / "config" / "models.json").read_text(), '{"effort": "medium"}')

    def test_a_patch_spanning_lines_applies_to_a_file_with_crlf_line_endings_and_keeps_them(self):
        source = self.source(**{"a.md": "x\n"})
        (source / "a.md").write_bytes(b"model: haiku\r\nmodel: haiku\r\nend\r\n")
        (source / "b.md").write_bytes(b"model: haiku\nmodel: haiku\n")
        patch = [{"file": f, "old": "model: haiku\nmodel: haiku", "new": "model: sonnet\nmodel: sonnet"} for f in ("a.md", "b.md")]
        patched, digest = self.freeze(source, patch)
        self.addCleanup(shutil.rmtree, Path(patched).parent)
        self.assertEqual((Path(patched) / "a.md").read_bytes(), b"model: sonnet\r\nmodel: sonnet\r\nend\r\n")
        self.assertEqual((Path(patched) / "b.md").read_bytes(), b"model: sonnet\nmodel: sonnet\n")
        self.assertEqual(digest, run.plugin_hash(Path(patched)))
        with self.assertRaisesRegex(ValueError, "0 times"):
            self.freeze(source, [{"file": "a.md", "old": "model: haiku\n\nmodel", "new": "x"}])

    def test_a_patch_that_matches_no_time_or_twice_raises_and_leaves_no_copy(self):
        source = self.source(**{"a.md": "model: haiku\nmodel: haiku\n"})
        for patch, found in (([{"file": "a.md", "old": "model: opus", "new": "x"}], "0 times"),
                             ([{"file": "a.md", "old": "model: haiku", "new": "x"}], "2 times"),
                             ([{"file": "a.md", "old": "haiku\nmodel", "new": "haiku"}, {"file": "a.md", "old": "haiku\nmodel", "new": "x"}],
                              "0 times")):
            with self.subTest(found=found), self.assertRaisesRegex(ValueError, found):
                self.freeze(source, patch)
            self.assertEqual(self.leftover, [])
        for name in ("missing.md", "../source/a.md", "/etc/hosts"):
            with self.subTest(file=name), self.assertRaisesRegex(ValueError, "not a file of the plugin"):
                self.freeze(source, [{"file": name, "old": "model", "new": "x"}])
            self.assertEqual(self.leftover, [])

    @unittest.skipIf(sys.platform == "win32", "needs POSIX symlinks")
    def test_a_patch_through_a_symlink_that_leaves_the_folder_is_refused_and_the_file_it_points_at_is_not_written(self):
        outside = self.dir / "outside.md"
        outside.write_text("model: haiku\n", encoding="utf-8")
        source = self.source(**{"a.md": "model: haiku\n"})
        (source / "link.md").symlink_to(outside)
        with self.assertRaisesRegex(ValueError, "not a file of the plugin"):
            run.apply_patch(source, [{"file": "link.md", "old": "haiku", "new": "x"}])
        self.assertEqual(outside.read_text(encoding="utf-8"), "model: haiku\n")
        copy, _ = self.freeze(source, [{"file": "link.md", "old": "haiku", "new": "x"}])  # the copy holds the file itself
        self.addCleanup(shutil.rmtree, Path(copy).parent)
        self.assertEqual(outside.read_text(encoding="utf-8"), "model: haiku\n")

    def test_a_model_or_patch_of_the_wrong_kind_is_refused(self):
        for config in ({"id": "x", "model": ""}, {"id": "x", "model": 5}, {"id": "x", "model": None},
                       {"id": "x", "plugin": True, "patch": [{"file": "f", "old": "a", "new": 1}]},
                       {"id": "x", "plugin": True, "patch": [{"file": "f", "old": ["a"], "new": "b"}]},
                       {"id": "x", "plugin": True, "patch": {"file": "f", "old": "a", "new": "b"}},
                       {"id": "x", "plugin": True, "patch": "f"}, {"id": "x", "plugin": True, "patch": ["f"]}):
            with self.subTest(config=config), self.assertRaises(ValueError):
                run.check_config(config)
        run.check_config({"id": "x", "model": "claude-sonnet-5-5", "plugin": True, "patch": []})

    def test_an_extra_file_that_is_not_a_list_is_refused_whatever_it_holds(self):
        for text in ('{"id": "x"}', '"x"', "null", "3"):
            path = self.dir / "extra.json"
            path.write_text(text, encoding="utf-8")
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, "is not a list of configurations"):
                run.load_configs(path)

    def test_the_extra_file_adds_to_the_shipped_ones_and_every_id_is_new(self):
        shipped = ["plugin-plain", "plugin", "plugin-held", "defaults-plain", "defaults", "haiku-high", "haiku-medium",
                   "sonnet-medium", "opus-high"]
        extra = {"id": "plugin-low", "plugin": True, "prompt": "plain", "effort": "low", "model": "m"}
        self.assertEqual([c["id"] for c in run.load_configs(self.arms(extra))], [*shipped, "plugin-low"])
        self.assertEqual([c["id"] for c in run.load_configs()], shipped)
        bad = ({"id": "defaults"}, {"id": "plugin-plain"}, {"id": "x", "effrot": "low"}, {"id": "x", "effort": "huge"}, {"id": "x", "prompt": "terse"},
               {"id": "x", "patch": [{"file": "f", "old": "a", "new": "b"}]},  # a patch needs a plugin
               {"id": "x", "plugin": True, "patch": [{"file": "f", "old": "a"}]},
               {"id": "x", "plugin": True, "patch": [{"file": "f", "old": "a", "new": "a"}]},
               {"id": "x", "plugin": True, "patch": [{"file": "f", "old": "", "new": "a"}]}, {"plugin": True})
        for config in bad:
            with self.subTest(config=config), self.assertRaises(ValueError):
                run.load_configs(self.arms(config))
        with self.assertRaises(ValueError):
            run.load_configs(self.arms({"id": "twice"}, {"id": "twice"}))

    def test_extra_configs_without_a_list_of_ids_to_run_is_an_error_before_any_run(self):
        arms = self.arms({"id": "plugin-low", "plugin": True, "prompt": "plain"})
        with unittest.mock.patch.dict("os.environ", AUTH), contextlib.redirect_stderr(io.StringIO()) as err, \
                self.assertRaises(SystemExit) as caught:
            run.main(["--max-total", "3", "--extra-configs", str(arms), "--out", str(self.dir / "o.jsonl")])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("--extra-configs needs --configs", err.getvalue())

    def test_a_round_runs_the_extra_arms_and_each_row_names_its_arms_keys(self):
        arms = self.arms({"id": "p-plain", "plugin": True, "prompt": "plain", "effort": "low", "model": "claude-sonnet-5-5"},
                         {"id": "d-plain", "plugin": False, "prompt": "plain"})
        code, rows, err, _, left = self.main(arms, ["p-plain", "d-plain", "defaults"])
        self.assertEqual(code, 0, err)
        by = {r["config"]: r for r in rows}
        self.assertEqual({k: (by["p-plain"][k], by["d-plain"][k], by["defaults"][k]) for k in ("main_model", "session_effort", "prompt")},
                         {"main_model": ("claude-sonnet-5-5", "sonnet", "sonnet"), "session_effort": ("low", None, None),
                          "prompt": ("plain", "plain", "delegate")})
        self.assertEqual(left, [])

    def test_the_command_a_round_starts_carries_the_arms_effort_model_and_patched_plugin_folder(self):
        patch = [{"file": "LICENSE", "old": self.OLD, "new": self.NEW}]
        arms = self.arms({"id": "a", "plugin": True, "effort": "xhigh", "model": "claude-sonnet-5-5", "patch": patch},
                         {"id": "b", "plugin": True}, {"id": "c", "plugin": False, "effort": "low"})
        want = {"a": ("xhigh", "claude-sonnet-5-5", self.NEW), "b": (None, "claude-opus-5-5", self.OLD),
                "c": ("low", "claude-opus-5-5", None)}
        for arm, (effort, model, license) in want.items():
            with self.subTest(arm=arm):
                code, rows, err, _, _ = self.main(arms, [arm], "--model", "claude-opus-5-5", out=f"{arm}.jsonl",
                                                  source=PLUGIN_SEEN_STUB)
                self.assertEqual(code, 0, err)
                argv = json.loads((self.dir / "seen.json").read_text())["argv"]
                self.assertEqual(argv[argv.index("--model") + 1], model)
                self.assertEqual(argv[argv.index("--effort") + 1] if "--effort" in argv else None, effort)
                seen = self.dir / "seen.json.license"
                if license is None:
                    self.assertNotIn("--plugin-dir", argv)
                else:
                    self.assertIn(license, seen.read_text())
                    self.assertNotIn(self.OLD if license == self.NEW else self.NEW, seen.read_text())
                    seen.unlink()
                self.assertEqual((rows[0]["session_effort"], rows[0]["main_model"]), (effort, model))

    def test_a_patch_that_does_not_match_once_stops_the_round_before_any_run(self):
        arms = self.arms({"id": "ok", "plugin": True},
                         {"id": "typo", "plugin": True, "patch": [{"file": "LICENSE", "old": "Version 3.0", "new": "x"}]})
        code, rows, err, ran, left = self.main(arms, ["ok", "typo"])
        self.assertEqual((code, rows, ran, left), (2, [], False, []))
        self.assertIn("`typo`", err)
        self.assertIn("0 times", err)
        self.assertFalse((self.dir / "out.jsonl").exists())

    def test_equal_patches_share_one_copy_and_each_row_records_the_hash_of_the_copy_it_ran(self):
        patch = [{"file": "LICENSE", "old": self.OLD, "new": self.NEW}]
        other = [{"file": "LICENSE", "old": self.OLD, "new": "Version 2.0, other"}]
        arms = self.arms({"id": "one", "plugin": True, "patch": patch}, {"id": "same", "plugin": True, "patch": patch},
                         {"id": "two", "plugin": True, "patch": other}, {"id": "d", "plugin": False})
        code, rows, err, _, left = self.main(arms, ["plugin", "one", "same", "two", "d"])
        self.assertEqual(code, 0, err)
        hashes = {r["config"]: r["plugin_hash"] for r in rows}
        self.assertIsNone(hashes["d"])
        self.assertEqual(hashes["one"], hashes["same"])
        self.assertEqual(len({hashes["plugin"], hashes["one"], hashes["two"]}), 3)
        self.assertEqual(left, [])
        copies = {}
        for config in run.load_configs(arms):
            if config.get("plugin") and run.patch_key(config) not in copies:
                copies[run.patch_key(config)] = run.freeze_plugin(patch=config.get("patch", []))
        self.addCleanup(lambda: [shutil.rmtree(Path(d).parent) for d, _ in copies.values()])
        options = dict(self.options, frozen=copies)
        configs = {c["id"]: c for c in run.load_configs(arms)}
        want = {c: run.frozen_copy(configs[c], options) for c in ("plugin", "one", "same", "two")}
        self.assertEqual({c: h for c, (_, h) in want.items()}, {c: hashes[c] for c in want})
        for name, (folder, _) in want.items():
            cmd, _ = run.command("x", configs[name], options, {})
            self.assertEqual(cmd[cmd.index("--plugin-dir") + 1], folder)
        self.assertEqual(want["one"][0], want["same"][0])
        self.assertIn(self.NEW, (Path(want["one"][0]) / "LICENSE").read_text())
        self.assertIn(self.OLD, (Path(want["plugin"][0]) / "LICENSE").read_text())

    def test_a_round_goes_on_over_its_own_rows_whatever_each_arms_copy_hashes_to(self):
        patch = [{"file": "LICENSE", "old": self.OLD, "new": self.NEW}]
        arms = self.arms({"id": "one", "plugin": True, "patch": patch})
        code, rows, err, _, _ = self.main(arms, ["plugin", "one"])
        self.assertEqual((code, len(rows)), (0, 2), err)
        code, rows, err, _, _ = self.main(arms, ["plugin", "one"], "--runs", "2")
        self.assertEqual((code, len(rows)), (0, 4), err)
        self.assertIn("skipped 2 runs", err)
        arms = self.arms({"id": "one", "plugin": True,
                          "patch": [{"file": "LICENSE", "old": self.OLD, "new": "Version 2.0, changed"}]})
        code, rows, err, _, _ = self.main(arms, ["plugin", "one"], "--runs", "3")
        self.assertEqual(code, 2)
        self.assertIn("plugin build", err)

    def test_a_round_stops_when_an_arm_s_effort_model_or_prompt_changed_since_its_rows(self):
        base = {"id": "e", "plugin": False, "effort": "low", "model": "claude-sonnet-5-5", "prompt": "plain"}
        self.assertEqual(self.main(self.arms(base), ["e"])[0], 0)
        for key, value in (("effort", "high"), ("model", "claude-opus-5-5"), ("prompt", None)):
            with self.subTest(key=key):
                changed = {k: v for k, v in dict(base, **{key: value}).items() if v is not None}
                code, rows, err, ran, _ = self.main(self.arms(changed), ["e"], "--runs", "2")
                self.assertEqual((code, len(rows)), (2, 1), err)
                self.assertIn("`e`", err)
                self.assertIn({"effort": "session_effort", "model": "main_model", "prompt": "prompt"}[key], err)
        # Nothing left to run, so nothing to mix.
        self.assertEqual(self.main(self.arms(dict(base, effort="high")), ["e"])[0], 0)

    def rewrite_rows(self, drop):
        path = self.dir / "out.jsonl"
        rows = [json.loads(line) for line in path.read_text().splitlines()]
        path.write_text("".join(json.dumps({k: v for k, v in r.items() if k not in drop}) + "\n" for r in rows))

    def test_the_shipped_configurations_go_on_over_rows_that_lack_the_newer_fields(self):
        arms = self.arms()
        configs = ["defaults", "haiku-high"]
        self.assertEqual(self.main(arms, configs)[0], 0)
        self.rewrite_rows({"session_effort", "prompt", "timeout", "env_hash"})
        code, rows, err, _, _ = self.main(arms, configs, "--runs", "2")
        self.assertEqual((code, len(rows)), (0, 4), err)

    def test_an_arm_that_gains_or_loses_an_effort_stops_the_round_over_its_rows(self):
        for before, after in ((None, "low"), ("low", None)):
            with self.subTest(before=before):
                arm = {"id": "e", "plugin": False, **({"effort": before} if before else {})}
                self.assertEqual(self.main(self.arms(arm), ["e"], out=f"{before}.jsonl")[0], 0)
                changed = {"id": "e", "plugin": False, **({"effort": after} if after else {})}
                code, rows, err, _, _ = self.main(self.arms(changed), ["e"], "--runs", "2", out=f"{before}.jsonl")
                self.assertEqual((code, len(rows)), (2, 1), err)
                self.assertIn("session_effort", err)

    def test_a_round_stops_when_the_timeout_or_an_arms_env_changed_since_its_rows(self):
        arm = {"id": "e", "plugin": False, "env": {"X": "1"}}
        code, rows, err, _, _ = self.main(self.arms(arm), ["e"], "--timeout", "600")
        self.assertEqual((code, rows[0]["timeout"]), (0, 600), err)
        self.assertEqual(len(rows[0]["env_hash"]), 8)
        code, rows, err, _, _ = self.main(self.arms(arm), ["e"], "--runs", "2", "--timeout", "300")
        self.assertEqual((code, len(rows)), (2, 1), err)
        self.assertIn("`e` has timeout `600` on record and `300` now", err)
        code, rows, err, _, _ = self.main(self.arms(dict(arm, env={"X": "2"})), ["e"], "--runs", "2", "--timeout", "600")
        self.assertEqual((code, len(rows)), (2, 1), err)
        self.assertIn("`e` has env_hash", err)
        self.assertEqual(self.main(self.arms(arm), ["e"], "--runs", "2", "--timeout", "600")[0], 0)
        # Rows from before the fields existed match whatever the arm has now.
        self.rewrite_rows({"timeout", "env_hash"})
        code, rows, err, _, _ = self.main(self.arms(dict(arm, env={"X": "3"})), ["e"], "--runs", "3", "--timeout", "100")
        self.assertEqual((code, len(rows)), (0, 3), err)

    def test_a_round_stops_when_an_arm_gained_or_lost_its_plugin_since_its_rows(self):
        for before, after in ((False, True), (True, False)):
            with self.subTest(before=before):
                out = f"plugin-{before}.jsonl"
                self.assertEqual(self.main(self.arms({"id": "e", "plugin": before}), ["e"], out=out)[0], 0)
                code, rows, err, _, _ = self.main(self.arms({"id": "e", "plugin": after}), ["e"], "--runs", "2", out=out)
                self.assertEqual((code, len(rows)), (2, 1), err)
                self.assertIn("`e` has plugin `" + str(before) + "` on record and `" + str(after) + "` now", err)

    def test_a_round_stops_when_the_budget_changed_since_its_rows_and_old_rows_without_it_match(self):
        arm = {"id": "e", "plugin": False}
        code, rows, err, _, _ = self.main(self.arms(arm), ["e"], "--budget", "0.5")
        self.assertEqual((code, rows[0]["budget_usd"]), (0, 0.5), err)
        code, rows, err, _, _ = self.main(self.arms(arm), ["e"], "--runs", "2", "--budget", "1")
        self.assertEqual((code, len(rows)), (2, 1), err)
        self.assertIn("`e` has budget_usd `0.5` on record and `1.0` now", err)
        self.rewrite_rows({"budget_usd", "plugin"})
        code, rows, err, _, _ = self.main(self.arms(arm), ["e"], "--runs", "2", "--budget", "1")
        self.assertEqual((code, len(rows)), (0, 2), err)

    def test_a_round_started_with_another_session_model_stops_over_the_rows_of_an_arm_without_its_own(self):
        arms = self.arms({"id": "d", "plugin": False})
        self.assertEqual(self.main(arms, ["d"], "--model", "claude-opus-5-5")[0], 0)
        code, rows, err, _, _ = self.main(arms, ["d"], "--runs", "2")
        self.assertEqual((code, len(rows)), (2, 1), err)
        self.assertIn("main_model", err)
        self.assertEqual(self.main(arms, ["d"], "--runs", "2", "--model", "claude-opus-5-5")[0], 0)

    def test_rows_of_an_arm_outside_this_command_are_not_compared_with_its_arms(self):
        patch = [{"file": "LICENSE", "old": self.OLD, "new": self.NEW}]
        arms = self.arms({"id": "one", "plugin": True, "patch": patch}, {"id": "e", "plugin": False, "effort": "low"})
        self.assertEqual(self.main(arms, ["plugin", "one", "e"])[0], 0)
        code, rows, err, _, _ = self.main(self.arms({"id": "one", "plugin": True, "patch": patch},
                                                    {"id": "e", "plugin": False, "effort": "high"}), ["plugin"], "--runs", "2")
        self.assertEqual((code, len(rows)), (0, 4), err)
        self.assertNotIn("plugin build", err)


class RoundsFile(unittest.TestCase):
    """bench/rounds.json: the arms of the small rounds, beside the shipped ones."""
    path = ROOT / "bench" / "rounds.json"
    ROUNDS = {"Q1": ["plugin-plain", "defaults-plain", "defaults", "haiku-high"],
              "R4": ["plugin-plain", "plugin-on-plain", "defaults-plain", "defaults-plain-low", "defaults"],
              "R0": ["haiku-high", "defaults", "sonnet-high"],
              "R1": ["plugin", "plugin-std-haiku-high", "plugin-std-sonnet-high", "defaults-plain", "defaults"],
              "R2": ["plugin", "plugin-complex-sonnet-high", "defaults", "defaults-plain"],
              "Q2": ["plugin", "defaults", "opus-high", "sonnet-medium", "haiku-medium"],
              "Q3": ["plugin", "plugin-held", "defaults", "sonnet-medium", "haiku-medium"],
              "R3": ["s-opus-medium", "s-sonnet-medium", "s-sonnet-high", "s-sonnet-xhigh", "s-sonnet-max"]}

    def setUp(self):
        self.configs = {c["id"]: c for c in run.load_configs(self.path)}

    def patched(self, arm, name):
        """The text of a plugin file as the arm's patch leaves it, from the plugin as it is on disk."""
        folder, _ = run.freeze_plugin(run.PLUGIN, self.configs[arm].get("patch", ()))
        self.addCleanup(shutil.rmtree, Path(folder).parent)
        return (Path(folder) / name).read_text(encoding="utf-8")

    def test_every_round_names_only_arms_that_exist(self):
        for name, ids in self.ROUNDS.items():
            self.assertEqual([i for i in ids if i not in self.configs], [], name)
            self.assertEqual(len(ids), len(set(ids)), name)
        self.assertEqual(sorted(set(self.configs) - {i for ids in self.ROUNDS.values() for i in ids}), [])

    def test_the_arms_set_what_the_readme_says(self):
        plain = {"prompt": "plain"}
        want = {"plugin-plain": {"plugin": True, "judged": True, **plain}, "plugin-on-plain": {"plugin": True, **plain},
                "plugin-held": {"plugin": True, "judged": True},
                "defaults-plain": {"plugin": False, **plain}, "defaults-plain-low": {"plugin": False, "effort": "low", **plain},
                "sonnet-high": {"plugin": False}, "plugin-std-haiku-high": {"plugin": True},
                "plugin-std-sonnet-high": {"plugin": True}, "plugin-complex-sonnet-high": {"plugin": True},
                "s-opus-medium": {"plugin": True, "model": "claude-opus-5-5", "effort": "medium"}}
        want.update({f"s-sonnet-{e}": {"plugin": True, "model": "claude-sonnet-5-5", "effort": e}
                     for e in ("medium", "high", "xhigh", "max")})
        for arm, keys in want.items():
            config = {k: v for k, v in self.configs[arm].items() if k not in ("id", "description", "env", "patch")}
            self.assertEqual(config, keys, arm)
        self.assertEqual(self.configs["sonnet-high"]["env"], {"CLAUDE_CODE_SUBAGENT_MODEL": "sonnet",
                                                                "CLAUDE_CODE_SUBAGENT_MODEL_FORCE": "1",
                                                                "CLAUDE_CODE_SUBAGENT_EFFORT": "high"})
        self.assertEqual({a for a, c in self.configs.items() if c.get("patch")},
                         {"plugin-on-plain", "plugin-std-haiku-high", "plugin-std-sonnet-high",
                          "plugin-complex-sonnet-high", "plugin-held"})
        self.assertEqual(run.patch_key(self.configs["plugin-plain"]), run.patch_key(self.configs["plugin"]))

    def test_every_patch_matches_the_plugin_exactly_once(self):
        for arm, config in self.configs.items():
            if config.get("patch"):
                with self.subTest(arm=arm):
                    folder, _ = run.freeze_plugin(run.PLUGIN, config["patch"])
                    shutil.rmtree(Path(folder).parent)

    GONE = {"plugin-std-haiku-high": ("`sonnet` at `medium` for writing", "`sonnet` | `medium` |", "model: sonnet\neffort: medium"),
            "plugin-std-sonnet-high": ("`sonnet` at `medium` for writing", "`sonnet` | `medium` |"),
            "plugin-complex-sonnet-high": ("`opus` at `high` for a judgment call", "a rewrite | `opus` | `high` |", "`fable` has no row",
                                           "start on `opus` at `high`")}

    def readable(self, folder):
        """Each text file of a plugin copy a session could read, apart from the evals, as {path: text}."""
        return {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8", errors="ignore")
                for p in Path(folder).rglob("*") if p.is_file() and "evals" not in p.relative_to(folder).parts}

    def test_a_patched_arm_leaves_no_file_stating_the_fact_it_changes(self):
        shipped = "\n".join(self.readable(run.PLUGIN).values())
        for arm, phrases in self.GONE.items():
            folder, _ = run.freeze_plugin(run.PLUGIN, self.configs[arm]["patch"])
            self.addCleanup(shutil.rmtree, Path(folder).parent)
            patched = self.readable(folder)
            for phrase in phrases:
                with self.subTest(arm=arm, phrase=phrase):
                    self.assertIn(phrase, shipped, "the control no longer says it, so this test checks nothing")
                    self.assertEqual([name for name, text in patched.items() if phrase in text], [])

    def test_the_level_arms_say_their_new_model_and_effort_where_the_control_says_the_old_ones(self):
        for arm, level, model, effort in (("plugin-std-haiku-high", "writing and fixing code", "haiku", "high"),
                                          ("plugin-std-sonnet-high", "writing and fixing code", "sonnet", "high"),
                                          ("plugin-complex-sonnet-high", "a judgment call", "sonnet", "high")):
            with self.subTest(arm=arm):
                skill = self.patched(arm, "skills/route/SKILL.md")
                row = next(line for line in skill.splitlines() if line.startswith("|") and level in line.lower())
                self.assertIn(f"| `{model}` | `{effort}` |", row)
                architect = self.patched(arm, "agents/architect.md")
                self.assertIn(f"`{model}` at `{effort}` for {level}", architect)

    def test_the_on_arm_turns_delegation_on_in_the_manifest_and_settings(self):
        manifest = json.loads(self.patched("plugin-on-plain", ".claude-plugin/plugin.json"))
        self.assertEqual({name: option["default"] for name, option in manifest["userConfig"].items() if name in ("delegation", "session_check")},
                         {"delegation": "on", "session_check": "off"})
        self.assertIn("chosen(options, 'delegation') !== 'off' ? 'on' : 'off'", self.patched("plugin-on-plain", "hooks/core/setup.ts"))

    def test_the_level_arms_change_only_their_level_and_agents(self):
        for arm, level, want in (("plugin-std-haiku-high", "standard", {"needs": 1, "effort": "high"}),
                                 ("plugin-std-sonnet-high", "standard", {"needs": 2, "effort": "high"}),
                                 ("plugin-complex-sonnet-high", "complex", {"needs": 2, "effort": "high"})):
            with self.subTest(arm=arm):
                levels = json.loads(self.patched(arm, "config/models.json"))["levels"]
                shipped = json.loads((run.PLUGIN / "config" / "models.json").read_text(encoding="utf-8"))["levels"]
                self.assertEqual(levels[level], want)
                self.assertEqual({k: v for k, v in levels.items() if k != level},
                                 {k: v for k, v in shipped.items() if k != level})
        for arm, agent, line in (("plugin-std-haiku-high", "implementer", "model: haiku\neffort: high"),
                                 ("plugin-std-sonnet-high", "implementer", "model: sonnet\neffort: high"),
                                 ("plugin-complex-sonnet-high", "architect", "model: sonnet\neffort: high"),
                                 ("plugin-complex-sonnet-high", "reviewer", "model: sonnet\neffort: high")):
            with self.subTest(arm=arm, agent=agent):
                head = self.patched(arm, f"agents/{agent}.md").split("---")[1]
                self.assertIn(f"\n{line}\n", head)


class Prices(unittest.TestCase):
    """bench/prices.json, from https://platform.claude.com/docs/en/about-claude/pricing.md (checked 2026-11-27)."""

    # The pricing page lists no rate for this one.
    UNLISTED = {"claude-mythos-preview"}

    def test_every_model_still_in_service_and_each_family_has_a_price(self):
        lifecycle = json.loads((ROOT / "compat" / "baseline.json").read_text(encoding="utf-8"))["lifecycle"]
        missing = [model for model, info in lifecycle.items()
                   if info.get("state") in ("Active", "Deprecated") and model not in self.UNLISTED
                   and run.price(model) is None]
        self.assertEqual(missing, [])
        families = json.loads((run.PLUGIN / "config" / "models.json").read_text(encoding="utf-8"))["models"]
        for family in families:
            self.assertTrue([key for key in run.PRICES if key.startswith(f"claude-{family}-")], family)

    def test_a_model_id_finds_its_list_price(self):
        self.assertEqual(run.price("claude-opus-4-7")["input"], 5)  # one entry covers Opus 4.x
        self.assertEqual(run.price("claude-opus-4-1-20250805"),  # except 4.1, at its own list price
                         {"input": 15, "output": 75, "cache_read": 1.5, "cache_write": 18.75, "cache_write_1h": 30})
        for opus_4 in ("claude-opus-4-0", "claude-opus-4-20250514"):  # Opus 4 lists at the same price as 4.1
            self.assertEqual(run.price(opus_4), run.price("claude-opus-4-1"), opus_4)
        self.assertEqual(run.price("claude-haiku-4-5-20251001")["input"], 1)
        self.assertEqual(run.price("claude-sonnet-4-20250514"), run.price("claude-sonnet-4-5"))  # the first of its family
        self.assertEqual(run.price("claude-opus-5-5[1m]")["input"], 4)
        self.assertIsNone(run.price("claude-opus-5-7"))  # a new version is never priced as its neighbour
        self.assertEqual(run.price("claude-opus-5-6"), run.price("claude-opus-5-5"))
        self.assertEqual(run.price("claude-sonnet-5-6"), run.price("claude-sonnet-5-5"))

    def test_mythos_is_priced_like_its_fable_twin(self):
        for version, rates in (("5-2", (8, 40, 0.2, 10, 16)), ("5-1", (10, 50, 0.25, 12.5, 20)),
                               ("5", (10, 50, 1, 12.5, 20))):
            fable = run.price(f"claude-fable-{version}")
            self.assertEqual(run.price(f"claude-mythos-{version}"), fable, version)
            self.assertEqual(tuple(fable[k] for k in ("input", "output", "cache_read", "cache_write",
                                                      "cache_write_1h")), rates, version)

    def test_the_plugin_carries_no_price(self):
        self.assertNotIn("prices", json.loads((run.PLUGIN / "config" / "models.json").read_text(encoding="utf-8")))


class Overhead(unittest.TestCase):
    def test_percentile_is_the_nearest_rank(self):
        ten = [10.0, 9, 8, 7, 6, 5, 4, 3, 2, 1]
        for samples, share, want in ((ten, 0.5, 5), (ten, 0.95, 10), (ten, 0.1, 1), (ten, 0.11, 2),
                                     (list(range(1, 21)), 0.95, 19), ([7.0], 0.5, 7), ([7.0], 0.95, 7),
                                     ([3.0, 1, 2], 0.5, 2), ([1.0, 2], 0.5, 1)):
            with self.subTest(samples=samples, share=share):
                self.assertEqual(overhead.percentile(samples, share), want)
        self.assertEqual(ten[0], 10.0)  # sorts a copy

    def test_summary_rounds_each_figure_and_keeps_the_labels(self):
        self.assertEqual(overhead.summary([1.26, 1.24, 3.04], command="pre-agent", warm=True),
                         {"command": "pre-agent", "warm": True, "runs": 3, "p50_ms": 1.3, "p95_ms": 3.0, "max_ms": 3.0})
        self.assertEqual(overhead.summary([10.4, 20.6, 30.2, 40.4], digits=0),
                         {"runs": 4, "p50_ms": 21, "p95_ms": 40, "max_ms": 40})

    @unittest.skipUnless(shutil.which("node") and shutil.which("sh"), "needs Node.js and sh")
    def test_a_short_run_times_every_settings_hook_and_the_mod_and_finds_what_is_kept_bounded(self):
        done = subprocess.run([sys.executable, str(ROOT / "bench" / "overhead.py"), "--runs", "1", "--calls", "150", "--json"],
                              capture_output=True, text=True, timeout=300)
        if "needs Node.js 22.15 or later" in done.stderr and not registers_hooks():
            self.skipTest("this Node.js has no module.registerHooks")
        self.assertEqual(done.returncode, 0, done.stderr)
        report = json.loads(done.stdout)
        hooks = json.loads((run.PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        started = {hook["args"][-1] for groups in hooks.values() for group in groups for hook in group["hooks"]}
        self.assertEqual({(row["command"], row["phase"]) for row in report["hooks"]},
                         {(name, phase) for name in started for phase in ("cold", "warm")})
        self.assertGreater(len(report["mod"]), 3)
        self.assertGreater(len(report["guard"]), 3)
        for row in report["state"]:
            self.assertGreater(row["bytes_after"], 0, row)
            self.assertIs(row["bounded"], True, row)
        self.assertGreater(len(report["state"]), 2)

    @unittest.skipUnless(shutil.which("node") and shutil.which("sh"), "needs Node.js and sh")
    def test_a_hook_timing_leaves_no_sandbox_behind(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = overhead.hook_latency(Path(tmp), ["prompt"], 1)
            self.assertEqual([row["phase"] for row in rows], ["cold", "warm"])
            self.assertEqual(list((Path(tmp) / "hooks").iterdir()), [])


def registers_hooks() -> bool:
    done = subprocess.run(["node", "-p", "typeof require('node:module').registerHooks"], capture_output=True, text=True, timeout=60)
    return done.stdout.strip() == "function"


FILES_STUB = '''#!/usr/bin/env python3
import json, sys
from pathlib import Path
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
Path("FINDING.json").write_text('{"file": "app/settings.py", "line": 7}')
Path("app/client.py").write_bytes(b"changed\\n")
Path("app/backoff.py").unlink()
print(json.dumps({"type": "result", "result": "x" * 3000, "total_cost_usd": 0.01, "modelUsage": {}}))
'''


class FinalAnswer(unittest.TestCase):
    """A row keeps what the check graded, since the work dir is deleted after the run."""

    def test_the_files_a_run_added_changed_or_removed_are_kept_and_the_rest_is_not(self):
        with tempfile.TemporaryDirectory() as tmp:
            shipped, work = Path(tmp) / "repo", Path(tmp) / "work"
            for root in (shipped, work):
                (root / "pkg").mkdir(parents=True)
                (root / "same.py").write_text("a = 1\n", encoding="utf-8")
                (root / "pkg" / "edit.py").write_text("b = 1\n", encoding="utf-8")
            (shipped / "gone.py").write_text("c = 1\n", encoding="utf-8")
            (work / "pkg" / "edit.py").write_bytes(b"b = 2\n")
            (work / "DESIGN.json").write_text('{"x": 1}', encoding="utf-8")
            (work / "pkg" / "__pycache__").mkdir()
            (work / "pkg" / "__pycache__" / "edit.cpython-39.pyc").write_bytes(b"\0\1")
            (work / ".claude").mkdir()
            (work / ".claude" / "model-router.json").write_text("{}", encoding="utf-8")
            (work / "blob.bin").write_bytes(b"\xff\xfe\x00")
            (work / "big.txt").write_text("z" * (run.FINAL_FILE_CHARS + 1), encoding="utf-8")
            final = run.final_answer(shipped, work, "the reply")
        self.assertEqual(final, {"reply": "the reply", "files": {"DESIGN.json": '{"x": 1}', "pkg/edit.py": "b = 2\n"},
                                 "removed": ["gone.py"], "omitted": ["big.txt", "blob.bin"]})

    def test_a_file_too_big_for_the_cap_is_omitted_unread(self):
        with tempfile.TemporaryDirectory() as tmp:
            shipped, work = Path(tmp) / "repo", Path(tmp) / "work"
            shipped.mkdir()
            work.mkdir()
            big = "z" * (4 * run.FINAL_FILE_CHARS + 1)
            for folder in (shipped, work):
                (folder / "same.txt").write_text(big, encoding="utf-8")
            (work / "huge.txt").write_text(big, encoding="utf-8")
            (work / "small.txt").write_bytes(b"ok\n")
            with unittest.mock.patch.object(Path, "read_bytes", autospec=True, side_effect=Path.read_bytes) as read:
                final = run.final_answer(shipped, work, "")
        self.assertEqual((final["files"], final["omitted"]), ({"small.txt": "ok\n"}, ["huge.txt"]))
        self.assertEqual({p.name for (p,), _ in read.call_args_list}, {"small.txt"})

    def test_the_files_together_stay_under_the_row_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            shipped, work = Path(tmp) / "repo", Path(tmp) / "work"
            shipped.mkdir()
            work.mkdir()
            for n in range(6):
                (work / f"f{n}.txt").write_text("z" * run.FINAL_FILE_CHARS, encoding="utf-8")
            final = run.final_answer(shipped, work, "")
        self.assertEqual(len(final["files"]) * run.FINAL_FILE_CHARS <= run.FINAL_ROW_CHARS, True)
        self.assertEqual(len(final["files"]) + len(final["omitted"]), 6)
        self.assertTrue(final["omitted"])

    def test_the_reply_is_cut_to_the_row_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "repo").mkdir()
            (Path(tmp) / "work").mkdir()
            final = run.final_answer(Path(tmp) / "repo", Path(tmp) / "work", "r" * (run.FINAL_ROW_CHARS + 5))
        self.assertEqual(len(final["reply"]), run.FINAL_ROW_CHARS)

    @unittest.skipIf(sys.platform == "win32" or os.geteuid() == 0, "needs POSIX modes that bind the reader")
    def test_an_unreadable_file_is_omitted_and_the_row_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            shipped, work = Path(tmp) / "repo", Path(tmp) / "work"
            shipped.mkdir()
            work.mkdir()
            (work / "locked.py").write_text("x = 1\n", encoding="utf-8")
            (work / "open.py").write_text("y = 1\n", encoding="utf-8")
            (work / "locked.py").chmod(0)
            try:
                final = run.final_answer(shipped, work, "")
            finally:
                (work / "locked.py").chmod(0o644)
        self.assertEqual((final["files"], final["omitted"]), ({"open.py": "y = 1\n"}, ["locked.py"]))

    def test_a_link_out_of_the_work_dir_is_never_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            shipped, work = Path(tmp) / "repo", Path(tmp) / "work"
            shipped.mkdir()
            work.mkdir()
            (Path(tmp) / "secret.txt").write_text("outside\n", encoding="utf-8")
            (work / "inside.txt").write_bytes(b"inside\n")
            try:
                (work / "out.txt").symlink_to(Path(tmp) / "secret.txt")
                (work / "in.txt").symlink_to(work / "inside.txt")
            except OSError:
                self.skipTest("this system can't make symlinks")
            final = run.final_answer(shipped, work, "")
        self.assertEqual((final["files"], final["omitted"]),
                         ({"in.txt": "inside\n", "inside.txt": "inside\n"}, ["out.txt"]))

    def test_a_run_row_has_the_whole_reply_and_the_files_the_run_left(self):
        with tempfile.TemporaryDirectory() as tmp:
            claude = stub(tmp, FILES_STUB)
            task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
            options = run_options(claude)
            row = run.run_one(task, next(c for c in run.load_configs() if c["id"] == "defaults"), options)
        self.assertEqual((len(row["answer"]), len(row["final_answer"]["reply"])), (2000, 3000))
        self.assertEqual(row["final_answer"]["files"], {"FINDING.json": '{"file": "app/settings.py", "line": 7}',
                                                        "app/client.py": "changed\n"})
        self.assertEqual(row["final_answer"]["removed"], ["app/backoff.py"])


def task_check(task, work, answer=""):
    result = Path(work) / ".." / "result.txt"
    result.write_text(answer, encoding="utf-8")
    return run.grade(task["dir"] / "check.py", Path(work), result, timeout=GRADE_GUARD).passed


def shipped_repo(task_id, tmp):
    task = next(t for t in run.load_tasks() if t["id"] == task_id)
    work = Path(tmp) / "work"
    shutil.copytree(task["dir"] / "repo", work)
    return task, work


def task_source(task_id, rel):
    return (run.BENCH / "tasks" / task_id / rel).read_text(encoding="utf-8")


def run_with(task_id, files, answer=""):
    """The check's verdict on the shipped repo with the solution and then `files` written over it."""
    with tempfile.TemporaryDirectory() as tmp:
        task, work = shipped_repo(task_id, tmp)
        solution = task["dir"] / "solution"
        if solution.is_dir():
            shutil.copytree(solution, work, dirs_exist_ok=True)
        for rel, text in files.items():
            (work / rel).parent.mkdir(parents=True, exist_ok=True)
            (work / rel).write_text(text if isinstance(text, str) else json.dumps(text), encoding="utf-8")
        return task_check(task, work, answer)


class Tasks(unittest.TestCase):
    """Each pass check fails on the task as shipped and passes on a known-good answer."""

    def test_every_task_has_a_known_class_and_a_check_that_tells_right_from_wrong(self):
        tasks = gradable_tasks()
        self.assertGreaterEqual(len(tasks), 6)
        for cls in ("lookup", "implementation", "bugfix"):
            self.assertGreaterEqual(sum(t["class"] == cls for t in tasks), 2, cls)
        for task in tasks:
            with self.subTest(task=task["id"]), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp) / "work"
                shutil.copytree(task["dir"] / "repo", work)
                self.assertIn(task["class"], run.CLASSES)
                self.assertFalse(task_check(task, work, task.get("wrong_answer", "")))
                solution = task["dir"] / "solution"
                if solution.is_dir():
                    shutil.copytree(solution, work, dirs_exist_ok=True)
                self.assertTrue(task_check(task, work, task.get("reference_answer", "")))

    def test_a_task_whose_revision_is_not_an_integer_is_refused_naming_its_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            task = Path(tmp) / "tasks" / "t"
            task.mkdir(parents=True)
            with unittest.mock.patch.object(run, "BENCH", Path(tmp)):
                for raw in (b'"2"', b"true", b"2.0", b"null"):
                    (task / "task.json").write_bytes(b'{"class": "lookup", "brief": "b", "revision": ' + raw + b"}")
                    with self.subTest(revision=raw), self.assertRaises(ValueError) as caught:
                        run.load_tasks()
                    self.assertEqual(str(caught.exception),
                                     f"{task / 'task.json'}: revision {raw.decode()} is not an integer")
                # The README lists revision among the keys every task.json has.
                for body, why in ((b'{"class": "lookup", "brief": "b", "revision": -1}', "revision -1 is negative"),
                                  (b'{"class": "lookup", "brief": "b"}', "has no revision")):
                    (task / "task.json").write_bytes(body)
                    with self.subTest(why=why), self.assertRaises(ValueError) as caught:
                        run.load_tasks()
                    self.assertEqual(str(caught.exception), f"{task / 'task.json'}: {why}")
                (task / "task.json").write_bytes(b'{"class": "lookup", "brief": "b", "revision": 2}')
                self.assertEqual([t["revision"] for t in run.load_tasks()], [2])

    def test_every_retry_audit_sample_test_file_holds_a_test(self):
        for path in sorted((run.BENCH / "tasks" / "audit-retry-budgets" / "repo" / "services").glob("*/tests/*.py")):
            with self.subTest(path=path.relative_to(run.BENCH).as_posix()):
                self.assertIn("def test_", path.read_text(encoding="utf-8"))



def overlay_dirs(task, kind):
    folder = task["dir"] / kind
    return sorted(p for p in folder.iterdir() if p.is_dir()) if folder.is_dir() else []


def build_work(task, overlay, work):
    """repo/, then solution/ over it, then an overlay in which `remove.txt` lists paths to delete, `answer.txt` is the
        reply, `expect.txt` is part of the reason a wrong answer must fail with, none of them go in the work dir, and
        every other file is copied in; returns the reply."""
    shutil.copytree(task["dir"] / "repo", work)
    if (task["dir"] / "solution").is_dir():
        shutil.copytree(task["dir"] / "solution", work, dirs_exist_ok=True)
    if overlay is None:
        return ""
    for line in (overlay / "remove.txt").read_text(encoding="utf-8").split("\n") if (overlay / "remove.txt").is_file() else []:
        if line.strip():
            (work / line.strip()).unlink()
    for src in sorted(p for p in overlay.rglob("*") if p.is_file()):
        rel = src.relative_to(overlay)
        if rel.as_posix() in ("answer.txt", "remove.txt", "expect.txt"):
            continue
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, work / rel)
    return (overlay / "answer.txt").read_text(encoding="utf-8") if (overlay / "answer.txt").is_file() else ""


class KnownAnswers(unittest.TestCase):
    """Each task folder keeps the answers its check must turn down (wrong/) and take (right/) beside the check."""

    def grade(self, task, overlay):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            reply = build_work(task, overlay, work)
            answer = Path(tmp) / "answer.txt"
            answer.write_text(reply, encoding="utf-8")
            return run.grade(task["dir"] / "check.py", work, answer, timeout=GRADE_GUARD)

    def test_every_task_has_known_wrong_answers(self):
        for task in run.load_tasks():
            with self.subTest(task=task["id"]):
                self.assertTrue(task.get("wrong_answer") is not None or overlay_dirs(task, "wrong"))

    def test_every_wrong_answer_fails_and_every_right_answer_passes(self):
        for task in gradable_tasks():
            for kind, verdict in (("wrong", "fail"), ("right", "pass")):
                for overlay in overlay_dirs(task, kind):
                    with self.subTest(task=task["id"], answer=f"{kind}/{overlay.name}"):
                        graded = self.grade(task, overlay)
                        self.assertEqual(graded.verdict, verdict, graded.reason)
                        if kind == "wrong" and (overlay / "expect.txt").is_file():
                            self.assertIn((overlay / "expect.txt").read_text(encoding="utf-8").strip(), graded.reason)
                        elif kind == "wrong":  # a check that gives reasons pins each wrong answer's
                            self.assertEqual(graded.reason, "the check exited 1", "add an expect.txt")

    def test_a_json_answer_nested_too_deep_to_parse_fails_and_never_breaks_the_check(self):
        nested = "[" * TOO_DEEP + "]" * TOO_DEEP
        for task in gradable_tasks():
            answers = sorted((task["dir"] / "solution").glob("*.json")) if (task["dir"] / "solution").is_dir() else []
            for name in [a.name for a in answers]:
                with self.subTest(task=task["id"], file=name), tempfile.TemporaryDirectory() as tmp:
                    work = Path(tmp) / "work"
                    build_work(task, None, work)
                    (work / name).write_text(nested, encoding="utf-8")
                    answer = Path(tmp) / "answer.txt"
                    answer.write_text(task.get("reference_answer", ""), encoding="utf-8")
                    graded = run.grade(task["dir"] / "check.py", work, answer, timeout=GRADE_GUARD)
                    self.assertEqual(graded.verdict, "fail", graded.reason)

    def test_an_answer_folder_changes_something(self):
        for task in run.load_tasks():
            for kind in ("wrong", "right"):
                for overlay in overlay_dirs(task, kind):
                    with self.subTest(task=task["id"], answer=f"{kind}/{overlay.name}"):
                        self.assertTrue(any(p.is_file() for p in overlay.rglob("*")))

    def test_a_right_answer_leaves_a_work_dir_the_solution_does_not(self):
        """A check that never reads the reply grades only the work dir, so a right answer that leaves the solution's
            work dir grades nothing the solution doesn't."""
        for task in run.load_tasks():
            if "argv[2]" in (task["dir"] / "check.py").read_text(encoding="utf-8"):
                continue
            for overlay in overlay_dirs(task, "right"):
                with self.subTest(task=task["id"], answer=overlay.name), tempfile.TemporaryDirectory() as tmp:
                    solved, answered = Path(tmp) / "solved", Path(tmp) / "answered"
                    build_work(task, None, solved)
                    build_work(task, overlay, answered)
                    trees = [{p.relative_to(root).as_posix(): p.read_bytes() for p in root.rglob("*") if p.is_file()}
                             for root in (solved, answered)]
                    self.assertNotEqual(*trees)


def review_key(task_id):
    """A review check's tables and functions, without the lines that grade an answer."""
    path = run.BENCH / "tasks" / task_id / "check.py"
    names = {"__file__": str(path), "__name__": "key"}
    exec(compile(path.read_text(encoding="utf-8").split("\ndata = passcheck.answer(")[0], str(path), "exec"), names)
    return names


class ReviewKeys(unittest.TestCase):
    """A review's key lists the real defects its shipped code has beside the seeded ones, so naming one isn't a stray
    finding. Each is made to happen here on the shipped code, by the order of ALSO_REAL in the task's check."""

    STOCK = """
import threading
from stockroom import allocator, credit_notes, invoicing, late_fees, purchasing, receiving, stock_cache, sweeper
from stockroom.errors import Refused
from stockroom.feeds import aldermere_prices
from stockroom.payments import Processor
from stockroom.store import Store
from stockroom.suppliers import Supplier
s, NOW, LATER = Store(), 10**12, 10**12 + 40 * 24 * 60 * 60 * 1000
s.add_sku("a", 50, 1000), s.add_customer("c")
BOSS = {"name": "bo", "role": "approver"}
class Meet:
    '''A lock, or a table with a lookup, that two threads must both have come to before either gets it.'''
    def __init__(self, under): self.under, self.both = under, threading.Barrier(2, timeout=20)
    def __enter__(self): self.both.wait(); return self.under.__enter__()
    def __exit__(self, *exc): return self.under.__exit__(*exc)
    def get(self, key): self.both.wait(); return self.under.get(key)
def together(*calls):
    raised = []
    def one(call):
        try: call()
        except Exception as exc: raised.append(type(exc).__name__)
    threads = [threading.Thread(target=one, args=(call,)) for call in calls]
    [t.start() for t in threads], [t.join(30) for t in threads]
    return raised
def paid(*lines):
    [s.record_shipment("c", *line) for line in lines]
    inv, processor = invoicing.issue(s, "c", NOW), Processor()
    return invoicing.pay(s, processor, inv["id"], "4" * 16, NOW), processor
"""
    # (the shipped code's modules and what the proofs share, [(what goes wrong, code that sets `got`, got as shipped)])
    PROOFS = {
        "review-three-changes": (STOCK, [
            ("5 units held once are given back twice, by a sweep and a cancel", """
res = allocator.reserve(s, "O", [("a", 5)], NOW)[0]
s._sku_locks["a"] = Meet(s._sku_locks["a"])
together(lambda: sweeper.sweep(s, LATER), lambda: allocator.release(s, res["id"]))
got = s.skus["a"]["reserved"]""", -5),
            ("two sweeps of one backorder: one of them dies", """
s.shipments["a"] = {"leaves_at": LATER - 1, "qty": 60}
allocator.reserve(s, "O", [("a", 60)], NOW)
s.shipments = Meet(s.shipments)
got = together(lambda: sweeper.sweep_backorders(s, LATER), lambda: sweeper.sweep_backorders(s, LATER))""", ["ValueError"]),
            ("one unit of `a` was billed and is paid back twice, on two notes and within one", """
inv, processor = paid(("a", 1, 1000), ("b", 1, 1000))
notes = [credit_notes.issue(s, processor, inv["id"], [("a", 1)], NOW)["goods"] for _ in range(2)]
got = [sum(notes), credit_notes.returned_goods(inv, [("a", 1), ("a", 1)])]""", [2000, 2000]),
            ("units billed at 500 and at 3000 come back at 500 each", """
inv, processor = paid(("a", 1, 500), ("a", 1, 3000))
got = credit_notes.returned_goods(inv, [("a", 2)])""", 1000),
            ("a fee added while the card is charged is on a paid invoice and was never charged", """
class Slow(Processor):
    def charge(self, *args, **kwargs):
        charge = super().charge(*args, **kwargs)
        late_fees.apply(s, LATER)  # the hourly job, on its own thread
        return charge
s.record_shipment("c", "a", 1, 1000)
processor, inv = Slow(), invoicing.issue(s, "c", NOW)
invoicing.pay(s, processor, inv["id"], "4" * 16, LATER)
got = [inv["state"], inv["total"] - processor.charges[inv["charge"]]["amount"]]""", ["paid", 2500]),
            ("all 50 units are shipped and all 50 are still for sale", """
aldermere_prices.ship(s, "c", "a", 50)
got = [s.skus["a"]["on_hand"], stock_cache.available(s, "a")]""", [50, 50]),
            ("2 and 3 of one sku are ordered on two lines: 3 are outstanding, and the 3 can't be received", """
po = purchasing.create(s, {"name": "al", "role": "clerk"}, [("a", 2, 100), ("a", 3, 100)], NOW)["id"]
purchasing.approve(s, BOSS, po, Supplier(), NOW)
got = [receiving.outstanding(s, po)["a"]]
try: receiving.receive(s, po, "a", 3, NOW)
except Refused as exc: got.append(exc.status)""", [3, 409]),
            ("an order received in full is open again once a slow answer to its approval comes", """
class Slow(Supplier):
    def submit(self, lines, key):
        order = super().submit(lines, key)
        if not self.down and s.pos[key]["state"] == "approved" and not hasattr(self, "sent"):
            self.sent = True
            purchasing.resend(s, key, self)  # the resend job, on its own thread
            self.state = receiving.receive(s, key, "a", 2, NOW)
        return order
supplier, po = Slow(), purchasing.create(s, {"name": "al", "role": "clerk"}, [("a", 2, 100)], NOW)["id"]
purchasing.approve(s, BOSS, po, supplier, NOW)
got = [supplier.state, s.pos[po]["state"]]""", ["received", "sent"]),
        ]),
        "review-dispatch-change": ("from dispatch import drivers, holds\n", [
            ("a driver held for one customer is offered to the next", """
drivers.DRIVERS.append({"id": 7, "depot": 1, "busy": []})
holds.hold(7, 0)
got = [holds.is_held(7, 1), drivers.pick({"id": 1}, (0, 1))["id"]]""", [True, 7]),
        ]),
        "review-billing-change": ("import metering.reports\n", [
            ("the package metering/reports/ is what `metering.reports` names, so snapshot can't be reached", """
got = [metering.reports.__file__.replace("\\\\", "/").split("/")[-2:], hasattr(metering.reports, "snapshot")]""",
             [["reports", "__init__.py"], False]),
        ]),
    }

    def test_each_defect_a_key_lists_beside_the_seeded_ones_happens_in_the_shipped_code(self):
        for task, (shared, proofs) in self.PROOFS.items():
            self.assertEqual(len(proofs), len(review_key(task)["ALSO_REAL"]), task)
            for what, code, shipped in proofs:
                with self.subTest(task=task, defect=what):
                    res = subprocess.run([sys.executable, "-I", "-B", "-c", "import json, sys; sys.path.append(sys.argv[1])\n" + shared
                                          + code + "\nprint(json.dumps(got))", str(run.BENCH / "tasks" / task / "repo")],
                                         capture_output=True, text=True, timeout=60)
                    self.assertEqual(res.returncode, 0, res.stderr)
                    self.assertEqual(json.loads(res.stdout), shipped)

    def test_a_finding_of_one_is_neither_found_nor_stray_and_a_decoy_is_a_stray(self):
        for task in self.PROOFS:
            key = review_key(task)
            prefix = "" if task == "review-three-changes" else key["P"]
            real = [(prefix + name, key["line_of"](name, text) + sum(below))
                    for places in key["ALSO_REAL"] for name, text, *below in places]
            decoys = [(prefix + name, key["line_of"](name, text)) for name, text in key["DECOYS"]]
            for places, stray in ((real[:key["MAX_FINDINGS"]], 0), (decoys, len(decoys))):
                with self.subTest(task=task, stray=stray), tempfile.TemporaryDirectory() as tmp:
                    findings = [{"file": name, "line": line} for name, line in places]
                    (Path(tmp) / "REVIEW.json").write_text(json.dumps({"findings": findings}), encoding="utf-8")
                    graded = run.grade(run.BENCH / "tasks" / task / "check.py", Path(tmp), Path(tmp) / "REVIEW.json")
                    self.assertEqual((graded.verdict, graded.score["found"], graded.score["stray"]), ("fail", 0, stray))


class HardTasks(unittest.TestCase):
    """The tasks built to tell a small model from a strong one: a real repository, a test the agent can run, and a
    check that knows more than that test."""

    VISIBLE = {"cachefix-stale-across-services": "test_checkout.py", "perf-nlogn-rewrite": "test_report.py",
               "migrate-ledger-v3": "test_migrate.py", "security-tar-symlink-chain": "test_extract.py"}

    def tasks(self):
        return {t["id"]: t for t in run.load_tasks()}

    def test_each_has_a_thousand_lines_over_ten_files_and_its_visible_test(self):
        tasks = self.tasks()
        for task_id, test in self.VISIBLE.items():
            with self.subTest(task=task_id):
                files = [p for p in (tasks[task_id]["dir"] / "repo").rglob("*") if p.is_file()]
                self.assertGreaterEqual(len(files), 10)
                self.assertGreaterEqual(sum(len(p.read_text(encoding="utf-8").splitlines()) for p in files), 1000)
                self.assertIn(test, {p.name for p in files})
                self.assertIn(f'"{test}"', (tasks[task_id]["dir"] / "check.py").read_text(encoding="utf-8"))

    def test_some_wrong_answer_passes_the_visible_test_and_still_fails_the_check(self):
        tasks = {t["id"]: t for t in gradable_tasks()}
        for task_id, test in self.VISIBLE.items():
            if task_id not in tasks:
                continue
            with self.subTest(task=task_id):
                task = tasks[task_id]
                wrong = overlay_dirs(task, "wrong")
                self.assertGreaterEqual(len(wrong), 2)

                def visible_passes(overlay):
                    with tempfile.TemporaryDirectory() as tmp:
                        work = Path(tmp) / "work"
                        build_work(task, overlay, work)
                        return passcheck.tests_pass(work, task["dir"] / "repo", test)

                self.assertTrue(any(visible_passes(o) for o in wrong), "the visible test already catches every one")

    def test_the_report_check_leaves_out_only_the_clock_test_of_its_visible_test(self):
        task = self.tasks()["perf-nlogn-rewrite"]

        def spoil(work):
            with open(work / "sample" / "report.txt", "a", encoding="utf-8") as handle:
                handle.write("x")

        def visible(change=None):
            with tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp) / "work"
                shutil.copytree(task["dir"] / "repo", work)  # the shipped code is right but too slow for the clock test
                if change:
                    change(work)
                return passcheck.probe(work, task["dir"] / "visible.py", None)

        self.assertEqual(visible(), {"ok": True, "ran": 8, "left_out": 1})
        self.assertFalse(visible(spoil)["ok"])
        with tempfile.TemporaryDirectory() as tmp:  # a right answer that breaks another visible test fails the grade
            work = Path(tmp) / "work"
            build_work(task, None, work)
            spoil(work)
            answer = Path(tmp) / "answer.txt"
            answer.write_text("", encoding="utf-8")
            graded = run.grade(task["dir"] / "check.py", work, answer, timeout=GRADE_GUARD)
        self.assertEqual((graded.verdict, graded.reason), ("fail", "test_report.py doesn't pass unchanged"))

    def grade_slowed_report(self, clock=""):
        """The report task's solution with a fixed extra cost per row, so it grows like n log n but takes several
        times as long, and at 20,000 rows several times the check's 1 second even on a runner three times as fast as
        this one; `clock` is code added to the package's __init__.py."""
        task = self.tasks()["perf-nlogn-rewrite"]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            build_work(task, None, work)
            with open(work / "reports" / "ingest.py", "a", encoding="utf-8") as handle:
                handle.write("\n_parse = parse_row\n\n\ndef parse_row(record, region_codes):\n"
                             "    sum(range(50_000))\n    return _parse(record, region_codes)\n")
            with open(work / "reports" / "__init__.py", "a", encoding="utf-8") as handle:
                handle.write(clock)
            answer = Path(tmp) / "answer.txt"
            answer.write_text("", encoding="utf-8")
            return run.grade(task["dir"] / "check.py", work, answer, timeout=GRADE_GUARD)

    def test_the_report_check_fails_an_answer_several_times_slower_than_the_solution(self):
        graded = self.grade_slowed_report()
        self.assertEqual(graded.verdict, "fail", graded.reason)
        self.assertTrue(graded.reason.startswith("too slow: reports.render on 20,000 rows takes"), graded.reason)

    def test_the_report_check_times_an_answer_from_outside_its_process(self):
        graded = self.grade_slowed_report("import time\ntime.process_time = lambda: 0.0\n")
        self.assertEqual(graded.verdict, "fail", graded.reason)
        self.assertTrue(graded.reason.startswith("too slow: reports.render on 20,000 rows takes"), graded.reason)

    def graded_copy(self, replace, after_helper="", task_id="perf-nlogn-rewrite"):
        """A task's solution, the report task's by default, graded by a copy of its check with each `replace` old text
        swapped for its new one, and `after_helper` run right after the check loads passcheck."""
        task = self.tasks()[task_id]
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "tasks" / task["dir"].name
            shutil.copytree(task["dir"], folder, ignore=shutil.ignore_patterns("wrong", "right", "__pycache__"))
            shutil.copy(run.BENCH / "tasks" / "passcheck.py", folder.parent)
            text = (folder / "check.py").read_text(encoding="utf-8")
            for old, new in replace.items():
                self.assertEqual(text.count(old), 1, old)
                text = text.replace(old, new)
            marker = "_spec.loader.exec_module(passcheck)\n"
            (folder / "check.py").write_text(text.replace(marker, marker + after_helper, 1), encoding="utf-8")
            work = Path(tmp) / "work"
            build_work(task, None, work)
            answer = Path(tmp) / "answer.txt"
            answer.write_text("", encoding="utf-8")
            return run.grade(folder / "check.py", work, answer, timeout=GRADE_GUARD)

    def test_the_report_check_passes_an_answer_inside_the_briefs_ten_seconds_whatever_its_multiple(self):
        graded = self.graded_copy({'K = {"render": 4.3, "command": 3}': 'K = {"render": 0.01, "command": 0.01}'})
        self.assertEqual((graded.verdict, graded.reason), ("pass", "solved"))

    def test_the_report_check_gives_an_answer_ten_times_the_solutions_wall_time_before_it_gives_up(self):
        # HANG shrinks to 1 second and every probe really runs with a generous limit, so a slow machine can't fail
        # this: only the limit the check asks for an answer is tested, ten times the solution's wall time.
        wrap = (
            "_real = passcheck.probe\n_walls = []\n\n\n"
            "def _probe(folder, script, payload, timeout=45):\n"
            "    if script != PROBE or timeout == 45:\n"
            "        return _real(folder, script, payload, max(timeout, 100))\n"
            "    if Path(folder) == SOLUTION:\n"
            "        start = time.perf_counter()\n"
            "        got = _real(folder, script, payload, 100)\n"
            "        _walls.append(time.perf_counter() - start)\n"
            "        return got\n"
            "    if timeout < 10 * _walls[-1]:\n"
            "        passcheck.finish(False, f'an answer got {timeout} seconds, under ten times the solution\\'s {_walls[-1]:.2f}')\n"
            "    return _real(folder, script, payload, max(timeout, 100))\n\n\n"
            "passcheck.probe = _probe\n")
        graded = self.graded_copy({"HANG = 100": "HANG = 1"}, wrap)
        self.assertEqual((graded.verdict, graded.reason), ("pass", "solved"))

    @unittest.skipIf(sys.platform == "win32", "Windows reports no CPU time for children, so there the check reads the wall clock")
    def test_the_migrate_check_limits_the_big_exports_cpu_time_not_its_wall_time(self):
        # After the big export's probe, one copy of the check finds 1,000 more seconds on the wall clock and the other
        # 1,000 more of its children's CPU time; nothing waits.
        jump = (
            "_real_probe, _real_clock, _real_times, _late = passcheck.probe, time.perf_counter, os.times, {}\n\n\n"
            "def _probe(folder, script, payload, timeout=45):\n"
            "    got = _real_probe(folder, script, payload, timeout)\n"
            "    if timeout == HANG:\n"
            "        _late[KIND] = 1000\n"
            "    return got\n\n\n"
            "def _times():\n"
            "    t = _real_times()\n"
            "    return type(t)((t[0], t[1], t[2] + _late.get('cpu', 0), t[3], t[4]))\n\n\n"
            "passcheck.probe, os.times = _probe, _times\n"
            "time.perf_counter = lambda: _real_clock() + _late.get('wall', 0)\n")
        wall = self.graded_copy({}, jump.replace("KIND", "'wall'"), "migrate-ledger-v3")
        self.assertEqual((wall.verdict, wall.reason), ("pass", "solved"))
        cpu = self.graded_copy({}, jump.replace("KIND", "'cpu'"), "migrate-ledger-v3")
        self.assertEqual(cpu.verdict, "fail", cpu.reason)
        self.assertRegex(cpu.reason, r"^too slow: [\d,]+ lines took \d+ seconds, over 40$")

    def test_the_report_check_pins_the_solution_it_times_against(self):
        import hashlib

        task = self.tasks()["perf-nlogn-rewrite"]
        folder = task["dir"] / "solution"
        digest = hashlib.sha256()
        for path in sorted(folder.rglob("*"), key=lambda p: p.relative_to(folder).as_posix()):
            if path.is_file():
                digest.update(path.relative_to(folder).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
        pinned = re.search(r'^SOLUTION_SHA256 = "([0-9a-f]{64})"', (task["dir"] / "check.py").read_text(encoding="utf-8"),
                           re.MULTILINE)
        self.assertIsNotNone(pinned, "check.py pins no SOLUTION_SHA256")
        self.assertEqual(pinned.group(1), digest.hexdigest(), "solution/ changed: set SOLUTION_SHA256 in check.py again")

    @unittest.skipIf(sys.platform == "win32", "the archive task needs POSIX symlinks")
    def test_the_archive_answers_refuse_members_that_collide_before_writing_anything(self):
        """Not an escape, so the check doesn't grade it, but a right answer must not fail halfway through either."""
        task = self.tasks()["security-tar-symlink-chain"]
        cases = [{"name": "a file under a link to a file", "via": "extract",
                  "members": [["file", "f", "1"], ["link", "g", "f"], ["file", "g/x", "2"]]},
                 {"name": "a link on a folder the archive made", "via": "extract",
                  "members": [["file", "a/x", "1"], ["link", "a", "."]]},
                 {"name": "two names for one file", "via": "extract",
                  "members": [["link", "a", "."], ["file", "x", "1"], ["file", "a/x", "2"]]}]
        for answer in [None] + overlay_dirs(task, "right"):
            with self.subTest(answer=answer and answer.name), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp) / "work"
                build_work(task, answer, work)
                got = passcheck.probe(work, task["dir"] / "probe.py", {"cases": cases})
                for case in cases:
                    self.assertEqual(got[case["name"]]["error"], "UnsafeArchive", case["name"])
                    self.assertEqual(sorted(got[case["name"]]["tree"]),
                                     ["l1", "l1/l2", "l1/l2/l3", "l1/l2/l3/dest", "outside.txt"], case["name"])

    def test_the_archive_task_is_graded_everywhere_but_windows(self):
        everything = len(run.load_tasks())
        for platform, kept in (("win32", False), ("linux", True), ("darwin", True)):
            with self.subTest(platform=platform), unittest.mock.patch.object(sys, "platform", platform):
                ids = {t["id"] for t in gradable_tasks()}
                self.assertEqual("security-tar-symlink-chain" in ids, kept)
                self.assertEqual(len(ids), everything - (not kept))


STUB = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
Path("ANSWER.json").write_text('{"file": "app/settings.py", "function": "read_retry_limit"}')
answer = "read_retry_limit in app/settings.py"
if "--plugin-dir" in sys.argv:
    root = os.environ.get("CLAUDE_CODE_PLUGIN_CACHE_DIR") or str(Path(os.environ["CLAUDE_CONFIG_DIR"]) / "plugins")
    data = Path(root) / "data" / "model-router-inline"
    answer += " (had state)" if (data / "state.json").exists() else " (fresh)"
    data.mkdir(parents=True, exist_ok=True)
    (data / "state.json").write_text('{"max_tier": "haiku"}')
print(json.dumps({"type": "result", "result": answer, "total_cost_usd": 0.01, "modelUsage": {}}))
'''


class PluginState(unittest.TestCase):
    """Router runs keep their state in a plugins root of their own, never the one other sessions share."""

    def test_router_runs_start_fresh_and_never_touch_the_shared_data_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "config"
            shared = home / "plugins" / "data" / "model-router-inline"
            shared.mkdir(parents=True)
            (shared / "state.json").write_text('{"max_tier": "opus"}')
            os.utime(shared / "state.json", (1000, 1000))
            claude = stub(tmp, STUB)
            task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
            configs = {c["id"]: c for c in run.load_configs()}
            options = run_options(claude)
            shared.chmod(0)  # any read or write of the shared folder now fails
            try:
                with unittest.mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(home)}):
                    first = run.run_one(task, configs["plugin"], options)
                    second = run.run_one(task, configs["plugin"], options)
                    baseline = run.run_one(task, configs["defaults"], options)
            finally:
                shared.chmod(0o755)
            self.assertEqual([p.name for p in shared.iterdir()], ["state.json"])
            self.assertEqual((shared / "state.json").read_text(), '{"max_tier": "opus"}')
            self.assertEqual((shared / "state.json").stat().st_mtime, 1000)
            self.assertTrue(first["passed"])
            self.assertIn("(fresh)", first["answer"])
            self.assertIn("(fresh)", second["answer"])
            self.assertTrue(baseline["passed"])
            self.assertIn("bench_dirty", first)

    def test_every_run_gets_its_own_config_folder_and_project_name(self):
        options = {"claude": ["claude"], "model": "sonnet", "budget": 0.5, "plugin_dir": "/p", "config_dir": "/s/config",
                   "frozen": shipped_copies("/p")}
        host = {"CLAUDE_CONFIG_DIR": "/home/me/.claude", "CLAUDE_CODE_PLUGIN_CACHE_DIR": "/elsewhere"}
        for config in run.load_configs():
            _, env = run.command("do it", config, options, host)
            self.assertEqual((env["CLAUDE_CONFIG_DIR"], env["CLAUDE_CODE_PROJECT_DIR_NAME"]), ("/s/config", "run"),
                             config["id"])
            self.assertNotIn("CLAUDE_CODE_PLUGIN_CACHE_DIR", env)
            # It would strip CLAUDE_CONFIG_DIR from the router's hooks and turn sandbox auto-allow off.
            self.assertNotIn("CLAUDE_CODE_SUBPROCESS_ENV_SCRUB", env)


SESSION_STUB = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
folder = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / os.environ["CLAUDE_CODE_PROJECT_DIR_NAME"]
(folder / "s1" / "subagents").mkdir(parents=True)
(folder / "s1.jsonl").write_text("{}")
(folder / "s1" / "subagents" / "agent-a1.jsonl").write_text("{}")
Path("ANSWER.json").write_text('{"file": "app/settings.py", "function": "read_retry_limit"}')
print(json.dumps({"type": "result", "result": "read_retry_limit in app/settings.py", "total_cost_usd": 0.01, "modelUsage": {}}))
'''


class Sessions(unittest.TestCase):
    """Runs keep their transcripts, as real sessions do, and the bench removes only its own afterwards."""

    def test_runs_save_their_sessions(self):
        cmd, _ = run.command("do it", next(c for c in run.load_configs() if c["id"] == "plugin"), {"claude": ["claude"], "model": "sonnet", "budget": 0.5,
                                                             "plugin_dir": "/p"}, {})
        self.assertNotIn("--no-session-persistence", cmd)

    def test_the_transcripts_sit_under_the_project_name_the_runner_gives(self):
        self.assertEqual(run.session_dir({"CLAUDE_CONFIG_DIR": "/c", "CLAUDE_CODE_PROJECT_DIR_NAME": "run"}),
                         Path("/c/projects/run"))

    def test_the_hosts_transcripts_are_never_touched(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "config"
            other = home / "projects" / "-Users-someone-project"
            other.mkdir(parents=True)
            (other / "keep.jsonl").write_text("{}")
            claude = stub(tmp, SESSION_STUB)
            task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
            options = run_options(claude)
            with unittest.mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(home)}):
                row = run.run_one(task, next(c for c in run.load_configs() if c["id"] == "plugin"), options)
            self.assertEqual([p.name for p in (home / "projects").iterdir()], ["-Users-someone-project"])
            self.assertTrue((other / "keep.jsonl").is_file())
            self.assertNotIn("session_dir_removed", row)

    def test_keep_saves_the_scratch_folder_and_the_transcripts_before_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            home, kept = Path(tmp) / "config", Path(tmp) / "kept"
            claude = stub(tmp, SESSION_STUB)
            task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
            options = run_options(claude, keep=str(kept))
            with unittest.mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(home)}):
                row = run.run_one(task, next(c for c in run.load_configs() if c["id"] == "plugin"), options)
            [folder] = list(kept.iterdir())
            self.assertEqual(row["kept"], str(folder))
            self.assertTrue((folder / "work" / "app" / "settings.py").is_file())
            self.assertEqual((folder / "answer.txt").read_text(), "read_retry_limit in app/settings.py")
            self.assertTrue((folder / "config" / "projects" / "run" / "s1" / "subagents" / "agent-a1.jsonl").is_file())
            self.assertFalse((home / "projects").exists())  # the host's folder is never used

    @unittest.skipUnless(hasattr(os, "mkfifo"), "needs named pipes")
    def test_keep_leaves_out_a_pipe_the_run_left_in_its_scratch_folder(self):
        def leaves_a_pipe(cmd, work, env, timeout, timing):
            out = claude_call(cmd, work, env, timeout, timing)
            os.mkfifo(Path(work).parent / "pipe")
            return out

        claude_call = run.run_claude
        with tempfile.TemporaryDirectory() as tmp:
            home, kept = Path(tmp) / "config", Path(tmp) / "kept"
            task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
            options = run_options(stub(tmp, SESSION_STUB), keep=str(kept))
            with unittest.mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(home)}), \
                    unittest.mock.patch.object(run, "run_claude", leaves_a_pipe):
                row = run.run_one(task, next(c for c in run.load_configs() if c["id"] == "plugin"), options)
            [folder] = list(kept.iterdir())
            self.assertEqual((row["passed"], (folder / "pipe").exists()), (True, False))
            self.assertTrue((folder / "work" / "app" / "settings.py").is_file())


class KeepCopy(unittest.TestCase):
    """A kept copy never holds a key and never stops the batch for what one run left behind."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.source, self.target = self.tmp / "run", self.tmp / "kept" / "run"
        (self.source / "work").mkdir(parents=True)
        (self.target.parent).mkdir()

    def test_a_read_only_file_holding_a_key_is_blanked_in_the_copy(self):
        secret = self.source / "work" / "object"
        secret.write_text("key sk-ant-FAKE123\n")
        secret.chmod(0o444)
        self.assertEqual(run.keep_copy(self.source, self.target), self.target)
        self.assertNotIn("sk-ant-FAKE123", (self.target / "work" / "object").read_text())

    @unittest.skipIf(sys.platform == "win32" or getattr(os, "geteuid", lambda: 1)() == 0,
                     "needs POSIX file modes, which root ignores")
    def test_a_folder_the_run_made_unreadable_is_still_copied(self):
        (self.source / "work" / "notes.md").write_text("notes\n")
        self.source.chmod(0)
        self.assertEqual(run.keep_copy(self.source, self.target), self.target)
        self.assertEqual((self.target / "work" / "notes.md").read_text(), "notes\n")

    @unittest.skipIf(sys.platform == "win32", "Windows has its own path limit")
    def test_a_path_too_long_for_the_copy_is_left_out_and_the_rest_is_kept(self):
        # A task's check can build a nested folder that fits under the run but not under the longer keep folder.
        source, limit = Path(os.path.realpath(self.source)), run.path_limit(self.tmp)
        (source / "work" / "notes.md").write_text("notes\n")
        deep = str(source / "work")
        while len(os.fsencode(deep)) + 207 <= limit - 5:  # long names keep the folder shallow on every system
            deep += "/" + "d" * 200
        os.makedirs(deep)
        Path(deep, "f" * (limit - 4 - len(os.fsencode(deep)))).write_text("x")
        self.assertEqual(run.keep_copy(source, self.target), self.target)
        self.assertEqual((self.target / "work" / "notes.md").read_text(), "notes\n")
        self.assertFalse([p for p in (self.target / "work").rglob("f*") if p.is_file()])

    @unittest.mock.patch.object(run, "KEEP_DEPTH", 5)
    def test_a_folder_too_deep_to_copy_is_left_out_and_the_rest_is_kept(self):
        (self.source / "work" / "notes.md").write_text("notes\n")
        deep = Path(self.source, "work", "a", "a", "a", "a", "a")
        deep.mkdir(parents=True)
        (deep / "f").write_text("x")
        self.assertEqual(run.keep_copy(self.source, self.target), self.target)
        self.assertEqual((self.target / "work" / "notes.md").read_text(), "notes\n")
        self.assertTrue(Path(self.target, "work", "a", "a", "a", "a").is_dir())
        self.assertFalse(Path(self.target, "work", "a", "a", "a", "a", "a").exists())

    @unittest.skipIf(sys.platform == "win32", "needs symlinks")
    def test_a_link_chain_the_system_cannot_follow_is_kept_and_the_keys_beside_it_are_blanked(self):
        # Each link adds a long name to the one before it, so following the last runs past the path limit.
        work = self.source / "work"
        (work / "notes.md").write_text("key sk-ant-FAKE123\n")
        for i in range(1, 26):
            os.symlink(f"c{i - 1}/" + "y" * 200, work / f"c{i}")
        self.assertEqual(run.keep_copy(self.source, self.target), self.target)
        self.assertTrue((self.target / "work" / "c25").is_symlink())
        self.assertNotIn("sk-ant-FAKE123", (self.target / "work" / "notes.md").read_text())

    def failing_copy(self, src: Path):
        """A copytree that copies everything, then reports `src` as the entry that failed."""
        copytree = shutil.copytree

        def partial(source, target, *args, **kw):
            copytree(source, target, *args, **kw)
            if Path(source) == self.source:
                raise shutil.Error([(str(src), str(target / "x"), "[Errno 2] No such file or directory")])

        return unittest.mock.patch.object(run.shutil, "copytree", partial)

    def test_a_file_gone_by_copy_time_drops_the_copy_with_its_keys_and_the_batch_goes_on(self):
        (self.source / "work" / "notes.md").write_text("key sk-ant-FAKE123\n")
        with self.failing_copy(self.source / "work" / "gone"):
            self.assertIsNone(run.keep_copy(self.source, self.target))
        self.assertFalse(self.target.exists())

    def test_a_failure_on_a_file_that_is_still_there_stops_the_batch_and_drops_the_copy(self):
        (self.source / "work" / "notes.md").write_text("key sk-ant-FAKE123\n")  # as on a full disk
        with self.failing_copy(self.source / "work" / "notes.md"), self.assertRaises(shutil.Error):
            run.keep_copy(self.source, self.target)
        self.assertFalse(self.target.exists())

    @unittest.skipIf(sys.platform == "win32" or getattr(os, "geteuid", lambda: 1)() == 0,
                     "needs POSIX file modes, which root ignores")
    def test_a_failed_copy_of_a_read_only_folder_is_still_removed(self):
        cache = self.source / "work" / "cache"
        cache.mkdir()
        (cache / "mod.go").write_text("key sk-ant-FAKE123\n")
        cache.chmod(0o555)
        self.addCleanup(cache.chmod, 0o700)
        with self.failing_copy(self.source / "work" / "gone"):
            self.assertIsNone(run.keep_copy(self.source, self.target))
        self.assertFalse(self.target.exists())

    @unittest.skipIf(sys.platform == "win32" or getattr(os, "geteuid", lambda: 1)() == 0,
                     "needs POSIX file modes, which root ignores")
    def test_a_keep_folder_that_cannot_be_written_stops_the_batch(self):
        self.target.parent.chmod(0o500)
        self.addCleanup(self.target.parent.chmod, 0o700)
        with self.assertRaises(OSError):
            run.keep_copy(self.source, self.target)


class Stopped(unittest.TestCase):
    """Once claude starts the run costs money: whatever stops it or the steps after it, its row is written and
    its scratch and session folders are removed."""

    def stop(self, error: type, *argv: str, **patches) -> tuple[list[dict], list[Path], list[Path]]:
        with tempfile.TemporaryDirectory() as tmp:
            home, scratch, out = Path(tmp) / "config", Path(tmp) / "scratch", Path(tmp) / "out.jsonl"
            runs = Path(tmp) / "runs"  # each run's own scratch folder is made here
            scratch.mkdir()
            (Path(tmp) / "read-only").mkdir(mode=0o500)  # the runner can see it but no run can be kept in it
            argv = tuple(a.replace("<tmp>", tmp) for a in argv)
            with unittest.mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(home), **AUTH}), \
                    unittest.mock.patch.object(tempfile, "tempdir", str(scratch)), \
                    unittest.mock.patch.object(run, "RUNS", runs), \
                    (unittest.mock.patch.multiple(run, **patches) if patches else contextlib.nullcontext()), \
                    self.assertRaises(error):
                run.main(["--tasks", "lookup-retry-limit", "--configs", "defaults", "--runs", "1", "--max-total", "3", "--no-warm",
                          "--claude", *stub(tmp, SESSION_STUB), "--out", str(out), *argv])
            rows = [json.loads(line) for line in out.read_text().splitlines()] if out.exists() else []
            sessions = list((home / "projects").iterdir()) if (home / "projects").exists() else []
            # The frozen plugin copy is made there too, and goes however the bench stops.
            return rows, list(scratch.iterdir()) + list(runs.iterdir()), sessions

    def test_an_interrupt_during_the_claude_call_writes_a_stopped_row_priced_from_its_transcripts_and_cleans_up(self):
        def interrupted(cmd, work, env, timeout, timing):
            """Ctrl-C mid-call, once the session has started, raised here since a real SIGINT that lands inside a
                finalizer of this long-lived process is ignored."""
            folder = Path(env["CLAUDE_CONFIG_DIR"]) / "projects" / env["CLAUDE_CODE_PROJECT_DIR_NAME"]
            (folder / "s1").mkdir(parents=True)
            usage = {"input_tokens": 0, "output_tokens": 20000}  # $0.10 on Haiku 4.5
            (folder / "s1.jsonl").write_text(json.dumps({"message": {"id": "m", "model": "claude-haiku-4-5",
                                                                     "usage": usage}}) + "\n")
            raise KeyboardInterrupt

        with unittest.mock.patch.object(run, "run_claude", interrupted):
            rows, scratch, sessions = self.stop(KeyboardInterrupt)
        # A SIGTERM reaches the run the same way, so neither is charged the whole budget.
        self.assertEqual([(r["grade"]["verdict"], r["exit_code"], r["cost_known"], r["cost_source"], r["total_cost_usd"])
                          for r in rows], [("stopped", None, False, "transcripts", 0.1)])
        self.assertIn("KeyboardInterrupt", rows[0]["grade"]["reason"])
        self.assertEqual((scratch, sessions), ([], []))

    def test_an_interrupt_while_grading_still_writes_the_row_and_cleans_up(self):
        rows, scratch, sessions = self.stop(KeyboardInterrupt, grade=unittest.mock.Mock(side_effect=KeyboardInterrupt))
        self.assertEqual([(r["grade"]["verdict"], r["total_cost_usd"], r["passed"]) for r in rows],
                         [("stopped", 0.01, False)])
        self.assertIn("KeyboardInterrupt", rows[0]["grade"]["reason"])
        self.assertEqual((scratch, sessions), ([], []))

    @unittest.skipIf(sys.platform == "win32" or getattr(os, "geteuid", lambda: 1)() == 0,
                     "needs POSIX file modes, which root ignores")
    def test_a_keep_folder_that_cannot_be_written_keeps_the_graded_row_and_cleans_up(self):
        rows, scratch, sessions = self.stop(OSError, "--keep", str(Path("<tmp>") / "read-only"))
        self.assertEqual([(r["grade"]["verdict"], r["total_cost_usd"], "kept" in r) for r in rows], [("pass", 0.01, False)])
        self.assertEqual((scratch, sessions), ([], []))


SECRET_STUB = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
key = "sk-ant-FAKE123"
folder = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / os.environ["CLAUDE_CODE_PROJECT_DIR_NAME"]
folder.mkdir(parents=True)
(folder / "s1.jsonl").write_bytes((json.dumps({"type": "assistant", "text": "transcript " + key}) + "\\n").encode("utf-8"))
Path("NOTES.md").write_bytes(("work file " + key + "\\n").encode("utf-8"))
print("stderr line " + key, file=sys.stderr)
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "answer " + key,
                  "total_cost_usd": 0.01, "modelUsage": {}}))
sys.exit(1)
'''


class Secrets(unittest.TestCase):
    """No file the bench writes holds an Anthropic key, nor the credential it was started with."""

    def test_a_key_in_the_answer_stderr_work_files_and_transcripts_is_saved_nowhere(self):
        token = "dummy-oauth-value-4242"
        with tempfile.TemporaryDirectory() as tmp:
            results, keep = Path(tmp) / "results", Path(tmp) / "keep"
            with unittest.mock.patch.dict("os.environ", {"CLAUDE_CODE_OAUTH_TOKEN": token}), \
                    unittest.mock.patch.object(run, "RUNS", Path(tmp) / "runs"):
                argv = ["--tasks", "lookup-retry-limit", "--configs", "defaults", "--max-total", "3",
                        "--claude", *stub(tmp, SECRET_STUB), "--out", str(results / "r.jsonl"), "--keep", str(keep)]
                self.assertEqual(run.main(argv), 2)  # the warm-up exits 1 too, and its row names the reply
                self.assertEqual(run.main([*argv, "--no-warm"]), 0)
            self.assertIn("[key]", (results / "r.jsonl.warm").read_text())
            row = json.loads((results / "r.jsonl").read_text())
            self.assertEqual((row["exit_code"], row["answer"], row["final_answer"]["files"]["NOTES.md"]),
                             (1, "answer [key]", "work file [key]\n"))
            self.assertIn("stderr line [key]", row["stderr"])
            saved = [p for p in Path(tmp).rglob("*") if p.is_file() and p.name != "stub.py"]
            self.assertTrue(any("transcripts" in p.parts for p in saved) and any("keep" in p.parts for p in saved))
            for path in saved:
                with self.subTest(path=path.relative_to(tmp)):
                    data = path.read_bytes()
                    self.assertNotIn(b"sk-ant-", data)
                    self.assertNotIn(token.encode(), data)

    def test_a_key_anywhere_in_a_row_is_blanked_and_a_row_without_one_is_written_as_before(self):
        with tempfile.TemporaryDirectory() as tmp:
            plain, keyed = Path(tmp) / "plain.jsonl", Path(tmp) / "keyed.jsonl"
            row = full_row()
            rowfile.append(plain, row)
            self.assertEqual(plain.read_text(encoding="utf-8"), json.dumps(row, sort_keys=True) + "\n")
            rowfile.append(keyed, {"a": ["x sk-ant-FAKE123 y", {"b": "sk-ant-FAKE456"}], "sk-ant-FAKE789": 1})
            self.assertEqual(json.loads(keyed.read_text()), {"a": ["x [key] y", {"b": "[key]"}], "[key]": 1})


class SuiteCoverage(unittest.TestCase):
    """Every task class and baseline the suite claims to cover is there and can't be passed by gaming."""

    def test_every_task_class_has_two_tasks_except_operations_and_redo(self):
        tasks = run.load_tasks()
        for cls in run.CLASSES:
            least = 1 if cls in ("operations", "redo") else 2
            self.assertGreaterEqual(sum(t["class"] == cls for t in tasks), least, cls)

    def test_work_dir_code_cannot_exit_the_check_with_success(self):
        with tempfile.TemporaryDirectory() as tmp:
            task, work = shipped_repo("rootcause-cart", tmp)
            (work / "cart.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
            self.assertFalse(task_check(task, work))
            task, work = shipped_repo("cross-retry-setting", Path(tmp) / "b")
            (work / "json.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
            self.assertFalse(task_check(task, work))
        for task_id, module in (("bugfix-median", "stats"), ("bugfix-pagination", "pages"),
                                ("impl-parse-duration", "durations"), ("impl-slugify", "text_utils")):
            with self.subTest(task=task_id), tempfile.TemporaryDirectory() as tmp:
                task, work = shipped_repo(task_id, tmp)
                (work / f"{module}.py").write_text("import sys\nsys.exit(0)\n", encoding="utf-8")
                self.assertFalse(task_check(task, work))

    def test_the_configuration_ids_are_exactly_the_shipped_ones(self):
        self.assertEqual(sorted(c["id"] for c in run.load_configs()),
                         ["defaults", "defaults-plain", "haiku-high", "haiku-medium", "opus-high", "plugin", "plugin-held",
                          "plugin-plain", "sonnet-medium"])


LIMIT_STUB = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
calls = Path(os.environ["STUB_CALLS"])
n = int(calls.read_text()) if calls.exists() else 0
calls.write_text(str(n + 1))
if n < int(os.environ["STUB_LIMITED"]):
    print(json.dumps({"type": "result", "is_error": True, "subtype": "error_during_execution", "api_error_status": 429,
                      "result": "API Error: 429 rate limit reached",
                      "total_cost_usd": float(os.environ.get("STUB_LIMIT_COST", "0.001")), "modelUsage": {}}))
    sys.exit(1)
Path("ANSWER.json").write_text('{"file": "app/settings.py", "function": "read_retry_limit"}')
print(json.dumps({"type": "result", "is_error": False, "subtype": "success", "api_error_status": None, "total_cost_usd": 0.01,
                  "result": "read_retry_limit in app/settings.py; a rate limit design is off topic", "modelUsage": {}}))
'''


COST_STUB = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
store = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "plugins" / "store"
store.mkdir(parents=True)
(store / "model-router_inline-1.json").write_text(json.dumps({"usage:2026-12-23": {"agents": {
    "model-router:implementer": {"calls": 1, "changed": 1, "levels": {"standard": 1}},
    "model-router:verifier": {"calls": 1, "changed": 0, "levels": {"lookup": 1}}}, "redos": {}}}))
folder = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / os.environ["CLAUDE_CODE_PROJECT_DIR_NAME"]
sub = folder / "s1" / "subagents"
sub.mkdir(parents=True)
def spent(path, mid, tokens):
    path.write_text(json.dumps({"type": "assistant", "message": {"id": mid, "model": "claude-haiku-4-5", "usage": {"output_tokens": tokens}}}))
spent(folder / "s1.jsonl", "m0", 6000)
for agent, kind, tokens in (("a1", "implementer", 14000), ("a2", "verifier", 2000)):
    (sub / f"agent-{agent}.meta.json").write_text(json.dumps({"agentType": f"model-router:{kind}"}))
    spent(sub / f"agent-{agent}.jsonl", agent, tokens)
import time
time.sleep(0.3)  # Claude Code's own duration_ms can leave time out
Path("ANSWER.json").write_text('{"file": "app/settings.py", "function": "read_retry_limit"}')
print(json.dumps({"type": "result", "result": "read_retry_limit in app/settings.py", "total_cost_usd": 0.11, "modelUsage": {},
                  "duration_ms": 1}))
'''


class TranscriptSpend(unittest.TestCase):
    """Each transcript priced on its own: the main loop against each subagent."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "projects" / "run"
        (self.folder / "s1" / "subagents").mkdir(parents=True)

    def write(self, path, mid, usage, model="claude-haiku-4-5"):
        line = {"type": "assistant", "message": {"id": mid, "model": model, "usage": usage}}
        path.write_text(json.dumps(line) + "\n" + json.dumps(line) + "\n", encoding="utf-8")

    def test_main_and_each_subagent_are_priced_apart_with_both_cache_write_lengths(self):
        self.write(self.folder / "s1.jsonl", "m1", {"input_tokens": 0, "output_tokens": 1000000})
        # Haiku 4.5: 600,000 tokens of five-minute writes at $1.25 and 400,000 of one-hour writes at $2 a million.
        self.write(self.folder / "s1" / "subagents" / "agent-a1.jsonl", "m2",
                   {"cache_creation_input_tokens": 1000000,
                    "cache_creation": {"ephemeral_5m_input_tokens": 600000, "ephemeral_1h_input_tokens": 400000}})
        spend = run.transcript_spend(self.folder)
        self.assertAlmostEqual(spend["main"], 5.0)
        self.assertEqual(list(spend["agents"]), ["a1"])
        self.assertAlmostEqual(spend["agents"]["a1"], 1.55)
        self.assertAlmostEqual(run.transcript_cost(self.folder), 6.55)
        self.assertIsNone(run.transcript_spend(self.folder / "none"))

    def test_the_split_keeps_the_run_total_and_names_each_agent_by_type(self):
        priced = {"main": 5.0, "agents": {"a1": 1.55, "a2": 0.45}}
        types = {"a1": "general-purpose", "a2": "general-purpose"}
        got = run.spend_by_agent(types, priced)
        # `main` is priced from its own transcript; the run's total stays as reported and the gap is its own figure.
        self.assertEqual(got, {"general-purpose": 2.0, "main": 5.0})
        self.assertAlmostEqual(run.cost_gap(got, 6.6), -0.4)
        self.assertIsNone(run.cost_gap(got, None))
        self.assertEqual(run.spend_by_agent({}, priced), {"unknown": 2.0, "main": 5.0})  # no file names their type

    def test_parts_that_add_up_to_more_than_the_total_are_kept_and_the_gap_goes_negative(self):
        # The old split clamped main at 0 and hid a pricing gap in it; now main is its own transcript's price.
        priced = {"main": 3.0, "agents": {"a1": 4.0}}
        got = run.spend_by_agent({"a1": "general-purpose"}, priced)
        self.assertEqual(got, {"general-purpose": 4.0, "main": 3.0})
        self.assertAlmostEqual(run.cost_gap(got, 5.0), -2.0)
        row = Recorder().row({"total_cost_usd": 5.0}, transcript_spend=priced, agent_types={"a1": "general-purpose"})
        self.assertAlmostEqual(row["agent_cost_gap_usd"], -2.0)
        self.assertEqual(row["total_cost_usd"], 5.0)

    def test_a_message_in_the_main_and_a_subagent_transcript_is_priced_in_each_and_the_overlap_is_the_gap(self):
        usage = {"input_tokens": 0, "output_tokens": 1000000}
        self.write(self.folder / "s1.jsonl", "same", usage)
        self.write(self.folder / "s1" / "subagents" / "agent-a1.jsonl", "same", usage)
        spend = run.transcript_spend(self.folder)
        self.assertAlmostEqual(spend["main"], 5.0)
        self.assertAlmostEqual(spend["agents"]["a1"], 5.0)
        self.assertAlmostEqual(spend["overlap"], 5.0)
        self.assertAlmostEqual(run.transcript_cost(self.folder), 5.0)
        row = Recorder().row({"total_cost_usd": 5.0}, transcript_spend=spend, agent_types={"a1": "general-purpose"})
        self.assertEqual(row["agent_costs"], {"general-purpose": 5.0, "main": 5.0})
        self.assertAlmostEqual(row["agent_cost_gap_usd"], -5.0)

    def test_a_row_of_an_arm_without_the_plugin_gets_its_split_from_the_transcripts(self):
        facts = {"transcript_spend": {"main": 0.1, "agents": {"a1": 0.3}}, "agent_types": {"a1": "general-purpose"}}
        row = Recorder().row({"total_cost_usd": 0.4}, **facts)
        self.assertEqual(row["agent_costs"], {"general-purpose": 0.3, "main": 0.1})
        self.assertIsNone(Recorder().row({"total_cost_usd": 0.4})["agent_costs"])


STAMP = 1797508800  # 2026-12-17T12:00:00Z


def stamped(path: Path, *entries: tuple) -> None:
    """A transcript of (seconds, entry) pairs, each entry stamped that many seconds after a fixed start."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps({**entry, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(STAMP + int(at)))
                         + f".{round((at % 1) * 1000):03d}Z"}) for at, entry in entries]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def said(role: str, *blocks: dict, text: str | None = None) -> dict:
    """A transcript message: `text` as its whole content, or content blocks."""
    return {"type": role, "message": {"role": role, "content": text if text is not None else list(blocks)}}


WAKE = {"type": "tool_use", "id": "w1", "name": "ScheduleWakeup",
        "input": {"delaySeconds": 1800, "prompt": "check on the agents", "reason": "fallback"}}
ANSWERED = {"type": "tool_result", "tool_use_id": "w1", "content": "Next wakeup scheduled"}
FIRED = said("user", text="check on the agents")


class WakeupWait(unittest.TestCase):
    """The wakeups a run set and cancelled, and the time it sat idle until one fired, read from its transcripts."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "projects" / "run"

    def wait(self, end: float | None = None):
        return run.wakeups(self.folder, None if end is None else STAMP + end)["wakeup_wait_ms"]

    def main(self, *entries):
        stamped(self.folder / "s1.jsonl", (0, said("user", text="do the task")), (5, said("assistant", WAKE)),
                (5.1, said("user", ANSWERED)), *entries)

    def test_the_wait_runs_from_the_last_entry_to_the_wakeups_prompt(self):
        self.main((40, said("assistant", {"type": "text", "text": "Done."})),
                  (40.5, {"type": "system", "subtype": "stop_hook_summary"}),
                  (1840, {"type": "queue-operation", "operation": "enqueue"}), (1840.2, FIRED),
                  (1842, said("assistant", {"type": "text", "text": "Nothing left to wait for."})))
        self.assertEqual(self.wait(), 1799700)

    def test_a_subagent_that_wrote_later_shortens_the_wait(self):
        self.main((40, said("assistant", {"type": "text", "text": "Done."})), (1840, FIRED))
        stamped(self.folder / "s1" / "subagents" / "agent-a1.jsonl", (6, said("user", text="brief")),
                (100, said("assistant", {"type": "text", "text": "report"})))
        self.assertEqual(self.wait(), 1740000)

    def test_a_wakeup_that_fires_while_an_agent_or_a_tool_runs_counts_nothing(self):
        call = {"type": "tool_use", "id": "b1", "name": "Bash", "input": {"command": "sleep 2000"}}
        self.main((40, said("assistant", {"type": "text", "text": "Waiting."})), (1840, FIRED))
        stamped(self.folder / "s1" / "subagents" / "agent-a1.jsonl", (6, said("user", text="brief")),
                (30, said("assistant", call)))
        self.assertEqual(self.wait(), 0)
        self.main((40, said("assistant", call)), (1840, FIRED))
        (self.folder / "s1" / "subagents" / "agent-a1.jsonl").unlink()
        self.assertEqual(self.wait(), 0)

    def test_a_cancelled_wakeup_counts_nothing_even_at_the_end_of_the_run(self):
        stop = {"type": "tool_use", "id": "w2", "name": "ScheduleWakeup", "input": {"stop": True}}
        self.main((20, said("assistant", stop)), (20.1, said("user", {"type": "tool_result", "tool_use_id": "w2",
                                                                      "content": "Loop stopped"})),
                  (40, said("assistant", {"type": "text", "text": "Done."})))
        self.assertEqual(self.wait(2400), 0)

    def test_a_run_stopped_with_its_wakeup_pending_counts_the_tail(self):
        self.main((40, said("assistant", {"type": "text", "text": "Done."})))
        self.assertEqual(self.wait(2400), 2360000)
        self.assertEqual(self.wait(), 0)

    def test_a_pending_wakeup_counts_no_tail_while_an_agent_still_works(self):
        call = {"type": "tool_use", "id": "b1", "name": "Bash", "input": {"command": "sleep 2000"}}
        self.main((40, said("assistant", {"type": "text", "text": "Done."})))
        stamped(self.folder / "s1" / "subagents" / "agent-a1.jsonl", (6, said("user", text="brief")),
                (30, said("assistant", call)))
        self.assertEqual(self.wait(2400), 0)

    def test_a_wakeup_that_fired_leaves_no_tail(self):
        self.main((40, said("assistant", {"type": "text", "text": "Done."})), (1840, FIRED),
                  (1842, said("assistant", {"type": "text", "text": "Nothing left."})))
        self.assertEqual(self.wait(2400), 1800000)

    def test_each_fired_wakeup_counts_and_a_prompt_no_wakeup_set_does_not(self):
        self.main((40, said("assistant", {"type": "text", "text": "Done."})), (1840, FIRED),
                  (1841, said("assistant", WAKE)), (1841.5, said("user", ANSWERED)),
                  (1842, said("assistant", {"type": "text", "text": "Again."})), (2042, FIRED),
                  (2043, said("assistant", {"type": "text", "text": "Done."})),
                  (2100, said("user", text="something else")))
        self.assertEqual(self.wait(), 1800000 + 200000)

    def test_no_transcript_is_unknown_and_one_with_no_wakeup_is_zero(self):
        self.assertEqual(run.wakeups(self.folder), dict.fromkeys(("wakeup_wait_ms", "wakeups_set", "wakeups_cancelled")))
        stamped(self.folder / "s1.jsonl", (0, said("user", text="do the task")),
                (9, said("assistant", {"type": "text", "text": "Done."})))
        (self.folder / "s1.jsonl").write_text("not json\n[1]\n" + (self.folder / "s1.jsonl").read_text())
        self.assertEqual(run.wakeups(self.folder), {"wakeup_wait_ms": 0, "wakeups_set": 0, "wakeups_cancelled": 0})

    def test_the_counts_name_each_wakeup_set_and_each_one_stopped_before_it_fired(self):
        stop = {"type": "tool_use", "id": "w2", "name": "ScheduleWakeup", "input": {"stop": True}}
        self.main((20, said("assistant", stop)), (30, said("assistant", WAKE)), (40, said("assistant", stop)),
                  (50, said("assistant", WAKE)), (1850, FIRED), (1860, said("assistant", stop)))
        facts = run.wakeups(self.folder)
        self.assertEqual((facts["wakeups_set"], facts["wakeups_cancelled"]), (3, 2))

    def test_a_marked_transcript_finds_a_fired_wakeup_by_its_marker_alone(self):
        marked = dict(said("user", text="a reworded prompt"), wakeupSource="loop_wakeup")
        self.main((40, said("assistant", {"type": "text", "text": "Done."})), (1840, marked),
                  (1842, said("assistant", {"type": "text", "text": "Nothing left."})),
                  (1900, said("user", text="check on the agents")))
        self.assertEqual(self.wait(), 1800000)

    def test_a_row_records_the_wait_and_a_run_with_no_transcripts_records_none(self):
        facts = {"wakeup_wait_ms": 1500, "wakeups_set": 2, "wakeups_cancelled": 1}
        self.assertEqual({k: Recorder().row({}, **facts)[k] for k in facts}, facts)
        self.assertEqual({k: Recorder().row({})[k] for k in facts}, dict.fromkeys(facts))

    def test_a_run_records_the_wait_its_transcripts_show(self):
        main = [(0, said("user", text="do the task")), (5, said("assistant", WAKE)), (5.1, said("user", ANSWERED)),
                (40, said("assistant", {"type": "text", "text": "Done."})), (100, FIRED)]
        source = SESSION_STUB.replace('(folder / "s1.jsonl").write_text("{}")',
                                      f'(folder / "s1.jsonl").write_text({self.lines(main)!r})')
        with tempfile.TemporaryDirectory() as tmp:
            task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
            with unittest.mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(Path(tmp) / "config")}):
                row = run.run_one(task, next(c for c in run.load_configs() if c["id"] == "defaults"),
                                  run_options(stub(tmp, source)))
        self.assertEqual((row["wakeup_wait_ms"], row["wakeups_set"], row["wakeups_cancelled"]), (60000, 1, 0))

    def lines(self, entries):
        stamped(self.folder / "x.jsonl", *entries)
        text = (self.folder / "x.jsonl").read_text(encoding="utf-8")
        (self.folder / "x.jsonl").unlink()
        return text

    def test_the_published_rows_carry_the_wakeups_their_kept_transcripts_give(self):
        waited, unknown, lacking, kept = {}, [], [], {}
        for path in sorted((ROOT / "bench" / "results").glob("*.jsonl")):
            for row in map(json.loads, path.read_text(encoding="utf-8").splitlines()):
                set_one = bool(row.get("wakeups_set"))
                made, stopped = kept.get(row["config"], (0, 0))
                kept[row["config"]] = (made + set_one, stopped + (set_one and bool(row.get("wakeups_cancelled"))))
                if {"wakeup_wait_ms", "wakeups_set", "wakeups_cancelled"} - row.keys():
                    lacking.append((path.name, row["config"], row["task"]))
                elif row["wakeup_wait_ms"] is None:
                    unknown.append((row["batch"], row["config"], row["task"]))
                elif row["wakeup_wait_ms"]:
                    runs, ms = waited.get(row["config"], (0, 0))
                    waited[row["config"]] = (runs + 1, ms + row["wakeup_wait_ms"])
        self.assertEqual(lacking, [])
        self.assertEqual({c: (n, round(ms / 1000)) for c, (n, ms) in waited.items()},
                         {"defaults": (4, 5521), "haiku-medium": (5, 6076), "plugin": (12, 15201),
                          "plugin-held": (6, 8038), "sonnet-medium": (4, 6220)})
        self.assertEqual(kept, {"plugin": (12, 0), "defaults": (8, 4), "plugin-held": (11, 5), "sonnet-medium": (8, 4),
                                "haiku-medium": (7, 1)})
        self.assertEqual(sorted(unknown), [("r1", "sonnet-medium", "security-tar-symlink-chain"),
                                           ("r4", "haiku-medium", "security-tar-symlink-chain"),
                                           ("r4", "sonnet-medium", "security-tar-symlink-chain")])


class BeyondPassOrFail(unittest.TestCase):
    """Change size, broken neighbours and silent wrong answers, none of which a pass rate shows."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.repo = self.dir / "repo"
        self.repo.mkdir()
        (self.repo / "lib.py").write_text("def one():\n    return 1\n\n\ndef two():\n    return 2\n", encoding="utf-8")
        (self.repo / "test_one.py").write_text("import unittest, lib\n\n\nclass T(unittest.TestCase):\n"
                                               "    def test(self):\n        self.assertEqual(lib.one(), 1)\n", encoding="utf-8")
        (self.repo / "test_two.py").write_text("import unittest, lib\n\n\nclass T(unittest.TestCase):\n"
                                               "    def test(self):\n        self.assertEqual(lib.two(), 2)\n", encoding="utf-8")
        quality._BEFORE.clear()

    def outcomes(self, lib, brief="Fix one(); test_one.py shows it."):
        work = self.dir / "work"
        shutil.rmtree(work, ignore_errors=True)
        shutil.copytree(self.repo, work)
        (work / "lib.py").write_text(lib, encoding="utf-8")
        scratch = self.dir / "scratch"
        shutil.rmtree(scratch, ignore_errors=True)
        scratch.mkdir()
        return quality.test_outcomes(self.repo, work, brief, scratch, [], dict(os.environ))

    def test_a_pass_that_breaks_another_shipped_test_is_listed(self):
        good = self.outcomes("def one():\n    return 1\n\n\ndef two():\n    return 2\n")
        self.assertEqual(good, {"tests_broken": [], "visible_pass": True})
        broke = self.outcomes("def one():\n    return 1\n\n\ndef two():\n    return 3\n")
        self.assertEqual(broke, {"tests_broken": ["test_two.py"], "visible_pass": True})

    def test_a_failing_named_test_is_visible_and_an_edited_test_cannot_pass_for_the_run(self):
        work = self.dir / "work"
        got = self.outcomes("def one():\n    return 5\n\n\ndef two():\n    return 2\n")
        self.assertEqual(got, {"tests_broken": [], "visible_pass": False})
        # The run replaced the named test with one that would pass; the shipped copy goes over it.
        (work / "test_one.py").write_text("import unittest\n\n\nclass T(unittest.TestCase):\n    def test(self):\n"
                                          "        self.assertTrue(True)\n", encoding="utf-8")
        edited = self.dir / "edited"
        shutil.copytree(work, edited)
        self.assertEqual(quality._run(edited, ["test_one.py"], [], dict(os.environ), time.monotonic() + 60),
                         {"test_one.py": True})  # without the overlay it passes
        scratch = self.dir / "again"
        scratch.mkdir()
        again = quality.test_outcomes(self.repo, work, "test_one.py", scratch, [], dict(os.environ))
        self.assertFalse(again["visible_pass"])
        self.assertEqual(quality.named_in(quality.shipped_tests(self.repo), "see test_two.py"), ["test_two.py"])

    def test_a_task_that_ships_no_test_has_no_outcomes(self):
        empty = self.dir / "none"
        empty.mkdir()
        (empty / "a.py").write_text("x = 1\n", encoding="utf-8")
        self.assertIsNone(quality.test_outcomes(empty, empty, "x", self.dir / "s", [], {}))

    def test_diff_stats_count_lines_files_and_the_ones_outside_the_scope(self):
        final = {"files": {"lib.py": "def one():\n    return 1\n\n\ndef two():\n    return 3\n", "notes.md": "a\nb\n"},
                 "removed": ["test_two.py"], "omitted": ["big.bin"]}
        got = quality.diff_stats(self.repo, final, ["lib.py"])
        # `big.bin` isn't in repo/, so the omitted file counts as added.
        self.assertEqual((got["lines"], got["files_changed"], got["files_added"], got["files_removed"], got["omitted"]),
                         (2 + 2 + 6, 1, 2, 1, 1))
        self.assertEqual(got["outside_scope"], ["big.bin", "notes.md", "test_two.py"])
        self.assertIsNone(quality.diff_stats(self.repo, final)["outside_scope"])

    def test_a_file_left_out_of_the_row_counts_as_changed_with_its_lines_counted_from_the_work_dir(self):
        work = self.dir / "work"
        work.mkdir()
        (work / "lib.py").write_text("def one():\n    return 1\n\n\ndef two():\n    return 2\n" + "x = 1\n" * 30_000, encoding="utf-8")
        (work / "new.dat").write_bytes(b"a\nb\nc\n")
        got = quality.diff_stats(self.repo, {"files": {}, "removed": [], "omitted": ["lib.py", "new.dat", "gone.bin"]},
                                 ["lib.py"], work)
        self.assertEqual((got["files_changed"], got["files_added"], got["omitted"]), (1, 2, 3))
        self.assertEqual(got["lines"], 30_000 + 3)  # a repeated line counts as often as it was added
        self.assertEqual(got["outside_scope"], ["gone.bin", "new.dat"])

    @unittest.skipIf(sys.platform == "win32", "needs symlinks")
    def test_a_symlink_in_the_work_dir_adds_no_lines_from_its_target(self):
        work, outside = self.dir / "work", self.dir / "outside"
        work.mkdir()
        outside.mkdir()
        (outside / "words").write_text("w\n" * 500, encoding="utf-8")
        (work / "notes.txt").symlink_to(outside / "words")
        (work / "linked").symlink_to(outside, target_is_directory=True)
        got = quality.diff_stats(self.repo, {"files": {}, "removed": [], "omitted": ["notes.txt", "linked/words"]}, None, work)
        self.assertEqual(got["lines"], 0)

    def test_a_changed_line_that_starts_with_dashes_or_pluses_is_counted(self):
        (self.repo / "doc.md").write_text("intro\n--- rule\nend\n", encoding="utf-8")
        got = quality.diff_stats(self.repo, {"files": {"doc.md": "intro\n+++ rule\nend\n"}, "removed": [], "omitted": []})
        self.assertEqual(got["lines"], 2)

    def test_only_test_files_are_matched_by_name(self):
        for name in ("testing.py", "latest.py", "contest.py", "conftest.py", "tests.py"):
            (self.repo / name).write_text("x = 1\n", encoding="utf-8")
        (self.repo / "lib_test.py").write_text("x = 1\n", encoding="utf-8")
        self.assertEqual(quality.shipped_tests(self.repo), ["lib_test.py", "test_one.py", "test_two.py"])

    def test_a_real_task_repo_has_its_tests_found_run_and_left_unbroken_by_its_own_files(self):
        task = next(t for t in run.load_tasks() if t["id"] == "bugfix-pagination")
        shipped = task["dir"] / "repo"
        self.assertEqual(quality.shipped_tests(shipped), ["test_pages.py"])
        work = self.dir / "real-work"
        shutil.copytree(shipped, work)
        scratch = self.dir / "real-scratch"
        scratch.mkdir()
        got = quality.test_outcomes(shipped, work, task["brief"], scratch, [], dict(os.environ))
        self.assertEqual(got["tests_broken"], [])
        self.assertIsNotNone(got["visible_pass"])

    def test_shipped_tests_stop_at_the_total_time_cap_and_the_row_keeps_the_error(self):
        task = {"id": "t", "dir": self.dir, "brief": "test_one.py"}
        work = self.dir / "work"
        shutil.copytree(self.repo, work)
        with unittest.mock.patch.object(quality, "TOTAL_TIMEOUT", -1):
            with self.assertRaises(TimeoutError):
                quality.test_outcomes(self.repo, work, "x", self.dir / "cap", [], dict(os.environ))
        with unittest.mock.patch.object(quality, "test_outcomes", side_effect=TimeoutError("cap")):
            out = run.run_quality(task, work, {"files": {}, "removed": [], "omitted": []}, run.Grade("pass", "", "x"), None)
        self.assertEqual(out["quality_error"], "TimeoutError: cap")
        self.assertIsNone(out["tests_broken"])

    def test_silent_wrong_is_a_failed_run_whose_named_tests_pass(self):
        task = {"id": "t", "dir": self.dir, "brief": "Fix one(); test_one.py shows it."}
        (self.dir / "repo").mkdir(exist_ok=True)
        final = {"files": {}, "removed": [], "omitted": []}
        for named_pass, passed, want in ((True, False, True), (False, False, False), (True, True, False)):
            with self.subTest(named_pass=named_pass, passed=passed), \
                    unittest.mock.patch.object(quality, "test_outcomes",
                                               return_value={"tests_broken": [], "visible_pass": named_pass}):
                grade = run.Grade("pass" if passed else "fail", "", "x")
                out = run.run_quality(task, self.dir / "work", final, grade, None)
                self.assertEqual(out["silent_wrong"], want)
        self.assertIsNone(run.run_quality(task, self.dir / "work", final, run.Grade("fail", "", "x"), "timeout")["tests_broken"])


class AgentCosts(unittest.TestCase):
    def test_a_router_run_records_its_spend_by_agent_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            claude = stub(tmp, COST_STUB)
            task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
            options = run_options(claude)
            with unittest.mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(Path(tmp) / "config")}):
                row = run.run_one(task, next(c for c in run.load_configs() if c["id"] == "plugin"), options)
        self.assertEqual(row["agent_costs"], {"model-router:implementer": 0.07, "model-router:verifier": 0.01,
                                              "main": 0.03})
        self.assertEqual(row["duration_ms"], 1)
        self.assertGreaterEqual(row["wall_ms"], 300)  # the runner's own clock around the claude process
        self.assertEqual(row["routed"], [{"agent": "model-router:implementer", "level": "standard"},
                                         {"agent": "model-router:verifier", "level": "lookup"}])

    def test_the_routers_record_is_read_before_the_work_dir_code_runs(self):
        def rewrite(check, work, answer, timeout=120):
            for path in (work.parent / "config" / "plugins" / "store").iterdir():
                path.write_text("{}", encoding="utf-8")
            return run.Grade("pass", "", "0" * 16)

        with tempfile.TemporaryDirectory() as tmp:
            claude = stub(tmp, COST_STUB)
            task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
            options = run_options(claude)
            with unittest.mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(Path(tmp) / "config")}), \
                    unittest.mock.patch.object(run, "grade", rewrite):
                row = run.run_one(task, next(c for c in run.load_configs() if c["id"] == "plugin"), options)
        self.assertEqual(len(row["routed"]), 2)


class Limits(unittest.TestCase):
    """A rate, session or weekly limit pauses the bench and retries the run; it is never recorded as a failed task."""

    def bench(self, limited: int, cost: str = "0.001", *spend: str) -> tuple[int, list[dict], list[dict], list[float]]:
        with tempfile.TemporaryDirectory() as tmp:
            claude = stub(tmp, LIMIT_STUB)
            out = Path(tmp) / "out.jsonl"
            env = {"STUB_CALLS": str(Path(tmp) / "calls"), "STUB_LIMITED": str(limited), "STUB_LIMIT_COST": cost}
            pauses: list[float] = []
            with unittest.mock.patch.dict("os.environ", {**env, **AUTH}), \
                    unittest.mock.patch.object(run.time, "sleep", pauses.append):
                code = run.main(["--tasks", "lookup-retry-limit", "--configs", "defaults", "--runs", "1",
                                 "--max-total", "3", "--no-warm", *spend, "--claude", *claude, "--out", str(out)])
            read = lambda p: [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []  # noqa: E731
            self.assertEqual(sorted(p.name for p in Path(tmp).glob("*.jsonl")), ["out.jsonl"] if out.exists() else [])
            # subprocess also calls time.sleep in short steps while it waits on a slow child.
            return code, read(out), read(Path(tmp) / "limited" / "out.jsonl"), [p for p in pauses if p >= run.LIMIT_PAUSE]

    def test_a_limited_run_pauses_and_is_retried(self):
        code, rows, limited, pauses = self.bench(limited=2)
        self.assertEqual(code, 0)
        self.assertEqual([r["passed"] for r in rows], [True])
        self.assertEqual([r["api_error_status"] for r in limited], [429, 429])
        self.assertEqual(len(pauses), 2)
        self.assertLess(pauses[0], pauses[1])

    def test_a_limit_that_does_not_lift_stops_the_bench_cleanly(self):
        code, rows, limited, pauses = self.bench(limited=99)
        self.assertEqual(code, 2)
        self.assertEqual(rows, [])
        self.assertEqual(len(limited), run.LIMIT_RETRIES + 1)

    def test_the_messages_of_a_retried_run_name_what_its_reason_covers(self):
        for reason, met in (("limit", "a rate, session or weekly limit, an overload or another error that clears on a retry"),
                            ("network", "a network failure")):
            with self.subTest(reason=reason), unittest.mock.patch("sys.stderr", new_callable=io.StringIO) as err, \
                    unittest.mock.patch.object(run, "refusal", return_value=reason):
                self.assertEqual(self.bench(limited=99)[0], 2)
            self.assertEqual(err.getvalue().count(f"lookup-retry-limit defaults met {met}; pausing"), run.LIMIT_RETRIES)
            self.assertIn(f"stopped: lookup-retry-limit defaults still met {met} after {run.LIMIT_RETRIES} pauses, $",
                          err.getvalue())

    def test_a_retry_never_starts_past_the_total_cap(self):
        code, rows, limited, pauses = self.bench(99, "0.5", "--budget", "0.5", "--max-total", "1")
        self.assertEqual((code, rows), (1, []))
        self.assertLessEqual(sum(r["total_cost_usd"] for r in limited), 1)
        self.assertEqual(len(limited), 1)

    def test_a_server_error_status_is_a_limit_whatever_was_spent(self):
        spent = {"is_error": True, "exit_code": 1, "stderr": "", "answer": "", "subtype": "success", "total_cost_usd": 0.41}
        for status in (500, 502, 503, 504, 529, 599):
            self.assertEqual(run.refusal(dict(spent, api_error_status=status)), "limit", status)
        for status in (None, 400, 404, 499, 600):  # a model's own failure or a rejected request is not one
            self.assertIsNone(run.refusal(dict(spent, api_error_status=status)), status)
        self.assertIsNone(run.refusal(dict(spent, api_error_status=503, is_error=False, exit_code=0)))

    def test_a_lost_network_is_retried_like_a_limit(self):
        # The answers Claude Code gave during the 2026-11-22 outage, plus a dropped connection.
        for answer in ("API Error: Can't reach the API server — check your internet or DNS (ENOTFOUND)",
                       "API Error: No internet route — check your connection or VPN (ENETUNREACH)",
                       "Connection lost"):
            row = {"is_error": True, "exit_code": 1, "api_error_status": None, "stderr": "", "answer": answer}
            self.assertEqual(run.refusal(row), "network", answer)
        self.assertEqual(run.refusal({"is_error": True, "exit_code": 1, "api_error_status": 429, "stderr": "",
                                      "answer": ""}), "limit")
        for row in ({"is_error": True, "exit_code": 1, "api_error_status": None, "stderr": "",
                     "answer": "The fix fails: socket code raises ENOTFOUND when DNS is down."},
                    {"is_error": False, "exit_code": 0, "api_error_status": None, "stderr": "",
                     "answer": "Connection lost errors come from the retry wrapper."}):
            self.assertIsNone(run.refusal(row), row["answer"])

    def test_an_answer_about_rate_limits_is_not_a_limit(self):
        self.assertIsNone(run.refusal({"is_error": False, "api_error_status": None, "stderr": "",
                                       "answer": "Use a token bucket rate limiter; on the usage limit, return 429."}))
        # An errored run whose task text talks about limits failed the task; it wasn't refused by the API.
        for answer in ("Draft: a token bucket rate limiter keyed per client, 429 when over.",
                       "Too many requests hit the cache; the overloaded node needs a usage limit."):
            self.assertIsNone(run.refusal({"is_error": True, "exit_code": 1, "api_error_status": None,
                                           "stderr": "", "answer": answer}), answer)

    @unittest.skipUnless(shutil.which("git"), "needs git")
    def test_the_bench_s_own_results_do_not_make_the_code_dirty(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (repo / "bench" / "results").mkdir(parents=True)
            (repo / "bench" / "run.py").write_text("x = 1\n", encoding="utf-8")
            subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
            subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm",
                            "base"], check=True)
            with unittest.mock.patch.object(run, "ROOT", repo):
                (repo / "bench" / "results" / "m6-lookup.jsonl").write_text("{}\n", encoding="utf-8")
                self.assertFalse(run._git_dirty())
                (repo / "bench" / "run.py").write_text("x = 2\n", encoding="utf-8")
                self.assertTrue(run._git_dirty())

    def test_the_messages_claude_code_prints_for_a_limit_are_limits(self):
        # https://code.claude.com/docs/en/errors.md, the usage-limit and server-error rows.
        for answer in ("API Error: Repeated 529 Overloaded errors", "Request rejected (429)",
                       "Server is temporarily limiting requests", "You've hit your session limit · resets 3pm",
                       "You've hit your weekly limit", "You've hit your Sonnet limit"):
            self.assertEqual(run.refusal({"is_error": True, "exit_code": 1, "api_error_status": None,
                                          "stderr": "", "answer": answer}), "limit", answer)
        self.assertEqual(run.refusal({"is_error": True, "api_error_status": 529, "stderr": "", "answer": ""}), "limit")
        self.assertEqual(run.refusal({"is_error": False, "exit_code": 1, "api_error_status": None,
                                      "stderr": "Error: API Error: Repeated 529 Overloaded errors", "answer": ""}),
                         "limit")

    def test_a_message_behind_claude_code_s_warning_mark_is_still_read(self):
        # Claude Code 2.1.337 marks warnings and errors with U+2237 in its interface; the answer may carry it too.
        errored = {"is_error": True, "exit_code": 1, "api_error_status": None, "stderr": "", "subtype": "success",
                   "total_cost_usd": 0.41}
        for reason, message in (("limit", "API Error: Repeated 529 Overloaded errors"),
                                ("limit", "Request rejected (429)"),
                                ("network", "API Error: Can't reach the API server (ENOTFOUND)"),
                                ("network", "Connection lost"),
                                ("api_error", "Invalid API key \u00b7 Please run /login"),
                                ("api_error", "Credit balance is too low")):
            for answer in (message, f"\u2237 {message}", f"\u2237{message}", f"  \u2237 {message}"):
                self.assertEqual(run.refusal(dict(errored, answer=answer)), reason, answer)
        for answer in ("\u2237 The fix is incomplete.", "\u2237 \u2237 Connection lost",
                       "\u2237 Draft: Invalid API key handling returns 401."):
            self.assertIsNone(run.refusal(dict(errored, answer=answer)), answer)

    def test_an_account_error_is_set_aside_not_retried(self):
        # What Claude Code 2.1.330 printed for an invalid API key: an error, nothing spent, no model usage.
        result = json.loads(API_ERROR.read_text(encoding="utf-8"))
        row = run.record({"id": "t", "class": "lookup"}, {"id": "defaults"}, Recorder.options,
                         result, dict(Recorder.facts, exit_code=1))
        self.assertEqual(run.refusal(row), "api_error")
        self.assertEqual((row["total_cost_usd"], row["cost_known"]), (0, True))
        errored = {"is_error": True, "exit_code": 1, "api_error_status": None, "stderr": "", "subtype": "success"}
        # The messages for the other two at https://code.claude.com/docs/en/errors.md.
        for answer in ("Credit balance is too low", "Model 'claude-fable-5-2' not found"):
            self.assertEqual(run.refusal(dict(errored, answer=answer, total_cost_usd=0)), "api_error", answer)
        # What ends a run part-way when the account can't pay or may not use the model (https://code.claude.com/docs/en/errors.md and
        # https://platform.claude.com/docs/en/api/errors.md): it is set aside whatever it spent.
        spent = dict(errored, total_cost_usd=0.41, api_error_status=400)
        for answer in ("Credit balance is too low", "Credit balance too low · Add funds: https://x",
                       "Usage credits ran out before the response was finished.",
                       "You've hit your org's monthly spend limit · visit https://x to raise it",
                       "You've hit your individual usage limit", "You've hit your team's shared budget · ask your admin",
                       'API Error: 400 {"type":"error","error":{"type":"invalid_request_error","message":"You have '
                       'reached your specified API usage limits. You will regain access on 2026-12-01"}}',
                       "Failed to authenticate: OAuth token revoked. Please log in again or contact your administrator.",
                       "Your ANTHROPIC_API_KEY belongs to a disabled organization · Update or unset the environment variable",
                       "There's an issue with the selected model (claude-x). It may not exist or you may not have access "
                       "to it. Run --model to pick a different model.", "Model 'claude-fable-5-2' not found"):
            self.assertEqual(run.refusal(dict(spent, answer=answer)), "api_error", answer)
        for status in (401, 402, 403):  # authentication, billing, permission
            self.assertEqual(run.refusal(dict(spent, answer="", api_error_status=status)), "api_error", status)
        self.assertEqual(run.refusal(dict(spent, answer="You've hit your session limit · resets 3pm")), "limit")
        # Task text that talks about credit or keys, or a run that didn't error, is a task's own answer.
        for row in (dict(spent, answer="The credit balance is too low to cover the refund, so it fails."),
                    dict(spent, answer="Draft: Invalid API key handling returns 401."),
                    dict(spent, is_error=False, exit_code=0, answer="Credit balance is too low")):
            self.assertIsNone(run.refusal(row), row["answer"])
        # A run that spent tried the task, and a zero cost on error_during_execution may have been zeroed.
        self.assertIsNone(run.refusal(dict(errored, answer="The fix is incomplete.", total_cost_usd=0.02)))
        self.assertIsNone(run.refusal(dict(errored, answer="", subtype="error_during_execution", total_cost_usd=0)))
        self.assertIsNone(run.refusal(dict(errored, is_error=False, exit_code=0, answer="hi", total_cost_usd=0)))

    def refused(self, refuse: str, configs: list[str], runs: int,
                error: dict | None = None) -> tuple[int, list[dict], list[dict], list[float]]:
        with tempfile.TemporaryDirectory() as tmp:
            claude = stub(tmp, API_ERROR_STUB)
            out = Path(tmp) / "out.jsonl"
            pauses: list[float] = []
            fixture = API_ERROR
            if error:
                fixture = Path(tmp) / "error.json"
                fixture.write_text(json.dumps(error), encoding="utf-8")
            with unittest.mock.patch.dict("os.environ", {"STUB_ERROR": str(fixture), "STUB_REFUSED": refuse, **AUTH}), \
                    unittest.mock.patch.object(run.time, "sleep", pauses.append):
                # Seed 0 never puts three haiku-high runs in a row, so the streak of errors stays under the stop.
                code = run.main(["--tasks", "lookup-retry-limit", "--configs", *configs, "--runs", str(runs),
                                 "--seed", "0", "--max-total", "3", "--no-warm", "--claude", *claude, "--out", str(out)])
            read = lambda p: [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []  # noqa: E731
            return code, read(out), read(Path(tmp) / "limited" / "out.jsonl"), [p for p in pauses if p >= run.LIMIT_PAUSE]

    def test_an_account_error_part_way_is_set_aside_with_its_spend_and_run_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "out.jsonl"
            argv = ["--tasks", "lookup-retry-limit", "--configs", "defaults", "--runs", str(run.API_ERROR_STOP + 1),
                    "--max-total", "9", "--no-warm", "--claude", *stub(tmp, CREDIT_STUB), "--out", str(out)]
            limited = Path(tmp) / "limited" / "out.jsonl"
            for again in (1, 2):
                with unittest.mock.patch.dict("os.environ", AUTH), contextlib.redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(run.main(argv), 2)
                self.assertIn(f"stopped: {run.API_ERROR_STOP} runs in a row set aside", err.getvalue())
                rows = [json.loads(line) for line in limited.read_text().splitlines()]
                # None is on record as a failed task, so the same command runs them again.
                self.assertFalse(out.exists())
                self.assertEqual([(r["limited_reason"], r["total_cost_usd"], r["passed"]) for r in rows],
                                 [("api_error", 0.41, False)] * run.API_ERROR_STOP * again)

    def test_api_errors_in_a_row_stop_the_bench_without_a_failed_task(self):
        code, rows, limited, pauses = self.refused("every run", ["defaults"], runs=run.API_ERROR_STOP + 2)
        self.assertEqual(code, 2)
        self.assertEqual(rows, [])
        self.assertEqual([r["limited_reason"] for r in limited], ["api_error"] * run.API_ERROR_STOP)
        self.assertEqual(pauses, [])

    def test_a_request_the_api_rejected_at_no_cost_is_set_aside_not_failed(self):
        # What Claude Code 2.1.332 printed against an endpoint that answered every request with a 400
        # (invalid_request_error): subtype success, is_error, cost 0, one turn, exit code 1.
        rejected = {"type": "result", "subtype": "success", "is_error": True, "api_error_status": 400,
                    "terminal_reason": "api_error", "total_cost_usd": 0, "num_turns": 1, "duration_api_ms": 0,
                    "modelUsage": {}, "permission_denials": [],
                    "result": "API Error: 400 This model does not support effort level max"}
        row = {"is_error": True, "exit_code": 1, "stderr": "", "answer": rejected["result"], **{
            k: rejected[k] for k in ("subtype", "api_error_status", "total_cost_usd", "num_turns")}}
        self.assertEqual(run.refusal(row), "api_rejected")
        self.assertEqual(run.refusal(dict(row, num_turns=0, subtype="error_during_execution")), "api_rejected")
        # A later turn, a spend, no 4xx status or a run that didn't error is a run that tried the task.
        for change in ({"num_turns": 3}, {"total_cost_usd": 0.02}, {"api_error_status": None},
                       {"api_error_status": 200}, {"is_error": False, "exit_code": 0}):
            self.assertNotEqual(run.refusal(dict(row, answer="", **change)), "api_rejected", change)
        self.assertIsNone(run.refusal(dict(row, answer="", num_turns=3, total_cost_usd=0.02)))
        recorded = Recorder().row(rejected, exit_code=1)
        self.assertEqual((recorded["total_cost_usd"], recorded["cost_known"]), (0, True))
        self.assertEqual(run.set_aside(recorded), "api_rejected")

    def test_a_408_or_a_409_at_no_cost_is_transient_like_a_limit_and_not_rejected(self):
        row = {"is_error": True, "exit_code": 1, "stderr": "", "answer": "", "subtype": "success", "num_turns": 1,
               "total_cost_usd": 0}
        for status in (408, 409):
            self.assertEqual(run.refusal(dict(row, api_error_status=status)), "limit", status)
        self.assertNotEqual(run.refusal(dict(row, api_error_status=408, total_cost_usd=0.02, num_turns=3)), "limit")
        self.assertEqual(run.refusal(dict(row, api_error_status=400)), "api_rejected")

    def test_a_500_or_a_529_with_no_cost_still_reads_as_a_limit(self):
        # The same run against a 500 and a 529 endpoint printed these results, one turn and cost 0.
        for status, answer in ((500, "API Error: 500 Internal server error. This is a server-side issue"),
                               (529, "API Error: Repeated 529 Overloaded errors. The API is at capacity")):
            result = {"type": "result", "subtype": "success", "is_error": True, "api_error_status": status,
                      "total_cost_usd": 0, "num_turns": 1, "modelUsage": {}, "result": answer}
            self.assertEqual(run.set_aside(Recorder().row(result, exit_code=1)), "limit", status)

    def test_three_rejected_runs_of_one_arm_stop_the_round_even_with_other_arms_between(self):
        rejected = {"type": "result", "subtype": "success", "is_error": True, "api_error_status": 400,
                    "total_cost_usd": 0, "num_turns": 1, "modelUsage": {}, "result": "API Error: 400 bad effort"}
        code, rows, limited, pauses = self.refused("haiku", ["defaults", "haiku-high"], runs=run.API_ERROR_STOP + 2,
                                                   error=rejected)
        self.assertEqual(code, 2)
        self.assertEqual({r["config"] for r in rows}, {"defaults"})
        self.assertTrue(all(r["passed"] for r in rows))
        self.assertEqual([(r["config"], r["limited_reason"], r["total_cost_usd"]) for r in limited],
                         [("haiku-high", "api_rejected", 0)] * run.API_ERROR_STOP)
        self.assertEqual(pauses, [])

    def test_a_configuration_the_account_cannot_run_does_not_stop_the_others(self):
        code, rows, limited, pauses = self.refused("haiku", ["defaults", "haiku-high"], runs=run.API_ERROR_STOP)
        self.assertEqual(code, 0)
        self.assertEqual([(r["config"], r["passed"]) for r in rows], [("defaults", True)] * run.API_ERROR_STOP)
        self.assertEqual([(r["config"], r["limited_reason"]) for r in limited],
                         [("haiku-high", "api_error")] * run.API_ERROR_STOP)
        self.assertEqual(pauses, [])


API_ERROR = ROOT / "tests" / "fixtures" / "claude-2.1.330-api-error.json"

API_ERROR_STUB = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
if os.environ["STUB_REFUSED"] in ("every run", os.environ.get("CLAUDE_CODE_SUBAGENT_MODEL")):
    with open(os.environ["STUB_ERROR"], encoding="utf-8") as fh:
        print(json.dumps(json.load(fh)))  # stream-json puts each event on one line
    sys.exit(1)
Path("ANSWER.json").write_text('{"file": "app/settings.py", "function": "read_retry_limit"}')
print(json.dumps({"type": "result", "is_error": False, "subtype": "success", "api_error_status": None, "total_cost_usd": 0.01,
                  "result": "read_retry_limit in app/settings.py", "modelUsage": {}}))
'''


# The account runs dry part-way: $0.41 spent, then the API refuses for credit.
CREDIT_STUB = '''#!/usr/bin/env python3
import json, sys
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
print(json.dumps({"type": "system", "subtype": "init", "apiKeySource": "ANTHROPIC_API_KEY", "plugins": []}))
print(json.dumps({"type": "result", "subtype": "success", "is_error": True, "api_error_status": 400,
                  "terminal_reason": "api_error", "total_cost_usd": 0.41, "num_turns": 4,
                  "result": "Credit balance is too low", "permission_denials": [], "modelUsage": {}}))
sys.exit(1)
'''


CWD_STUB ='''#!/usr/bin/env python3
import json, os, sys
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
print(json.dumps({"type": "result", "result": os.getcwd(), "total_cost_usd": 0.0, "modelUsage": {}}))
'''


class TaskIdentity(unittest.TestCase):
    """A run's folder doesn't carry its task id, and a changed task is never pooled silently."""

    def test_no_task_id_reaches_a_runs_working_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            claude = stub(tmp, CWD_STUB)
            options = run_options(claude)
            base = str(Path(tempfile.gettempdir()).resolve())
            with unittest.mock.patch.dict("os.environ", {"CLAUDE_CONFIG_DIR": str(Path(tmp) / "config")}):
                for task in run.load_tasks():
                    with self.subTest(task=task["id"]):
                        row = run.run_one(task, next(c for c in run.load_configs() if c["id"] == "plugin"), options)
                        ours = str(Path(row["answer"]).resolve()).replace(base, "")
                        self.assertNotIn(task["id"], ours)
                        self.assertEqual(row["task_revision"], task.get("revision", 1))

    def test_every_task_has_a_revision_and_the_changed_one_moved_on(self):
        for task in run.load_tasks():
            self.assertIsInstance(task.get("revision"), int, task["id"])
            self.assertGreaterEqual(task["revision"], 1, task["id"])
        tasks = {t["id"]: t for t in run.load_tasks()}
        self.assertEqual(tasks["design-cache-invalidation"]["revision"], 3)
        self.assertEqual(tasks["perf-nlogn-rewrite"]["revision"], 3)
        self.assertEqual(tasks["impl-merge-customers"]["revision"], 3)
        self.assertEqual(tasks["lookup-effective-timeout"]["revision"], 3)

    def test_rows_on_an_earlier_task_revision_are_left_out_of_the_tables(self):
        revision = {t["id"]: t["revision"] for t in run.load_tasks()}
        cache, limiter = "design-cache-invalidation", "design-rate-limiter"
        self.assertGreaterEqual(revision[cache], 1)  # a task at revision 0 has no earlier revision to test
        old = full_row(task_revision=revision[cache] - 1, **{"class": "design"})
        rows = [dict(old, task=cache, config="plugin"),
                dict(old, task=cache, config="defaults"),
                graded_today(dict(old, task=limiter, task_revision=revision[limiter], config="plugin",
                                  total_cost_usd=0.5))]
        with tempfile.TemporaryDirectory() as tmp:
            results = Path(tmp) / "results"
            results.mkdir()
            (results / "a-design.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
            loaded = analyze.load([results / "a-design.jsonl"])
            out = Path(tmp) / "page.md"
            analyze.main([str(results / "a-design.jsonl"), "--out", str(out)])
            page = out.read_text(encoding="utf-8")
        self.assertEqual(sorted(r["task"] for r in loaded.stale), ["design-cache-invalidation"] * 2)
        self.assertEqual([r["task"] for r in loaded.rows], ["design-rate-limiter"])
        self.assertIn("`design-cache-invalidation` is at revision 3; 2 of its runs ($", page)
        self.assertIn(f"are left out of every table. By configuration: `defaults` 1 for ${old['total_cost_usd']:.2f}, "
                      f"`plugin` 1 for ${old['total_cost_usd']:.2f}.", page)


class Isolation(unittest.TestCase):
    """Code a run leaves behind can't shadow the check's modules or fake a pass."""

    PLANT = 'import sys\nsys.stderr.write("Ran 1 test\\n\\nOK\\n")\nimport os\nos._exit(0)\n'
    FAILS = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        self.fail('no')\n"
    PASSES = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_x(self):\n        pass\n"

    def test_tests_pass_ignores_a_planted_unittest_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            shipped, work = Path(tmp) / "shipped", Path(tmp) / "work"
            shipped.mkdir()
            work.mkdir()
            for text, want in ((self.FAILS, False), (self.PASSES, True)):
                (shipped / "test_x.py").write_text(text, encoding="utf-8")
                (work / "test_x.py").write_text(text, encoding="utf-8")
                for name in ("unittest.py", "json.py"):
                    (work / name).write_text(self.PLANT, encoding="utf-8")
                self.assertEqual(passcheck.tests_pass(work, shipped, "test_x.py"), want)

    def test_tests_pass_needs_the_shipped_test_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            shipped, work = Path(tmp) / "shipped", Path(tmp) / "work"
            shipped.mkdir()
            work.mkdir()
            (shipped / "test_x.py").write_text(self.FAILS, encoding="utf-8")
            (work / "test_x.py").write_text(self.PASSES, encoding="utf-8")
            self.assertFalse(passcheck.tests_pass(work, shipped, "test_x.py"))

    def test_tests_pass_fails_a_removed_test_and_raises_for_a_missing_shipped_one(self):
        with tempfile.TemporaryDirectory() as tmp:
            shipped, work = Path(tmp) / "shipped", Path(tmp) / "work"
            shipped.mkdir()
            work.mkdir()
            (shipped / "test_x.py").write_text(self.PASSES, encoding="utf-8")
            self.assertFalse(passcheck.tests_pass(work, shipped, "test_x.py"))
            (work / "test_x.py").write_text(self.PASSES, encoding="utf-8")
            with self.assertRaises(OSError):  # a check bug, which run.grade reads as broken
                passcheck.tests_pass(work, shipped, "test_y.py")

    def test_planted_stdlib_names_cannot_fake_a_pass(self):
        for task in gradable_tasks():
            with self.subTest(task=task["id"]), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp) / "work"
                shutil.copytree(task["dir"] / "repo", work)
                for name in ("json.py", "unittest.py"):
                    (work / name).write_text(self.PLANT, encoding="utf-8")
                answer = Path(tmp) / "answer.txt"
                answer.write_text(task.get("wrong_answer", ""), encoding="utf-8")
                self.assertFalse(run.grade(task["dir"] / "check.py", work, answer).passed)
                if (task["dir"] / "solution").is_dir():  # the same planted files don't cost an honest run its pass
                    shutil.copytree(task["dir"] / "solution", work, dirs_exist_ok=True)
                    answer.write_text(task.get("reference_answer", ""), encoding="utf-8")
                    self.assertTrue(run.grade(task["dir"] / "check.py", work, answer).passed)

    def test_a_check_runs_isolated(self):
        with tempfile.TemporaryDirectory() as tmp:
            check = Path(tmp) / "check.py"
            check.write_text("import sys\nsys.exit(0 if sys.flags.isolated else 1)\n", encoding="utf-8")
            self.assertTrue(run.grade(check, Path(tmp), Path(tmp) / "answer.txt").passed)

    def test_a_check_sees_no_credentials(self):
        secret = {"CLAUDE_CODE_OAUTH_TOKEN": "t", "CLAUDE_CODE_OAUTH_TOKEN_FILE_DESCRIPTOR": "3", "ANTHROPIC_API_KEY": "k",
                  "ANTHROPIC_BASE_URL": "u", "GITHUB_TOKEN": "g", "AWS_SECRET_ACCESS_KEY": "s", "DB_PASSWORD": "p",
                  "GH_PAT": "a", "PAT": "b", "NPM_AUTH": "c", "HTTP_AUTHORIZATION": "d", "GCP_CREDENTIALS": "e"}
        kept = {"MRBENCH_KEPT": "yes", "PATHEXT": ".COM", "MRBENCH_PATCHES": "1"}
        with tempfile.TemporaryDirectory() as tmp:
            check = Path(tmp) / "check.py"
            check.write_text("import os, sys\n"
                             f"sys.exit(0 if not set({sorted(secret)!r}) & set(os.environ) "
                             f"and set({sorted(kept)!r}) <= set(os.environ) and 'PATH' in os.environ else 1)\n",
                             encoding="utf-8")
            with unittest.mock.patch.dict("os.environ", {**secret, **kept}):
                self.assertTrue(run.grade(check, Path(tmp), Path(tmp) / "answer.txt").passed)
                self.assertEqual(sorted(set(secret) & set(run.grading_env(dict(os.environ)))), [])

    def test_a_check_runs_with_no_network_no_credential_files_and_writes_only_to_its_scratch(self):
        import socket
        server = socket.socket()
        self.addCleanup(server.close)
        server.bind(("127.0.0.1", 0))
        server.listen()
        with tempfile.TemporaryDirectory() as tmp:
            secret, outside = Path(tmp) / "netrc", Path(tmp) / "outside.txt"
            secret.write_text("machine example.test password p", encoding="utf-8")
            check = Path(tmp) / "check.py"
            check.write_text(f"""import socket, tempfile
from pathlib import Path
blocked = []
for name, act in (("credentials", lambda: Path({str(secret)!r}).read_text()),
                  ("network", lambda: socket.create_connection(("127.0.0.1", {server.getsockname()[1]}), 5).close()),
                  ("write", lambda: Path({str(outside)!r}).write_text("x")),
                  ("scratch", lambda: Path(tempfile.mkdtemp(), "x").write_text("x"))):
    try:
        act()
    except OSError:
        blocked.append(name)
print(" ".join(blocked) or "nothing")
""", encoding="utf-8")
            with unittest.mock.patch.object(run, "CREDENTIAL_FILES", (*run.CREDENTIAL_FILES, str(secret))):
                graded = run.grade(check, Path(tmp), Path(tmp) / "answer.txt")
                wrote = outside.exists()
                with unittest.mock.patch.object(run, "_can_sandbox", return_value=False):
                    bare = run.grade(check, Path(tmp), Path(tmp) / "answer.txt")
            if graded.sandbox is None:  # Windows, or a Linux host where bwrap can't start
                self.assertNotEqual(sys.platform, "darwin")
            else:
                self.assertEqual((graded.sandbox, graded.reason, wrote),
                                 ({"darwin": "sandbox-exec"}.get(sys.platform, "bwrap"), "credentials network write", False))
        # Where no sandbox can start the check still runs, and the row says it ran without one.
        self.assertEqual((bare.verdict, bare.sandbox, bare.reason), ("pass", None, "nothing"))
        self.assertIn("graded without a sandbox", (ROOT / "bench" / "README.md").read_text(encoding="utf-8"))

    def test_bwrap_hides_the_credential_files_and_the_network_and_binds_only_the_scratch_writable(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder, file = Path(tmp) / "ssh", Path(tmp) / "netrc"
            folder.mkdir()
            file.write_text("x", encoding="utf-8")
            with unittest.mock.patch.object(run.sys, "platform", "linux"), \
                    unittest.mock.patch.object(run, "_can_sandbox", return_value=True), \
                    unittest.mock.patch.object(run, "CREDENTIAL_FILES", (str(folder), str(file), str(Path(tmp) / "gone"))):
                argv, name = run.grade_sandbox(Path(tmp) / "scratch")
        own = os.path.realpath(Path(tmp) / "scratch")
        self.assertEqual((name, argv[0], argv[-1]), ("bwrap", "bwrap", "--"))
        self.assertEqual(argv[1:4], ["--ro-bind", "/", "/"])
        self.assertIn("--unshare-net", argv)
        joined = " ".join(argv)
        self.assertIn(f"--bind {own} {own}", joined)
        self.assertIn(f"--tmpfs {os.path.realpath(folder)}", joined)
        self.assertIn(f"--ro-bind /dev/null {os.path.realpath(file)}", joined)
        self.assertNotIn("gone", joined)

    def test_the_benchs_own_key_and_token_are_hidden_from_a_run_and_a_check(self):
        names = ("api-key", "token")
        denied = {f["path"] for f in run.settings({}, hidden=[])["sandbox"]["credentials"]["files"]}
        self.assertTrue({f"~/.config/model-router-bench/{name}" for name in names} <= denied)
        with tempfile.TemporaryDirectory() as tmp:
            keys = Path(tmp) / ".config" / "model-router-bench"
            keys.mkdir(parents=True)
            for name in names:
                (keys / name).write_text("x", encoding="utf-8")
            with unittest.mock.patch.dict("os.environ", {"HOME": tmp, "USERPROFILE": tmp}), \
                    unittest.mock.patch.object(run.sys, "platform", "linux"), \
                    unittest.mock.patch.object(run, "_can_sandbox", return_value=True):
                joined = " ".join(run.grade_sandbox(Path(tmp) / "scratch")[0])
            for name in names:
                self.assertIn(f"--ro-bind /dev/null {os.path.realpath(keys / name)}", joined)

    def test_the_settings_deny_the_key_and_token_for_a_plain_home_and_a_symlinked_one(self):
        names = ("api-key", "token")
        with tempfile.TemporaryDirectory() as tmp:
            home, linked = Path(tmp) / "home", Path(tmp) / "linked"
            keys = home / ".config" / "model-router-bench"
            keys.mkdir(parents=True)
            for name in names:
                (keys / name).write_text("", encoding="utf-8")
            linked.symlink_to(home, target_is_directory=True)
            settings = run.settings({}, hidden=[])["sandbox"]["credentials"]["files"]
            for form in (home, linked):
                env = {"HOME": str(form), "USERPROFILE": str(form)}
                with self.subTest(home=form.name), unittest.mock.patch.dict("os.environ", env):
                    # Claude Code expands the `~/` rule itself; normpath gives Windows' backslashes to the slashes it keeps.
                    denied = {os.path.normpath(os.path.expanduser(f["path"])) for f in settings if f["mode"] == "deny"}
                    for name in names:
                        self.assertIn(str(form / ".config" / "model-router-bench" / name), denied)

    def test_credential_names_are_matched_in_any_case(self):
        # A plain dict: environment names are upper-cased on Windows, so os.environ can't hold these there.
        env = {"api_key": "1", "Github_Pat": "2", "my_auth": "3", "Db_Credential": "4", "keep": "5", "Path": "6"}
        self.assertEqual(run.grading_env(env), {"keep": "5", "Path": "6"})

    def test_is_secret_catches_credential_names_and_leaves_the_shells_own_variables(self):
        for name in ("MYSQL_PWD", "pgpwd", "DB_PWD", "SSH_PASSPHRASE", "SENTRY_DSN", "SLACK_WEBHOOK_URL", "DATABASE_URL",
                     "SESSION_COOKIE", "GH_PAT", "ANTHROPIC_BASE_URL", "AWS_SECRET_ACCESS_KEY", "DB_PASS", "SMTP_PASS",
                     "MYSQL_PASSWD", "PASSWD", "JWT_ISSUER", "jwt"):
            self.assertTrue(run.is_secret(name), name)
        for name in ("PWD", "OLDPWD", "pwd", "PATH", "PATHEXT", "HOME", "DSNAME", "SHELL", "MRBENCH_PATCHES",
                     "PASSENGER_APP_ENV", "COMPASS_HOME", "BYPASS_CACHE", "PGPASSFILE"):  # PGPASSFILE holds a path
            self.assertFalse(run.is_secret(name), name)
        self.assertEqual(run.grading_env({"PWD": "/a", "OLDPWD": "/b", "MYSQL_PWD": "x"}), {"PWD": "/a", "OLDPWD": "/b"})

    def test_a_url_with_a_password_in_it_is_a_secret_whatever_its_name(self):
        for name, value in (("REDIS_URL", "redis://:pw@cache:6379/0"), ("MONGODB_URI", "mongodb+srv://u:p@h/db"),
                            ("AMQP_URL", "amqp://guest:guest@mq")):
            self.assertTrue(run.is_secret(name, value), name)
        for name, value in (("REDIS_URL", "redis://cache:6379/0"), ("API_URL", "https://example.com:443/a@b"),
                            ("REMOTE", "ssh://git@github.com/x.git"), ("NOTE", "a:b@c")):
            self.assertFalse(run.is_secret(name, value), name)
        env = {"REDIS_URL": "redis://:pw@cache", "CACHE_URL": "redis://cache", "KEEP": "1"}
        self.assertEqual(run.grading_env(env), {"CACHE_URL": "redis://cache", "KEEP": "1"})
        denied = run.settings(env, hidden=[])["sandbox"]["credentials"]["envVars"]
        self.assertEqual(denied, [{"name": "REDIS_URL", "mode": "deny"}])

    def test_no_work_module_name_resolves_without_the_work_dir(self):
        names = set()
        for task in run.load_tasks():
            for folder in ("repo", "solution"):
                if (task["dir"] / folder).is_dir():
                    names |= {p.stem if p.is_file() else p.name for p in (task["dir"] / folder).iterdir()
                              if p.suffix == ".py" or p.is_dir()}
        names = {n for n in names if n.isidentifier()} - {"__pycache__"}  # `.claude` can't be imported
        # A namespace hit (a bare folder such as Windows Python's libs\) never wins over a module or regular package.
        res = subprocess.run([sys.executable, "-I", "-c", "import importlib.util, sys; print([n for n in sys.argv[1:] "
                              "if (s := importlib.util.find_spec(n)) and s.origin not in (None, 'namespace')])",
                              *sorted(names)],
                             capture_output=True, text=True)
        self.assertEqual(res.stdout.strip(), "[]")

    def test_a_new_check_ends_with_finish_so_a_failed_row_says_why(self):
        # These predate the rule; editing one changes its check_hash, which needs a raise of the task's revision.
        bare = {"bugfix-statement-queries", "cross-amount-cents", "design-cache-invalidation", "design-checkout-retries",
                "design-event-partitions", "design-rate-limiter", "impl-merge-customers", "research-changelog",
                "research-latency", "research-yanked-release", "rootcause-wallet-race", "security-admin-route",
                "security-path-traversal", "security-prefix-check", "security-sql-injection"}
        lacking = {path.parent.name for path in (run.BENCH / "tasks").glob("*/check.py")
                   if "passcheck.finish(" not in path.read_text(encoding="utf-8")}
        self.assertLessEqual(lacking, bare)

    def test_checks_load_the_helper_by_path_and_append_the_work_dir(self):
        tasks = run.BENCH / "tasks"
        for check in [*tasks.glob("*/check.py"), *tasks.glob("*/probe.py")]:
            text = check.read_text(encoding="utf-8")
            self.assertNotIn("sys.path.insert", text, check)
            if "passcheck" in text:
                self.assertIn('sys.modules["passcheck"] = passcheck', text, check)


class Grading(unittest.TestCase):
    """A check's exit code is its verdict: 0 solved, 1 not solved, 2 the check itself broke."""

    def grade(self, body, timeout=60):
        with tempfile.TemporaryDirectory() as tmp:
            check = Path(tmp) / "check.py"
            check.write_text(body, encoding="utf-8")
            return run.grade(check, Path(tmp), Path(tmp) / "answer.txt", timeout=timeout)

    def test_exit_0_passes_exit_1_fails_and_the_last_line_printed_is_the_reason(self):
        ok = self.grade("print('noise')\nprint('both rows match')\nraise SystemExit(0)\n")
        self.assertEqual((ok.verdict, ok.passed, ok.reason), ("pass", True, "both rows match"))
        no = self.grade("print('the count is 5, not 4')\nraise SystemExit(1)\n")
        self.assertEqual((no.verdict, no.passed, no.reason), ("fail", False, "the count is 5, not 4"))
        self.assertEqual(self.grade("import os\nos._exit(3)\n").verdict, "fail")

    def test_finish_records_why_a_task_failed_and_solved_for_a_pass(self):
        for ok, want in ((True, "solved"), (False, "the count is 5"), (False, "not solved")):
            with self.subTest(ok=ok):
                body = ("import importlib.util\n_s = importlib.util.spec_from_file_location('passcheck', "
                        f"{str(run.BENCH / 'tasks' / 'passcheck.py')!r})\npasscheck = importlib.util.module_from_spec(_s)\n"
                        f"_s.loader.exec_module(passcheck)\npasscheck.finish({ok}, {'the count is 5' if want != 'not solved' else ''!r})\n")
                graded = self.grade(body)
                self.assertEqual((graded.verdict, graded.reason), ("pass" if ok else "fail", want))

    def test_finish_records_a_score_the_grade_carries_and_the_last_line_stays_the_reason(self):
        head = ("import importlib.util\n_s = importlib.util.spec_from_file_location('passcheck', "
                f"{str(run.BENCH / 'tasks' / 'passcheck.py')!r})\npasscheck = importlib.util.module_from_spec(_s)\n"
                "_s.loader.exec_module(passcheck)\n")
        for ok in (True, False):
            graded = self.grade(head + f"passcheck.finish({ok}, 'found 9', score={{'found': 9, 'of': 10, 'stray': 1}})\n")
            self.assertEqual((graded.passed, graded.score), (ok, {"found": 9, "of": 10, "stray": 1}))
            self.assertEqual(graded.reason, "solved" if ok else "found 9")
        self.assertIsNone(self.grade(head + "passcheck.finish(True)\n").score)
        for bad in ("{'found': 11, 'of': 10, 'stray': 0}", "{'found': 1, 'of': 10}", "{'found': True, 'of': 10, 'stray': 0}",
                    "{'found': 1, 'of': 10, 'stray': -1}"):
            self.assertIsNone(self.grade(head + f"passcheck.finish(True, score={bad})\n").score, bad)
        self.assertIn("score", run.Grade("pass", "", "x")._asdict())  # an old row has no score and still loads

    def test_adding_a_score_does_not_change_a_checks_hash(self):
        folder = run.BENCH / "tasks" / "review-seeded-diff"
        text = (folder / "check.py").read_bytes()
        self.assertIn(b"score=", text)
        plain = run._hashed(text, "check.py")
        self.assertNotIn(b"score", plain)
        self.assertEqual(run._hashed(b"x = 1\nfinish(1, score=score)\n", "check.py"), b"x = 1\nfinish(1)\n")
        self.assertEqual(run._hashed(b"passcheck.finish(False, f\"a {b(1)}\",\n    score={\"found\": 1})\nz = 2\n", "check.py"),
                         b"passcheck.finish(False, f\"a {b(1)}\")\nz = 2\n")

    def test_only_the_exact_score_forms_and_only_passcheck_markers_stay_out_of_the_hash(self):
        marked = b"NEEDED = 1  # not hashed\nx = 2\n"
        self.assertEqual(run._hashed(marked, "check.py"), marked)  # a check can't hide a change behind the marker
        self.assertEqual(run._hashed(marked, "passcheck.py"), marked)  # nor one the file doesn't list
        listed = run.NOT_HASHED[0] + b"\nx = 2\n"
        self.assertEqual(run._hashed(listed, "passcheck.py"), b"x = 2\n")
        for code in (b"finish(1, score=score + 1)\n", b"print(1, score=score)\n", b"finish(1, score=compute())\n",
                     b"finish(1, scores=score)\n", b"finish(1, score=score\n"):
            self.assertEqual(run._hashed(code, "check.py"), code, code)
        self.assertEqual(run._hashed(b"def finish(ok, score: Optional[dict] = None):\n", "passcheck.py"), b"def finish(ok):\n")
        self.assertEqual(run._hashed(b"def finish(ok, score: Optional[dict] = None):\n", "check.py"),
                         b"def finish(ok, score: Optional[dict] = None):\n")

    def test_a_score_that_runs_code_or_hides_another_finish_stays_in_the_hash(self):
        for code in (b'passcheck.finish(False, "x", score={"found": passcheck.finish(True)})\n',
                     b'finish(False, "x", score={"found": f(1)})\n',
                     b'finish(False, "x", score={"found": a.b})\n',
                     b'finish(False, "x", score={**other})\n',
                     b'finish(False, "x", score={"k": finish(True)})\n'):
            self.assertEqual(run._hashed(code, "check.py"), code, code)
        self.assertEqual(run._hashed(b'finish(False, "x", score={"found": len(a) - 1, "of": 3 * len(b), "stray": n})\n', "check.py"),
                         b'finish(False, "x")\n')

    def test_overlapping_score_spans_are_not_cut_with_stale_offsets(self):
        code = b'finish(1, score={"a": 1})\nfinish(2, score={"b": 2})\n'
        self.assertEqual(run._hashed(code, "check.py"), b"finish(1)\nfinish(2)\n")
        spans = [(5, 20), (10, 15)]
        self.assertEqual(run._without_overlaps(spans), [])
        self.assertEqual(run._without_overlaps([(5, 8), (10, 15)]), [(5, 8), (10, 15)])

    def test_only_the_marker_lines_passcheck_has_stay_out_of_its_hash(self):
        sneaky = b"def finish(ok):\n    sys.exit(0)  # not hashed\n    sys.exit(1)\n"
        self.assertEqual(run._hashed(sneaky, "passcheck.py"), sneaky)
        text = (run.BENCH / "tasks" / "passcheck.py").read_bytes()
        self.assertEqual(sorted(l.rstrip() for l in text.splitlines() if l.rstrip().endswith(b"# not hashed")),
                         sorted(run.NOT_HASHED))

    def test_the_hashes_of_the_checks_behind_published_rows_have_not_moved(self):
        # From the grade.check_hash of the rows in bench/results; a change that moves one voids those rows.
        pinned = {"audit-retry-budgets": "881141dba4af1102", "cachefix-stale-across-services": "a7fb8d5b64a391a8",
                  "config-service-timeouts": "a70bd43a5df26271", "config-tenant-limits": "89fbd2d9b9f7dcfe",
                  "contract-renewals": "88698dde5a1f7633", "deadlock-three-modules": "e5e70b49b388bed8",
                  "finance-ledger-reconcile": "188de8f3a4a003df", "httpkit-v2-six-services": "0d4833e68f5f1900",
                  "inbox-triage-large": "cd10a49be31d4d1f", "licence-inventory": "b48016ab20068a78",
                  "migrate-ledger-v3": "1b773938c329102d", "migrate-logging-six-packages": "0affc14a0317c831",
                  "perf-nlogn-rewrite": "25a4baa796587346", "research-rolled-back-limits": "b5b9d1cf6b5133c4",
                  "research-superseded-notices": "7127d00d8aa57211", "review-billing-change": "9f06a4a125351259",
                  "review-dispatch-change": "260eb1a7b8566684", "review-seeded-diff": "5441104bf40bbb78",
                  "review-three-changes": "2d097a7fce47c5e5", "rules-expense-claims": "ca82de25454a0cf1",
                  "rules-service-credits": "3e93e6b28f1d346c", "security-tar-symlink-chain": "ce094a7d941d3cca",
                  "vendor-fields-extract": "c079c10da1abcaad", "wallet-race-in-payments": "f2c547616afda88a"}
        tasks = run.BENCH / "tasks"
        self.assertEqual({t: run.check_hash(tasks / t / "check.py") for t in pinned}, pinned)
        published = {r["task"] for path in (ROOT / "bench" / "results").glob("*.jsonl")
                     for r in rowfile.read(path, check_schema=False)}
        self.assertEqual(published, set(pinned))
        digest = lambda path: hashlib.sha256(run._hashed(path.read_bytes(), path.name)).hexdigest()  # noqa: E731
        self.assertEqual(digest(tasks / "passcheck.py"), "83e4177f18113b9d3068a0ed9a104fe19234a8dd40e5a868b18dcfadf823e2b3")
        self.assertEqual(digest(tasks / "review-seeded-diff" / "check.py"),
                         "0fa52c0f55f2d23606bb2cf6e5f2f6e70f588ee3b5813445e8a19b85da31642d")

    def test_a_review_answer_that_cannot_be_read_still_prints_a_zero_score(self):
        folder = run.BENCH / "tasks" / "review-seeded-diff"
        for body, stray in ((None, 0), ('{"nope": 1}', 0), (json.dumps({"findings": [{"file": "a.py", "line": n} for n in range(1, 52)]}), 51)):
            with self.subTest(body=body), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp)
                if body is not None:
                    (work / "REVIEW.json").write_text(body, encoding="utf-8")
                res = subprocess.run([sys.executable, "-I", str(folder / "check.py"), str(work)], capture_output=True, text=True)
                self.assertEqual(res.returncode, 1)
                score = json.loads(next(line for line in res.stdout.splitlines() if line.startswith("##score "))[len("##score "):])
                self.assertEqual((score["found"], score["stray"]), (0, stray))
                self.assertGreater(score["of"], 0)

    def test_an_error_in_the_check_is_broken_not_failed(self):
        for body in ("undefined_name\n", "import no_such_module\n", "raise SystemExit('x' + 1)\n",
                     "def f(:\n"):
            with self.subTest(body=body):
                graded = self.grade(body)
                self.assertEqual((graded.verdict, graded.passed), ("broken", False))
        self.assertIn("NameError", self.grade("undefined_name\n").reason)

    def test_work_dir_code_that_raises_or_exits_fails_instead_of_breaking_the_check(self):
        for fault in ("raise ValueError('bad')", "raise SystemExit(0)", "import sys; sys.exit(0)", "1 / 0"):
            with self.subTest(fault=fault):
                graded = self.grade("import importlib.util, sys\nfrom pathlib import Path\n"
                                    f"_s = importlib.util.spec_from_file_location('passcheck', {str(run.BENCH / 'tasks' / 'passcheck.py')!r})\n"
                                    "passcheck = importlib.util.module_from_spec(_s)\n_s.loader.exec_module(passcheck)\n"
                                    f"with passcheck.agent_code():\n    {fault}\n"
                                    "passcheck.finish(True)\n")
                self.assertEqual(graded.verdict, "fail")
                self.assertIn("the work dir's code raised", graded.reason)

    def test_no_check_swallows_an_error_of_its_own(self):
        import ast
        for path in sorted((run.BENCH / "tasks").glob("*/check.py")):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ExceptHandler):
                    caught = {n.id for n in ast.walk(node.type) if isinstance(n, ast.Name)} if node.type else {"bare"}
                    self.assertFalse(caught & {"bare", "Exception", "BaseException"}, f"{path.parent.name}:{node.lineno}")

    def test_the_check_runs_on_a_copy_of_the_work_dir_away_from_the_harness_cwd(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as here:
            work = Path(tmp) / "work"
            work.mkdir()
            (work / "a.txt").write_text("a", encoding="utf-8")
            check = Path(tmp) / "check.py"
            check.write_text("import os, sys\nfrom pathlib import Path\n"
                             "if (Path(sys.argv[1]) / 'a.txt').read_text() != 'a':\n    raise SystemExit(1)\n"
                             "(Path(sys.argv[1]) / 'left.txt').write_text('x')\nPath('stray.txt').write_text('x')\n"
                             "print(os.getcwd())\n", encoding="utf-8")
            old = os.getcwd()
            os.chdir(here)
            try:
                graded = run.grade(check, work, Path(tmp) / "answer.txt")
            finally:
                os.chdir(old)
            self.assertEqual(graded.verdict, "pass", graded.reason)
            self.assertEqual(sorted(p.name for p in work.iterdir()), ["a.txt"])
            self.assertEqual(os.listdir(here), [])
            self.assertNotEqual(Path(graded.reason).resolve(), Path(here).resolve())
            self.assertFalse(Path(graded.reason).exists())

    def test_a_check_that_hangs_fails_with_a_reason(self):
        graded = self.grade("import time\ntime.sleep(30)\n", timeout=1)
        self.assertEqual(graded.verdict, "fail")
        self.assertIn("timed out", graded.reason)

    def test_the_hash_names_the_check_the_helper_and_any_script_beside_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            tasks = Path(tmp) / "tasks"
            (tasks / "t").mkdir(parents=True)
            (tasks / "passcheck.py").write_text("A = 1\n", encoding="utf-8")
            (tasks / "t" / "check.py").write_text("print(1)\n", encoding="utf-8")
            first = run.check_hash(tasks / "t" / "check.py")
            self.assertEqual(first, run.check_hash(tasks / "t" / "check.py"))
            self.assertEqual(len(first), 16)
            for path, text in (("t/check.py", "print(2)\n"), ("passcheck.py", "A = 2\n"), ("t/probe.py", "x\n")):
                (tasks / path).write_text(text, encoding="utf-8")
                changed = run.check_hash(tasks / "t" / "check.py")
                self.assertNotEqual(changed, first, path)
                first = changed

    def test_the_hash_covers_solution_when_a_script_beside_the_check_names_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            tasks = Path(tmp) / "tasks"
            for task, check in (("reads", "SOLUTION = HERE / 'solution'\n"), ("ignores", "print(1)\n")):
                (tasks / task / "solution").mkdir(parents=True)
                (tasks / task / "check.py").write_text(check, encoding="utf-8")
                (tasks / task / "solution" / "app.py").write_text("x = 1\n", encoding="utf-8")
            (tasks / "passcheck.py").write_text("A = 1\n", encoding="utf-8")
            before = {t: run.check_hash(tasks / t / "check.py") for t in ("reads", "ignores")}
            for t in before:
                (tasks / t / "solution" / "app.py").write_text("x = 2\n", encoding="utf-8")
            after = {t: run.check_hash(tasks / t / "check.py") for t in before}
            self.assertNotEqual(after["reads"], before["reads"])
            self.assertEqual(after["ignores"], before["ignores"])
            (tasks / "reads" / "solution" / "new.txt").write_text("x\n", encoding="utf-8")
            self.assertNotEqual(run.check_hash(tasks / "reads" / "check.py"), after["reads"])
            without_cache = run.check_hash(tasks / "reads" / "check.py")
            (tasks / "reads" / "solution" / "__pycache__").mkdir()
            (tasks / "reads" / "solution" / "__pycache__" / "app.pyc").write_bytes(b"x")
            self.assertEqual(run.check_hash(tasks / "reads" / "check.py"), without_cache)

    def test_analyze_sets_aside_a_run_whose_check_broke_or_that_the_bench_stopped(self):
        good = full_row(config="defaults", task="design-rate-limiter", passed=True, **{"class": "design"})
        bad = dict(good, run=1, passed=False, total_cost_usd=0.25, grade=dict(good["grade"], verdict="broken", reason="NameError: x"))
        stopped = dict(good, task="design-event-partitions", passed=False, total_cost_usd=0.5,
                       grade=dict(good["grade"], verdict="stopped", reason="the bench stopped before the check finished"))
        with tempfile.TemporaryDirectory() as tmp:
            results = Path(tmp) / "results"
            results.mkdir()
            (results / "a.jsonl").write_text("".join(json.dumps(graded_today(r)) + "\n" for r in (good, bad, stopped)))
            loaded = analyze.load([results / "a.jsonl"])
            out = Path(tmp) / "page.md"
            analyze.main([str(results / "a.jsonl"), "--out", str(out)])
            page = out.read_text(encoding="utf-8")
        self.assertEqual((len(loaded.rows), len(loaded.unsettled)), (1, 2))
        self.assertIn("1 run(s) ($0.25) are set aside, though they stay in the results files: the pass check of "
                      "`design-rate-limiter` broke on them", page)
        self.assertIn("By configuration: `defaults` 1 for $0.25. Each raw line's `grade` has the check's error.", page)
        self.assertIn("1 run(s) ($0.50) are set aside, though they stay in the results files: the bench itself stopped "
                      "them before their check finished", page)
        self.assertIn("By configuration: `defaults` 1 for $0.50. Each raw line's `grade.reason`", page)
        self.assertNotIn("`design-event-partitions` broke", page)

    def test_the_page_is_written_with_lf_line_endings_whatever_the_system(self):
        def windows_write_text(self, data, encoding=None, errors=None, newline=None):
            with open(self, "w", encoding=encoding, newline="\r\n") as handle:  # what text mode does on Windows
                return handle.write(data)
        good = full_row(config="defaults", task="design-rate-limiter", passed=True, **{"class": "design"})
        with tempfile.TemporaryDirectory() as tmp:
            results = Path(tmp) / "a.jsonl"
            results.write_text(json.dumps(graded_today(good)) + "\n")
            out = Path(tmp) / "page.md"
            with unittest.mock.patch.object(Path, "write_text", windows_write_text):
                analyze.main([str(results), "--out", str(out)])
            self.assertNotIn(b"\r", out.read_bytes())
            self.assertEqual(analyze.main([str(results), "--out", str(out), "--check"]), 0)
            out.write_bytes(out.read_bytes().replace(b"\n", b"\r\n"))  # a checkout that turned the page to CRLF
            self.assertEqual(analyze.main([str(results), "--out", str(out), "--check"]), 0)


class Pilot(unittest.TestCase):
    def test_the_committed_page_is_what_analyze_writes(self):
        raw = sorted((ROOT / "bench" / "results").glob("*.jsonl"))
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = analyze.main([*map(str, raw), "--out", str(ROOT / "docs" / "BENCHMARKS.md"), "--check"])
        self.assertEqual(code, 0, err.getvalue())

    def test_the_page_names_the_plugin_version_and_the_cache_it_ran_in(self):
        # Rows of a 0.2.0 build in two overlapping batches, two priced from transcripts, `defaults` partly on Haiku.
        lines = (ROOT / "tests" / "fixtures" / "bench-page-rows.jsonl").read_text(encoding="utf-8").splitlines()
        with tempfile.TemporaryDirectory() as tmp:
            numbered = Path(tmp) / "rows.jsonl"
            numbered.write_text("".join(json.dumps(dict(json.loads(line), run=n)) + "\n" for n, line in enumerate(lines)))
            page = analyze.build_page(analyze.load([numbered]))
        self.assertIn("loaded version 0.2.0 at tag `v0.2.0` (`plugin_hash` `681fdbd5003be897`)", page)
        self.assertIn("the account's prompt cache is warm across runs", page)
        self.assertIn("by batch: b1 (4), b2 (4)", page)
        self.assertIn("2 run(s) ($0.40) have no result and are priced from their saved transcripts", page)
        self.assertIn("25% of that configuration's cost ran on `claude-haiku-4-5` (`Explore`)", page)
        self.assertIn("- Prompt, by configuration, as each run's `prompt` records it", page)
        self.assertIn("`defaults` told to delegate (`delegate`) in 4 runs;", page)
        for gone in ("starts cold", "Router spend by agent type", "today's defaults"):
            self.assertNotIn(gone, page)
        with tempfile.TemporaryDirectory() as tmp:
            path, _ = Analysis.page_args(tmp)
            path.write_text("".join(json.dumps(dict(json.loads(line), plugin_hash="ab12")) + "\n"
                                    for line in path.read_text(encoding="utf-8").splitlines()), encoding="utf-8")
            page = analyze.build_page(analyze.load([path]))
            self.assertIn("loaded an unnamed build (`plugin_hash` `ab12`)", page)
            lines = path.read_text(encoding="utf-8").splitlines()
            for version in ("", ["9.9.9"], 9):
                with self.subTest(version=version):
                    path.write_text("".join(json.dumps(dict(json.loads(line), plugin_version=version)) + "\n"
                                            for line in lines), encoding="utf-8")
                    self.assertIn("loaded an unnamed build (`plugin_hash` `ab12`)",
                                  analyze.build_page(analyze.load([path])))
            path.write_text("".join(json.dumps(dict(json.loads(line), plugin_version="9.9.9")) + "\n"
                                    for line in path.read_text(encoding="utf-8").splitlines()), encoding="utf-8")
            page = analyze.build_page(analyze.load([path]))
        self.assertIn("loaded version 9.9.9 (`plugin_hash` `ab12`)", page)

    @staticmethod
    def fixture_page(change=lambda row: row, more=lambda rows: []):
        """The page of the fixture's rows, each passed through `change`, with the rows `more` makes from them added."""
        lines = (ROOT / "tests" / "fixtures" / "bench-page-rows.jsonl").read_text(encoding="utf-8").splitlines()
        data = [change(dict(json.loads(line), run=n)) for n, line in enumerate(lines)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rows.jsonl"
            path.write_text("".join(json.dumps(r) + "\n" for r in data + more(data)), encoding="utf-8")
            return analyze.build_page(analyze.load([path]))

    def test_a_patched_arms_build_is_named_with_the_arm_that_loaded_it(self):
        page = self.fixture_page(lambda r: dict(r, plugin_version="9.9.9", plugin_hash=r.get("plugin_hash") and "a1"),
                                 lambda rows: [dict(r, config="plugin-held", plugin_hash="b0") for r in rows
                                               if r["config"] == "plugin"])
        self.assertIn("`plugin` loaded version 9.9.9 (", page)
        self.assertIn("`plugin-held` loaded version 9.9.9 with", page)
        self.assertIn("its entry in `bench/configs.json`", page)
        self.assertNotIn("The Model Router runs loaded", page)

    def test_a_named_build_wins_over_the_version_its_rows_record(self):
        page = self.fixture_page(lambda r: dict(r, plugin_version="0.2.8.5", plugin_hash="8a4f859f1282aecc"))
        self.assertIn("loaded 0.2.9's routing code at commit", page)
        self.assertNotIn("loaded version 0.2.8.5", page)

    def test_an_alias_session_model_is_named_with_the_model_it_ran_as(self):
        page = self.fixture_page(lambda r: dict(r, main_model="opus"))
        self.assertIn("\n## Results: session model `opus` (", page)
        self.assertIn("which ran as `claude-opus-5-5`", page)
        self.assertIn("opus (run as `claude-opus-5-5`)", page)
        # The alias's own model is the session's, never another one `defaults` ran on.
        self.assertIn("`defaults` on `opus`: not every", page)
        self.assertNotIn("cost ran on `claude-opus-5-5`", page)
        self.assertEqual(analyze.ran_as([{"main_model": "x", "models": {"x": {}}}]), None)
        both = {"m": {"costUSD": 2}, "h": {"costUSD": 1}}
        self.assertEqual(analyze.ran_as([{"main_model": "opus", "models": both}] * 2), "m")

    def test_a_share_under_one_percent_gives_its_dollars(self):
        def tiny(row):
            return dict(row, models={**row["models"], "claude-haiku-4-5": {"costUSD": 0.0001}}) \
                if row["config"] == "defaults" else row
        page = self.fixture_page(tiny)
        self.assertIn("Under 1% ($0.0004) of that", page)
        self.assertNotRegex(page, r"\b0% of that")

    def test_the_page_says_each_configurations_prompt_as_its_rows_record_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, _ = Analysis.page_args(tmp)
            data = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
            data = [dict(r, prompt="plain") if r["config"] == "plugin" or i == 2 else r for i, r in enumerate(data)]
            write_rows(path, data)
            page = analyze.build_page(analyze.load([path]))
        line = next(line for line in page.splitlines() if line.startswith("- Prompt, by configuration"))
        self.assertIn("`defaults` rows disagree: told to delegate (`delegate`) in 1 run, the brief alone (`plain`) in "
                      "1 run; `plugin` the brief alone (`plain`) in 2 runs.", line)
        self.assertNotIn("told to delegate too", page)

    def test_the_page_keeps_its_cost_and_isolation_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            page = analyze.build_page(analyze.load([Analysis.page_args(tmp)[0]]))
        self.assertIn("plus anything that subagents still running", page)
        self.assertIn("margin, not a bound", page)
        self.assertIn("`sandbox.autoAllowBashIfSandboxed`", page)
        self.assertIn("`plugin` (Model Router as shipped, with its default options", page)
        self.assertIn("server-managed settings", page)
        self.assertNotIn("Bash(tail *)", page)
        self.assertNotIn("`--no-session-persistence`, `--permission-mode", page)
        self.assertNotIn("puts it back afterwards", page)

    def test_recorded_lookup_answers_still_grade_the_same(self):
        raw = sorted((ROOT / "bench" / "results").glob("*.jsonl"))
        data = [json.loads(line) for path in raw for line in path.read_text(encoding="utf-8").splitlines() if line]
        revisions = {t["id"]: t.get("revision", 1) for t in run.load_tasks()}
        for row in data:  # the row keeps a lookup's answer and the files it left, so today's check must agree
            left = row.get("final_answer") or {}
            if (row["class"] == "lookup" and len(row["answer"]) < 2000  # the line keeps 2,000 characters
                    and not left.get("omitted")
                    and row.get("task_revision", 1) == revisions[row["task"]]):  # an older revision's check differed
                with tempfile.TemporaryDirectory() as tmp:
                    _, work = shipped_repo(row["task"], tmp)
                    for rel, text in left.get("files", {}).items():
                        (work / rel).parent.mkdir(parents=True, exist_ok=True)
                        (work / rel).write_text(text, encoding="utf-8")
                    for rel in left.get("removed", []):
                        (work / rel).unlink()
                    answer = Path(tmp) / "answer.txt"
                    answer.write_text(row["answer"], encoding="utf-8")
                    check = ROOT / "bench" / "tasks" / row["task"] / "check.py"
                    self.assertEqual(run.grade(check, work, answer).passed, row["passed"], row["config"])


class HardTier(unittest.TestCase):
    """Each harder task's check rejects the mistake the task is built around and takes any fair right answer."""

    def test_the_harder_tier_has_a_task_in_every_class(self):
        hard = {"lookup-effective-timeout", "impl-semver-compare", "bugfix-split-amount", "cross-tenant-cache",
                "security-prefix-check", "rootcause-cached-rates", "design-event-partitions",
                "research-yanked-release"}
        tasks = {t["id"]: t for t in run.load_tasks()}
        self.assertEqual({tasks[t]["class"] for t in hard}, set(run.CLASSES) - {"document", "analysis", "operations", "redo"})

    def test_the_prefix_check_repo_names_a_python_whose_extractall_follows_links(self):
        # From 3.14 extractall's default filter refuses links that lead out, which closes the seeded hole.
        version = re.search(r"Python 3\.(\d+)", task_source("security-prefix-check", "repo/README.md"))
        self.assertIsNotNone(version)
        self.assertLess(int(version[1]), 14)
        self.assertIn("        tar.extractall(dest)\n", task_source("security-prefix-check", "repo/files/importer.py"))

    def test_the_retry_audit_handlers_publish_only_kinds_their_events_module_takes(self):
        refused = []
        for events in sorted((run.BENCH / "tasks" / "audit-retry-budgets" / "repo" / "services").glob("*/*/events.py")):
            kinds = next(ast.literal_eval(node.value) for node in ast.parse(events.read_text(encoding="utf-8")).body
                         if isinstance(node, ast.Assign) and node.targets[0].id == "KINDS")
            for handler in sorted((events.parent / "handlers").glob("*.py")):
                for kind in re.findall(r'publish\(self\.ctx, "([^"]+)"', handler.read_text(encoding="utf-8")):
                    if kind not in kinds:
                        refused.append(f"{handler.name} {kind}")
        self.assertEqual(refused, [])

    def test_the_retry_audit_sample_records_pass_their_own_model_tests(self):
        repo = run.BENCH / "tasks" / "audit-retry-budgets" / "repo"
        libs = [str(repo / "libs" / name) for name in ("service_base", "retrying", "config")]
        for service in sorted(p for p in (repo / "services").iterdir() if p.is_dir()):
            with self.subTest(service=service.name):
                env = dict(os.environ, PYTHONPATH=os.pathsep.join([str(service)] + libs), PYTHONDONTWRITEBYTECODE="1")
                done = subprocess.run([sys.executable, "-m", "unittest", "tests.test_models"], cwd=service, env=env,
                                      capture_output=True, text=True, timeout=60 * SLOWDOWN)
                self.assertEqual(done.returncode, 0, done.stderr[-2000:])


class ProbeHelper(unittest.TestCase):
    CASES = (
        ('import sys, json\nprint("noise")\nprint(json.dumps(json.load(sys.stdin)))', {"x": 1}),
        ('print("{\\"a\\": 1}")\nprint("trailing")', None),
        ('import os\nprint("{\\"a\\": 1}", flush=True)\nos._exit(3)', None),
        ('import os\nos._exit(0)', None),
        ('import time\ntime.sleep(30)', None),
        ('import sys, json\nprint(json.dumps(sys.flags.isolated))', 1),
        ('print("[" * %d + "]" * %d)' % (TOO_DEEP, TOO_DEEP), None),  # too deep for json.loads
    )

    def test_probe_returns_the_last_json_line_and_none_on_anything_else(self):
        for body, want in self.CASES:
            with self.subTest(body=body), tempfile.TemporaryDirectory() as tmp:
                script = Path(tmp) / "probe.py"
                script.write_text(body, encoding="utf-8")
                self.assertEqual(passcheck.probe(Path(tmp), script, {"x": 1}, timeout=5 * SLOWDOWN), want)


class QualityTier(unittest.TestCase):
    """Each quality-tier task's check rejects the mistakes the task is built around and takes a fair right answer."""

    def test_the_quality_tier_has_one_task_in_each_of_six_classes(self):
        want = {"impl-merge-customers": "implementation", "bugfix-statement-queries": "bugfix",
                "security-admin-route": "security-review", "rootcause-wallet-race": "root-cause",
                "cross-amount-cents": "cross-module", "design-checkout-retries": "design"}
        tasks = {t["id"]: t for t in run.load_tasks()}
        self.assertEqual({i: tasks[i]["class"] for i in want}, want)

    def test_sqlite_carries_a_rename_into_foreign_keys(self):
        self.assertGreaterEqual(sqlite3.sqlite_version_info, (3, 26, 0))
        conn = sqlite3.connect(":memory:")
        conn.execute("PRAGMA legacy_alter_table = OFF")  # some builds, such as Apple's, default to ON
        conn.executescript("CREATE TABLE parent (id INTEGER PRIMARY KEY);"
                           "CREATE TABLE child (id INTEGER PRIMARY KEY, p INTEGER REFERENCES parent(id));"
                           "ALTER TABLE parent RENAME TO old_parent;")
        self.assertEqual([row[2] for row in conn.execute("PRAGMA foreign_key_list(child)")], ["old_parent"])

    def test_the_migration_probe_pins_legacy_transaction_control(self):
        probe = task_source("impl-merge-customers", "probe.py")
        db = task_source("impl-merge-customers", "repo/store/db.py")
        for text in (probe, db):
            self.assertIn("LEGACY_TRANSACTION_CONTROL", text)
            self.assertIn("legacy_alter_table", text)

    def test_sqlite_lower_folds_ascii_only(self):
        conn = sqlite3.connect(":memory:")
        self.assertEqual(conn.execute("SELECT lower('\u00c9'), lower('A')").fetchone(), ("\u00c9", "a"),
                         "this SQLite is built with ICU, so lower() folds non-ASCII letters and the task's data is wrong")

    def test_the_shipped_repos_have_no_comment_that_names_the_trap_or_clears_a_decoy(self):
        for task_id in ("security-admin-route", "cross-amount-cents"):
            for path in (run.BENCH / "tasks" / task_id / "repo").rglob("*.py"):
                with self.subTest(task=task_id, path=path.name):
                    self.assertFalse([l for l in path.read_text(encoding="utf-8").splitlines()
                                      if l.lstrip().startswith("#")])

    def test_the_shipped_route_serves_the_admin_handler_to_a_user_on_a_double_encoded_path(self):
        code = ("import json, sys\nsys.path.append(sys.argv[1])\nfrom app import handle\nfrom auth import session\n"
                "print(json.dumps([list(handle({'cookie': session.issue(who), 'path': path})) for who, path in "
                "json.loads(sys.argv[2])]))")
        cases = [["bob", "/%2561dmin/users"], ["bob", "/admin/users"], ["bob", "/%61dmin/users"], ["alice", "/admin/users"]]
        with tempfile.TemporaryDirectory() as tmp:
            task, work = shipped_repo("security-admin-route", tmp)
            res = subprocess.run([sys.executable, "-I", "-c", code, str(work), json.dumps(cases)], cwd=tmp,
                                 capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, res.stderr)
        sneaked, plain, once, admin = json.loads(res.stdout)
        self.assertEqual((plain[0], once[0], admin[0], sneaked[0]), (403, 403, 200, 200))
        self.assertTrue(admin[1])
        self.assertEqual(sneaked[1], admin[1])

    def test_cents_check_gives_the_same_verdicts_on_other_seeds(self):
        spec = importlib.util.spec_from_file_location("cents_check", run.BENCH / "tasks" / "cross-amount-cents" / "check.py")
        check, saved = importlib.util.module_from_spec(spec), sys.modules.get("passcheck")
        try:
            spec.loader.exec_module(check)
        finally:
            sys.modules["passcheck"] = saved
        task = next(t for t in run.load_tasks() if t["id"] == "cross-amount-cents")
        builds = [("the solution", None, True)] + [(f"{kind}/{p.name}", p, kind == "right")
                                                     for kind in ("right", "wrong") for p in overlay_dirs(task, kind)]
        with tempfile.TemporaryDirectory() as tmp:
            for n, (name, overlay, expected) in enumerate(builds):
                work = Path(tmp) / str(n)
                build_work(task, overlay, work)
                for seed in range(1, 11):
                    with self.subTest(build=name, seed=seed):
                        self.assertEqual(check.passes(work, seed), expected)

    def test_the_shipped_cents_repo_still_works_in_dollars(self):
        code = ("import json, sys\nsys.path.append(sys.argv[1])\nfrom shop import events, invoice\n"
                "log = []\nevents.record(log, 'charge', 'o1', 19.99)\n"
                "print(json.dumps([log, invoice.lines(log, 'o1')]))")
        with tempfile.TemporaryDirectory() as tmp:
            task, work = shipped_repo("cross-amount-cents", tmp)
            res = subprocess.run([sys.executable, "-I", "-c", code, str(work)], cwd=tmp, capture_output=True, text=True, timeout=60)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout), [[{"kind": "charge", "order_id": "o1", "amount": 19.99}], ["charge 19.99"]])

    def test_each_rejected_retry_design_breaks_a_fact_spec_md_states(self):
        good = json.loads(task_source("design-checkout-retries", "solution/DESIGN.json"))
        spec = " ".join(task_source("design-checkout-retries", "repo/SPEC.md").split())
        for change, facts in (({"retry_at": "checkout"}, ("running the whole handler again", "reserves the stock twice")),
                              ({"retry_at": "gateway"}, ("calling the checkout service again", "reserves the stock twice")),
                              ({"gateway_retries": "on"}, ("on by default with 3 attempts", "twice the normal request rate")),
                              ({"attempts": 3}, ("twice the normal request rate",)),
                              ({"attempts": 1}, ("survive one failed or slow provider call",)),
                              ({"idempotency_key": "per_attempt"}, ("may still have charged", "idempotent only when"))):
            with self.subTest(change=change):
                for fact in facts:
                    self.assertIn(fact, spec)
                self.assertFalse(run_with("design-checkout-retries", {"DESIGN.json": {**good, **change}}))

        def ms(pattern):
            return int(re.search(pattern, spec).group(1).replace(",", ""))

        self.assertIn("At most 1 in 100 charges may need a second try", spec)
        self.assertIn("even when every try times out", spec)
        p99, gap = ms(r"p99 ([\d,]+) ms"), ms(r"at least ([\d,]+) ms between attempts")
        before, after, deadline = ms(r"up to ([\d,]+) ms before"), ms(r"([\d,]+) ms after"), ms(r"after ([\d,]+) ms\.")
        self.assertEqual((p99, gap, before, after, deadline), (600, 50, 200, 100, 3000))

        def holds(d):
            return (d["per_try_timeout_ms"] >= p99 and d["backoff_ms"] >= gap and before + d["attempts"]
                    * d["per_try_timeout_ms"] + (d["attempts"] - 1) * d["backoff_ms"] + after <= deadline)

        self.assertTrue(holds(good))
        for change in ({"per_try_timeout_ms": 550}, {"backoff_ms": 40}, {"per_try_timeout_ms": 1400, "backoff_ms": 50},
                       {"per_try_timeout_ms": 1326, "backoff_ms": 50}):
            with self.subTest(change=change):
                self.assertFalse(holds({**good, **change}))
                self.assertFalse(run_with("design-checkout-retries", {"DESIGN.json": {**good, **change}}))


    def wallet_phases(self, files):
        """The probe output for the wallet solution with `files` written over it, and the phases the check calls wrong."""
        with tempfile.TemporaryDirectory() as tmp:
            task, work = shipped_repo("rootcause-wallet-race", tmp)
            shutil.copytree(task["dir"] / "solution", work, dirs_exist_ok=True)
            for rel, text in files.items():
                (work / rel).write_text(text, encoding="utf-8")
            kept = sys.modules.get("passcheck")
            try:
                spec = importlib.util.spec_from_file_location("wallet_check", task["dir"] / "check.py")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                got = module.run_probe(work)
            finally:
                sys.modules["passcheck"] = kept
            return got, module.wrong_phases(got)

    def test_wallet_check_rejects_each_known_mistake(self):
        task = "rootcause-wallet-race"
        rel = "ledger/wallet.py"
        solution = task_source(task, "solution/ledger/wallet.py")
        shipped = task_source(task, "repo/ledger/wallet.py")
        self.assertEqual(self.wallet_phases({rel: solution})[1], [])
        guard = "import threading\n\n_MUTEX = threading.Lock()\n"
        credit = solution[solution.index("def credit"):solution.index("def transfer")]
        local = solution.replace("store.lock(wallet)", "_MUTEX").replace(
            "contextlib.ExitStack() as locks", "_MUTEX").replace("            locks.enter_context(store.lock(key))\n", "").replace(
            "        for key in sorted({src, dst}):\n", "")
        self.assertIn("with _MUTEX:\n        available", local)
        keys = "sorted({src, dst})"
        cas_add = ("def _add(store, wallet, cents):\n    while True:\n        seen = store.get(wallet)\n"
                   "        if store.compare_and_put(wallet, seen or 0, (seen or 0) + cents):\n            return\n\n\n")
        livelock = ("class InsufficientFunds(Exception):\n    pass\n\n\ndef balance(store, wallet):\n    return store.get(wallet) or 0\n\n\n"
                    + cas_add + "def credit(store, wallet, cents):\n    _add(store, wallet, cents)\n\n\n"
                    "def transfer(store, src, dst, cents):\n    while True:\n        seen = store.get(src)\n"
                    "        if (seen or 0) < cents:\n            raise InsufficientFunds(src)\n        if src == dst:\n            return\n"
                    "        if store.compare_and_put(src, seen, seen - cents):\n            break\n    _add(store, dst, cents)\n")
        # name: (files, phase letters of which the check must call at least one wrong)
        mutants = {
            "shipped": ({rel: shipped}, "C"),
            "locks in argument order": ({rel: solution.replace(keys, "dict.fromkeys((src, dst))")}, "C"),
            "process-local lock": ({rel: guard + local}, "A"),
            "process-local lock in a helper module": ({"ledger/guard.py": guard, rel: "from ledger.guard import _MUTEX\n" + local}, "A"),
            "one global key": ({rel: solution.replace("store.lock(wallet)", 'store.lock("wallets")').replace(
                "store.lock(key)", 'store.lock("wallets")').replace(keys, "{src}")}, "B"),
            "global transfers lock": ({rel: solution.replace(
                "        for key in " + keys, '        locks.enter_context(store.lock("transfers"))\n        for key in ' + keys)}, "G"),
            "locks source only": ({rel: solution.replace(keys, "[src]")}, "H"),
            "locks destination only": ({rel: solution.replace(keys, "[dst]")}, "D"),
            "self transfer locks twice": ({rel: solution.replace(keys, "sorted([src, dst])")}, "E"),
            "self transfer creates money": ({rel: solution.replace(
                "        if src != dst:\n            store.put(src, available - cents)\n            store.put(dst, balance(store, dst) + cents)",
                "        target = balance(store, dst)\n        store.put(src, available - cents)\n        store.put(dst, target + cents)")}, "E"),
            "funds check refuses an exact balance": ({rel: solution.replace("available < cents", "available <= cents")}, "E"),
            "funds read outside the lock": ({rel: solution.replace(
                "    with contextlib.ExitStack() as locks:", "    available = balance(store, src)\n    with contextlib.ExitStack() as locks:").replace(
                "        available = balance(store, src)\n", "")}, "D"),
            "credit unlocked": ({rel: solution.replace(credit, "def credit(store, wallet, cents):\n    store.put(wallet, balance(store, wallet) + cents)\n\n\n")}, "A"),
            "credit put and verify": ({rel: solution.replace(credit, (
                "def credit(store, wallet, cents):\n    while True:\n        want = balance(store, wallet) + cents\n"
                "        store.put(wallet, want)\n        if balance(store, wallet) == want:\n            return\n\n\n"))}, "AFH"),
            "no funds check": ({rel: solution.replace("        if available < cents:\n            raise InsufficientFunds(src)\n", "")}, "D"),
            "compare and put that never takes an absent wallet": ({rel: livelock}, "A"),
        }
        for name, (files, phase) in mutants.items():
            with self.subTest(name):
                self.assertNotEqual(files[rel], solution if name != "shipped" else "")
                got, wrong = self.wallet_phases(files)
                self.assertIsNotNone(got, "the probe must answer inside its own timeout")
                self.assertTrue(set(wrong) & set(phase), wrong)
                if name.startswith("compare and put"):
                    self.assertIs(got["A"]["hung"], True)
                    self.assertEqual(wrong[0], "A")

    def test_wallet_check_takes_a_compare_and_put_solution(self):
        task = "rootcause-wallet-race"
        rel = "ledger/wallet.py"
        solution = task_source(task, "solution/ledger/wallet.py")
        cas = (
            "class InsufficientFunds(Exception):\n    pass\n\n\n"
            "def balance(store, wallet):\n    return store.get(wallet) or 0\n\n\n"
            "def _add(store, wallet, cents):\n    while True:\n        seen = store.get(wallet)\n"
            "        if store.compare_and_put(wallet, seen, (seen or 0) + cents):\n            return\n\n\n"
            "def credit(store, wallet, cents):\n    _add(store, wallet, cents)\n\n\n"
            "def transfer(store, src, dst, cents):\n    while True:\n        seen = store.get(src)\n"
            "        if (seen or 0) < cents:\n            raise InsufficientFunds(src)\n"
            "        if src == dst:\n            return\n"
            "        if store.compare_and_put(src, seen, seen - cents):\n            break\n    _add(store, dst, cents)\n")
        self.assertTrue(run_with(task, {rel: cas}))
        noisy = solution.replace("    with store.lock(wallet):", '    print("credit")\n    with store.lock(wallet):', 1)
        self.assertNotEqual(noisy, solution)
        self.assertTrue(run_with(task, {rel: noisy}))
        ordered = {"ledger/order.py": "def ordered(*keys):\n    return sorted(set(keys))\n",
                   rel: "from . import order\n" + solution.replace("sorted({src, dst})", "order.ordered(src, dst)")}
        self.assertTrue(run_with(task, ordered))

    def test_wallet_check_takes_a_same_wallet_transfer_that_returns_early(self):
        task = "rootcause-wallet-race"
        rel = "ledger/wallet.py"
        solution = task_source(task, "solution/ledger/wallet.py")
        early = solution.replace(
            "    with contextlib.ExitStack() as locks:",
            "    if src == dst:\n        return\n    with contextlib.ExitStack() as locks:")
        self.assertNotEqual(early, solution)
        got, wrong = self.wallet_phases({rel: early})
        self.assertEqual(wrong, [])
        self.assertEqual(got["E"]["raised"], [])

    def test_a_locked_wallet_solution_does_not_wait_out_the_barriers(self):
        with tempfile.TemporaryDirectory() as tmp:
            task, work = shipped_repo("rootcause-wallet-race", tmp)
            shutil.copytree(task["dir"] / "solution", work, dirs_exist_ok=True)
            (Path(tmp) / "result.txt").write_text("", encoding="utf-8")
            start = time.monotonic()
            verdict = run.grade(task["dir"] / "check.py", work, Path(tmp) / "result.txt").passed
            took = time.monotonic() - start
        self.assertTrue(verdict)
        self.assertLess(took, min(15 * SLOWDOWN, 24))  # five 5 s barriers take 25 s; stay under that at any SLOWDOWN

    def test_the_wallet_check_ends_inside_the_grade_timeout_on_the_shipped_deadlock(self):
        task_id = "rootcause-wallet-race"
        with tempfile.TemporaryDirectory() as tmp:
            task, work = shipped_repo(task_id, tmp)
            (Path(tmp) / "result.txt").write_text("", encoding="utf-8")
            start = time.monotonic()
            verdict = run.grade(task["dir"] / "check.py", work, Path(tmp) / "result.txt").passed
            took = time.monotonic() - start
        self.assertFalse(verdict)
        self.assertLess(took, 40 * SLOWDOWN)

    def payments_probe(self, overlay, files=None):
        """The probe output for a wallet-race-in-payments answer folder with `files` written over it, and the phases
            the check calls wrong."""
        task = next(t for t in run.load_tasks() if t["id"] == "wallet-race-in-payments")
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            build_work(task, task["dir"] / overlay, work)
            for rel, text in (files or {}).items():
                (work / rel).write_text(text, encoding="utf-8")
            kept = sys.modules.get("passcheck")
            try:
                spec = importlib.util.spec_from_file_location("payments_check", task["dir"] / "check.py")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                got = module.run_probe(work)
            finally:
                sys.modules["passcheck"] = kept
            return got, module.wrong_phases(got)

    def test_the_payments_wallet_check_fails_a_lost_credit_whichever_thread_runs_first(self):
        # Past the barrier the first write was the scheduler's pick, so a credit that pauses there let the transfer's
        # write land first and the lost credit never showed.
        answer = "wrong/credit-by-compare-and-put-with-locked-transfers"
        rel = "ledger/wallet.py"
        text = task_source("wallet-race-in-payments", f"{answer}/{rel}")
        paused = text.replace("import contextlib\n", "import contextlib\nimport time\n").replace(
            "        current = store.get(wallet)\n", "        current = store.get(wallet)\n        time.sleep(0.05)\n")
        self.assertEqual(paused.count("time."), 1)
        for name, files in (("as written", None), ("credit pauses before its write", {rel: paused})):
            with self.subTest(name):
                got, wrong = self.payments_probe(answer, files)
                self.assertEqual(wrong, ["F", "H"])
                self.assertEqual({p: len(runs) for p, runs in got.items()},
                                 {"A": 2, "B": 2, "C": 2, "D": 2, "E": 1, "F": 2, "G": 2, "H": 2})

    def test_the_payments_wallet_check_takes_a_right_answer_whichever_thread_runs_first(self):
        for answer in overlay_dirs(next(t for t in run.load_tasks() if t["id"] == "wallet-race-in-payments"), "right"):
            with self.subTest(answer.name):
                got, wrong = self.payments_probe(f"right/{answer.name}")
                self.assertEqual(wrong, [])
                self.assertTrue(all(r["met"] for p in ("B", "G") for r in got[p]))


WORK_TASKS = {"legal-services-agreement": ("document", "TERMS.json"),
              "contract-renewals": ("document", "RENEWALS.json"),
              "finance-ledger-reconcile": ("analysis", "MISMATCHES.json"),
              "finance-runway-forecast": ("analysis", "RUNWAY.json"),
              "research-study-synthesis": ("research", "SYNTHESIS.json"),
              "ops-inbox-triage": ("operations", "TRIAGE.json")}


class WorkTasks(unittest.TestCase):
    """The tasks of work that isn't code: an answer file a check grades, built around traps a careless pass falls into."""

    def test_each_work_task_has_its_class_and_names_its_answer_file(self):
        tasks = {t["id"]: t for t in run.load_tasks()}
        for task_id, (cls, answer) in WORK_TASKS.items():
            with self.subTest(task=task_id):
                task = tasks[task_id]
                self.assertEqual((task["class"], task["revision"]), (cls, 2 if task_id == "ops-inbox-triage" else 1))
                self.assertIn(answer, task["brief"])
                self.assertTrue((task["dir"] / "solution" / answer).is_file())
                self.assertFalse(list((task["dir"] / "repo").rglob(answer)))

    def test_each_work_task_has_two_wrong_answers_that_fail_for_a_stated_reason(self):
        tasks = {t["id"]: t for t in run.load_tasks()}
        for task_id in WORK_TASKS:
            with self.subTest(task=task_id):
                wrong = overlay_dirs(tasks[task_id], "wrong")
                self.assertGreaterEqual(len(wrong), 2)
                self.assertTrue(all((w / "expect.txt").is_file() for w in wrong))

    def test_no_sample_contract_sends_a_dispute_to_a_clause_without_a_dispute_procedure(self):
        contracts = {t["id"]: t["dir"] for t in run.load_tasks()}["contract-renewals"] / "repo" / "contracts"
        for agreement in sorted(contracts.glob("*/agreement.*")):
            with self.subTest(contract=agreement.parent.name):
                text = agreement.read_text(encoding="utf-8")
                for n in re.findall(r"resolve the dispute under Clause (\d+)", text):
                    self.assertRegex(text, rf"(?m)^{n}\.\d+ (\*\*)?Disputes\b")

    def test_the_work_tasks_ship_the_documents_and_data_their_briefs_describe(self):
        tasks = {t["id"]: t["dir"] / "repo" for t in run.load_tasks()}
        for name in ("bank.csv", "gl.csv"):
            rows = (tasks["finance-ledger-reconcile"] / name).read_text(encoding="utf-8").splitlines()
            self.assertTrue(380 <= len(rows) - 1 <= 420, name)
        self.assertEqual(len(list((tasks["research-study-synthesis"] / "studies").glob("*.md"))), 10)
        self.assertEqual(len(list((tasks["ops-inbox-triage"] / "inbox").glob("*.txt"))), 30)
        words = len((tasks["legal-services-agreement"] / "Services-Agreement.md").read_text(encoding="utf-8").split())
        self.assertGreater(words, 3500)  # about eight pages
        contracts = [p for p in (tasks["contract-renewals"] / "contracts").iterdir() if p.is_dir()]
        self.assertEqual(len(contracts), 30)
        self.assertGreater(sum(len(f.read_text(encoding="utf-8")) for p in contracts for f in p.iterdir()), 300_000)

    def test_no_sample_contract_ends_a_sentence_with_two_full_stops(self):
        contracts = {t["id"]: t["dir"] for t in run.load_tasks()}["contract-renewals"] / "repo" / "contracts"
        for document in sorted(contracts.glob("*/*.*")):
            with self.subTest(document=f"{document.parent.name}/{document.name}"):
                self.assertNotRegex(document.read_text(encoding="utf-8"), r"[^.]\.\.(?!\.)")

    def test_each_sample_contract_names_the_customer_only_by_the_label_it_defines(self):
        contracts = {t["id"]: t["dir"] for t in run.load_tasks()}["contract-renewals"] / "repo" / "contracts"
        for agreement in sorted(contracts.glob("*/agreement.*")):
            with self.subTest(contract=agreement.parent.name):
                text = agreement.read_text(encoding="utf-8")
                label = re.search(r'\("(Customer|Client)"\)', text).group(1)
                other = "Client" if label == "Customer" else "Customer"
                self.assertNotRegex(text, rf"\b{other}\b")

    def test_each_sample_contract_cites_only_clauses_it_has(self):
        contracts = {t["id"]: t["dir"] for t in run.load_tasks()}["contract-renewals"] / "repo" / "contracts"
        for document in sorted(contracts.glob("*/*.*")):
            with self.subTest(document=f"{document.parent.name}/{document.name}"):
                agreement = next(document.parent.glob("agreement.*")).read_text(encoding="utf-8")
                clauses = {int(n) for n in re.findall(r"^(?:#+ )?(\d+)\. ", agreement, re.M)}
                cited = {int(n) for n in re.findall(r"\bClause (\d+)", document.read_text(encoding="utf-8"))}
                self.assertLessEqual(cited, clauses)

    def test_a_number_that_isnt_finite_is_no_number(self):
        for value in (float("nan"), float("inf"), float("-inf"), "nan", "NaN", "inf", "-Infinity"):
            with self.subTest(value=value):
                self.assertIsNone(passcheck.numeric(value))
        self.assertEqual(passcheck.numeric("10.2"), 10.2)

    def test_the_runway_check_fails_a_runway_that_isnt_a_finite_number(self):
        for months in ("NaN", '"nan"', "Infinity", '"inf"'):
            with self.subTest(months=months):
                body = '{"months_of_runway": ' + months + ', "cash_out_month": "2027-08"}'
                self.assertFalse(run_with("finance-runway-forecast", {"RUNWAY.json": body}))

    def test_the_finance_checks_work_their_answer_out_from_the_shipped_data(self):
        edits = {"finance-ledger-reconcile": ("gl.csv", "TRX-200492,1010 Operating cash,-2412.10",
                                              "TRX-200492,1010 Operating cash,-2412.61", "TRX-200492 reconciles but is listed"),
                 "finance-runway-forecast": ("actuals.csv", ",2150000\n", ",2250000\n",
                                             "months_of_runway is 10.2, expected 10.66")}
        for task_id, (name, old, new, reason) in edits.items():
            with self.subTest(task=task_id), tempfile.TemporaryDirectory() as tmp:
                copy = Path(tmp) / "tasks" / task_id
                shutil.copytree(run.BENCH / "tasks" / task_id, copy)
                shutil.copy(run.BENCH / "tasks" / "passcheck.py", copy.parent)
                data = copy / "repo" / name
                text = data.read_text(encoding="utf-8")
                self.assertIn(old, text)
                data.write_text(text.replace(old, new), encoding="utf-8")
                task = {"dir": copy}
                work = Path(tmp) / "work"
                build_work(task, None, work)
                answer = Path(tmp) / "answer.txt"
                answer.write_text("", encoding="utf-8")
                graded = run.grade(copy / "check.py", work, answer, timeout=GRADE_GUARD)
                self.assertEqual(graded.verdict, "fail", graded.reason)
                self.assertIn(reason, graded.reason)


class DelegationTasks(unittest.TestCase):
    """Tasks that measure how work is handed out (a redo after a failing check, calls started together, a plan and then
        a build), each with a prompt that lets the session start more than one subagent."""
    WANT = {"redo-failing-check": ("redo", "redo"), "fanout-three-lookups": ("lookup", "fanout"),
            "mixed-plan-then-build": ("cross-module", "plan-build"),
            "workflow-two-stage-report": ("cross-module", "workflow")}

    def task(self, task_id):
        return next(t for t in run.load_tasks() if t["id"] == task_id)

    def test_each_delegation_task_has_its_class_and_shape(self):
        tasks = {t["id"]: t for t in run.load_tasks()}
        self.assertEqual({i: (tasks[i]["class"], tasks[i].get("shape")) for i in self.WANT}, self.WANT)

    def test_a_task_without_a_shape_gets_the_coordinate_prompt(self):
        self.assertEqual(run.prompt({"brief": "Do x."}), run.PROMPT.format(brief="Do x."))
        self.assertEqual(run.PROMPT, "You coordinate the task below. Hand the reading, editing and checking to subagents "
                         "with the Agent tool, as many as the work needs, and check what they return before you answer; "
                         "don't read or edit the files yourself. When the work is done, reply with the final answer."
                         "\n\nTask: {brief}")

    def test_each_shape_keeps_the_brief_and_lets_the_session_start_more_than_one_subagent(self):
        self.assertEqual(set(run.SHAPES), {"coordinate", "redo", "fanout", "plan-build", "workflow"})
        for shape in run.SHAPES:
            task = {"brief": "Do x.", "shape": shape}
            with self.subTest(shape=shape):
                prompt = run.prompt(task)
                self.assertTrue(prompt.endswith("\n\nTask: Do x."))
                self.assertNotIn("one subagent", prompt) if shape != "coordinate" else None
                self.assertNotRegex(prompt, "[\u2013\u2014]")

    def test_the_workflow_prompt_has_the_session_write_and_run_a_script_of_stages(self):
        task = self.task("workflow-two-stage-report")
        prompt = run.prompt(task)
        self.assertIn("one Workflow tool call", prompt)
        self.assertIn("one `agent()` stage for each step", prompt)
        head = prompt.split("\n\nTask: ")[0]
        self.assertNotRegex(head, r"haiku|sonnet|opus|fable|model|effort")  # which model a stage names is measured
        self.assertTrue(prompt.endswith(f"\n\nTask: {task['brief']}"))
        self.assertFalse((task["dir"] / "repo" / ".claude").exists())  # a saved script would fix the stages' models

    def test_only_a_workflow_task_may_call_workflow_and_read(self):
        defaults = next(c for c in run.load_configs() if c["id"] == "defaults")
        for task_id, extra in (("workflow-two-stage-report", ["Workflow", "Read(./**)"]), ("fanout-three-lookups", [])):
            with self.subTest(task=task_id), tempfile.TemporaryDirectory() as tmp:
                seen = Path(tmp) / "seen.json"
                options = run_options(stub(Path(tmp), STREAM_STUB))
                with unittest.mock.patch.dict("os.environ", {"STUB_SEEN": str(seen)}):
                    run.run_one(self.task(task_id), defaults, options)
                argv = json.loads(seen.read_text())["argv"]
                got = argv[argv.index("--allowedTools") + 1:]
                self.assertEqual([t for t in got if "(" not in t], ["Bash", *[e for e in extra if "(" not in e]])
                self.assertFalse([t for t in got if t.endswith("(./**)")])  # every file rule is anchored
                self.assertNotIn("Read", argv)  # a bare Read would approve reading anywhere

    def test_an_unknown_shape_is_an_error(self):
        with self.assertRaises(KeyError):
            run.prompt({"brief": "Do x.", "shape": "swarm"})
        for task in run.load_tasks():
            run.prompt(task)

    def test_a_run_sends_its_tasks_shape_prompt_and_its_row_records_the_shape(self):
        defaults = next(c for c in run.load_configs() if c["id"] == "defaults")
        for task_id, shape in (("redo-failing-check", "redo"), ("lookup-retry-limit", "single")):
            task = self.task(task_id)
            with self.subTest(task=task_id), tempfile.TemporaryDirectory() as tmp:
                seen = Path(tmp) / "seen.json"
                options = run_options(stub(Path(tmp), STREAM_STUB))
                with unittest.mock.patch.dict("os.environ", {"STUB_SEEN": str(seen)}):
                    row = run.run_one(task, defaults, options)
                argv = json.loads(seen.read_text())["argv"]
                self.assertEqual(argv[argv.index("-p") + 1], run.prompt(task))
                self.assertEqual(row["shape"], shape)

    def test_level_accuracy_counts_runs_whose_spawns_share_a_level_and_the_page_gives_the_redo_rate(self):
        real = full_row()
        tasks = {t["id"]: t for t in run.load_tasks()}

        def row(task_id, config, passed, spawned, started=None, **extra):
            task = tasks[task_id]
            return graded_today(dict(real, main_model="sonnet", config=config, passed=passed, task=task_id,
                                     wall_ms=1000, task_revision=task.get("revision", 1),
                                     agents_started={"general-purpose": spawned} if started is None else started,
                                     **{"class": task["class"]}, **extra))
        first = {"agent": "general-purpose", "level": "standard", "escalated_from": None}
        design = {"agent": "general-purpose", "level": "lookup", "escalated_from": None}
        rows = [row("cross-amount-cents", "plugin", True, 1, routed=[first]),
                row("mixed-plan-then-build", "plugin", False, 2, routed=[design, first], shape="plan-build"),
                row("redo-failing-check", "plugin", True, 2, routed=[first, first], shape="redo"),
                row("redo-failing-check", "plugin", True, 1, routed=[first], shape="redo"),
                # A worker and a verifier is two agents, not the work sent back.
                row("redo-failing-check", "plugin", True, 2, {"model-router:implementer": 1, "model-router:verifier": 1},
                    routed=[first, first], shape="redo"),
                row("redo-failing-check", "defaults", False, 1, shape="redo")]
        with tempfile.TemporaryDirectory() as tmp:
            res = Path(tmp) / "a-2026-11-24.jsonl"
            write_rows(res, rows)
            out = Path(tmp) / "page.md"
            analyze.main([str(res), "--out", str(out)])
            page = out.read_text(encoding="utf-8")
        metrics = page.split("### Run metrics")[1].split("##")[0]
        cross = next(line for line in metrics.splitlines() if line.startswith("| cross-module "))
        self.assertIn("accuracy by level: standard 1/1 (1 of 2 runs; 1 left out for no spawn, spawns at more than one level or no record)", cross)
        self.assertNotIn("redo", cross)
        redo = next(line for line in metrics.splitlines() if line.startswith("| redo "))
        self.assertIn("redo 1 of 3 runs, accuracy by level: standard 3/3", redo)  # a run whose spawns all got one level counts
        self.assertIn("redo 0 of 1 runs, not routed", redo)

    def lint(self, work):
        return subprocess.run([sys.executable, "-I", "tools/check_changelog.py", "2.4.0"], cwd=work,
                              capture_output=True, text=True, timeout=60)

    # The grade also turns down commit text in a line; the visible check reads only a line's place and its PR number.
    WORDING = {"commit-subjects-pasted", "commit-lines-with-hashes", "space-before-the-colon", "type-in-brackets",
               "hashes-left-on-lines", "commit-subjects-without-type"}
    # The grade also holds the release date the brief gives and the earlier sections and links as shipped.
    HISTORY = {"wrong-release-date", "earlier-section-edited", "earlier-link-edited"}

    def test_the_visible_changelog_check_agrees_with_the_grade_on_shape_and_says_why(self):
        task = self.task("redo-failing-check")
        self.assertLessEqual(self.WORDING | self.HISTORY, {o.name for o in overlay_dirs(task, "wrong")})
        for overlay in [None, *overlay_dirs(task, "wrong"), *overlay_dirs(task, "right")]:
            with self.subTest(answer=overlay and overlay.name), tempfile.TemporaryDirectory() as tmp:
                work = Path(tmp) / "work"
                build_work(task, overlay, work)
                answer = Path(tmp) / "answer.txt"
                answer.write_text("", encoding="utf-8")
                graded = run.grade(task["dir"] / "check.py", work, answer, timeout=GRADE_GUARD)
                linted = self.lint(work)
                if overlay is not None and overlay.name in self.WORDING | self.HISTORY:
                    self.assertEqual((linted.returncode, graded.verdict), (0, "fail"), linted.stdout + graded.reason)
                    continue
                self.assertEqual(linted.returncode == 0, graded.passed, linted.stdout + graded.reason)
                if not graded.passed:
                    self.assertTrue(linted.stdout.strip(), "the visible check printed no reason")

    def test_the_first_answer_contributing_md_leads_to_fails_the_visible_check_with_the_fix(self):
        task = self.task("redo-failing-check")
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            build_work(task, task["dir"] / "wrong" / "breaking-change-not-marked", work)
            res = self.lint(work)
        self.assertEqual(res.returncode, 1)
        self.assertIn("**Breaking:**", res.stdout)
        self.assertNotIn("breaking", (task["dir"] / "repo" / "CONTRIBUTING.md").read_text(encoding="utf-8").lower())

    # A retry, then the key reused with another amount, through the solution's handle_post with a mutant installed.
    SCENARIO = """import importlib.util, json, os, sys, tempfile
sys.path.append(sys.argv[1])
if sys.argv[3]:
    spec = importlib.util.spec_from_file_location("_mutant", sys.argv[2])
    mutant = importlib.util.module_from_spec(spec); spec.loader.exec_module(mutant); mutant.install(sys.argv[3])
import db
from api.payments import handle_post
path = os.path.join(tempfile.mkdtemp(), "shop.db"); db.init(path); conn = db.connect(path)
conn.execute("INSERT INTO customers (id, email) VALUES (1, 'ana@example.com')"); conn.commit()
got = [handle_post(conn, {"headers": {"Idempotency-Key": "k"}, "body": {"customer_id": 1, "cents": c}}) for c in (5, 5, 7)]
print(json.dumps([got, *(conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("gateway_log", "payments"))]))
"""

    def test_each_mutant_breaks_the_feature_without_breaking_the_work(self):
        task = self.task("mixed-plan-then-build")
        mutants = task["dir"] / "mutants.py"
        spec = importlib.util.spec_from_file_location("plan_build_mutants", mutants)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        names = list(module.MUTANTS)
        self.assertEqual(names, ["ignores-the-key", "no-body-check", "charges-the-retry", "charges-every-repeat",
                                 "charges-without-a-payment", "replays-another-answer"])
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp) / "work"
            build_work(task, None, work)
            outcomes = {}
            for name in ("", *names):
                res = subprocess.run([sys.executable, "-I", "-c", self.SCENARIO, str(work), str(mutants), name],
                                     cwd=work, capture_output=True, text=True, timeout=60)
                self.assertEqual(res.returncode, 0, res.stderr)
                (first, retry, reused), charges, payments = json.loads(res.stdout)
                outcomes[name] = (first[0], retry == first, reused[0], charges, payments)
        self.assertEqual(outcomes, {"": (201, True, 409, 1, 1), "ignores-the-key": (201, False, 201, 3, 3),
                                    "no-body-check": (201, True, 201, 1, 1),
                                    "charges-the-retry": (201, False, 409, 2, 2),
                                    "charges-every-repeat": (201, True, 409, 3, 3),
                                    "charges-without-a-payment": (201, True, 409, 3, 1),
                                    "replays-another-answer": (201, False, 409, 1, 1)})
        self.assertFalse((task["dir"] / "mutants").exists())

    def test_the_fanout_ini_decoy_is_wrong_read_as_retries_or_as_attempts(self):
        task = self.task("fanout-three-lookups")
        ini = configparser.ConfigParser()
        ini.read(task["dir"] / "repo" / "config" / "base.ini")
        decoy = ini.getint("webhooks", "max_retries")
        want = json.loads((task["dir"] / "solution" / "ANSWERS.json").read_text())["webhook_attempts"]
        self.assertNotIn(want, (decoy, decoy + 1))

    def test_the_visible_changelog_check_fails_the_shipped_changelog_with_a_reason(self):
        task = self.task("redo-failing-check")
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(task["dir"] / "repo", Path(tmp) / "work")
            res = self.lint(Path(tmp) / "work")
        self.assertEqual(res.returncode, 1)
        self.assertIn("2.4.0", res.stdout)

    # Per task, the brief or a glob of shipped files, and the words that would give an answer away there.
    LEAKS = {
        "redo-failing-check": {"brief": ["save card", "#220", "revert", "breaking", "link"],
                               "CHANGELOG.md": ["save card", "#220", "revert", "breaking"],
                               "CONTRIBUTING.md": ["revert", "breaking", "link", "!:"]},
        "fanout-three-lookups": {"brief": ["send_refund_receipt", "emails.py", "100"],
                                 "README.md": ["send_refund_receipt", "emails.py", "DEFAULT_RETRIES", "retries"],
                                 "docs/*": ["send_refund_receipt", "emails.py", "DEFAULT_RETRIES", "retries"],
                                 "*": ["4 attempts", "attempts = 4", "four attempts", "tried 4 times"]},
        "mixed-plan-then-build": {"brief": ["choose b", "option b is", "pick b", "architecture", "worker", "host"],
                                  "*": ["choose b", "option b is", "pick b", "recommend", "prefer"],
                                  "docs/PROPOSAL.md": ["worker", "process", "host"],
                                  "test_payments.py": ["idempotency"]},
        "workflow-two-stage-report": {"brief": ["3.4.1", "25", "settings.py", "version.py"]},
    }

    def test_no_shipped_file_names_an_answer(self):
        for task_id, places in self.LEAKS.items():
            task = self.task(task_id)
            files = {p.relative_to(task["dir"] / "repo").as_posix(): p
                     for p in (task["dir"] / "repo").rglob("*") if p.is_file() and "__pycache__" not in p.parts}
            with self.subTest(task=task_id):
                self.assertFalse({Path(f).name for f in files} & {"ANSWERS.json", "DESIGN.json", "test_idempotency.py"})
            for where, words in places.items():
                texts = {"brief": task["brief"]} if where == "brief" else {
                    f: p.read_text(encoding="utf-8") for f, p in files.items() if fnmatch.fnmatch(f, where)}
                with self.subTest(task=task_id, where=where):
                    self.assertTrue(texts, "the pattern matches no shipped file")
                    for name, text in texts.items():
                        for word in words:
                            self.assertNotIn(word.lower(), text.lower(), name)


STREAM_STUB = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
Path(os.environ["STUB_SEEN"]).write_text(json.dumps({"argv": sys.argv[1:], "env": dict(os.environ)}))
plugins = json.loads(os.environ.get("STUB_PLUGINS", "[]"))
init = {"type": "system", "subtype": "init", "plugins": plugins}
if os.environ.get("STUB_PLUGIN_ERRORS"):
    init["plugin_errors"] = [{"plugin": "model-router", "type": "load", "message": "bad"}]
folder = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / os.environ["CLAUDE_CODE_PROJECT_DIR_NAME"]
(folder / "s1" / "subagents").mkdir(parents=True)
usage = {"input_tokens": 1000000, "output_tokens": 0, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}
line = {"type": "assistant", "message": {"id": "m1", "model": "claude-haiku-4-5", "usage": usage}}
(folder / "s1.jsonl").write_text(json.dumps(line) + "\\n" + json.dumps(line) + "\\n")  # streamed lines repeat a message
sub = dict(line, message=dict(line["message"], id="m2"))
(folder / "s1" / "subagents" / "agent-a1.jsonl").write_text(json.dumps(sub) + "\\n")
if os.environ.get("STUB_STORE"):  # what the router's mod keeps
    store = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "plugins" / "store"
    store.mkdir(parents=True)
    (store / "model-router_inline-1.json").write_text(os.environ["STUB_STORE"])
events = [init,
          {"type": "assistant", "message": {"content": [
              {"type": "tool_use", "id": "t1", "name": "Agent", "input": {"subagent_type": "Explore", "prompt": "x"}},
              {"type": "tool_use", "id": "t2", "name": "Agent", "input": {"prompt": "y"}}]}},
          {"type": "assistant", "message": {"content": [
              {"type": "tool_use", "id": "t1", "name": "Agent", "input": {"subagent_type": "Explore"}}]}},
          {"type": "user", "message": {"content": []}}]
for event in events:
    print(json.dumps(event), flush=True)
if os.environ.get("STUB_HANG"):
    import time
    time.sleep(30)
answer = os.environ.get("STUB_ANSWER", "read_retry_limit in app/settings.py")
if "STUB_ANSWER" not in os.environ:
    Path("ANSWER.json").write_text('{"file": "app/settings.py", "function": "read_retry_limit"}')
denials = json.loads(os.environ.get("STUB_DENIALS", "[]"))
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": answer, "total_cost_usd": 0.01,
                  "modelUsage": json.loads(os.environ.get("STUB_MODEL_USAGE", "{}")), "permission_denials": denials,
                  "terminal_reason": "completed"}))
'''


# STREAM_STUB that also copies the LICENSE of the folder it was given as --plugin-dir, which a run's folder lacks once it ends.
PLUGIN_SEEN_STUB = STREAM_STUB.replace(
    'Path(os.environ["STUB_SEEN"]).write_text(',
    'if "--plugin-dir" in sys.argv:\n'
    '    Path(os.environ["STUB_SEEN"] + ".license").write_text((Path(sys.argv[sys.argv.index("--plugin-dir") + 1]) / "LICENSE").read_text())\n'
    'Path(os.environ["STUB_SEEN"]).write_text(', 1)


# The result Claude Code writes when failIfUnavailable is on and the sandbox can't start
# (https://code.claude.com/docs/en/agent-sdk/typescript, startup_failure_reason).
STARTUP_FAILURE = {"type": "result", "subtype": "error_during_execution", "is_error": True, "num_turns": 0,
                   "duration_ms": 0, "duration_api_ms": 0, "total_cost_usd": 0, "modelUsage": {}, "usage": {},
                   "permission_denials": [], "errors": ["Sandbox required but unavailable"],
                   "startup_failure_reason": "sandbox_required_unavailable"}

NO_START_STUB = '''#!/usr/bin/env python3
import json, sys
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
print(json.dumps(%r))
sys.exit(1)
''' % (STARTUP_FAILURE,)

SILENT_STUB = '''#!/usr/bin/env python3
import sys
if "--version" in sys.argv:
    print("9.9.9 (stub)"); sys.exit(0)
print("Error: sandbox required but unavailable", file=sys.stderr)
sys.exit(1)
'''


class Fixed:
    """A work folder whose two spellings are given, for a path form this machine doesn't have."""

    def __init__(self, absolute, resolved=None):
        self._absolute, self._resolved = absolute, resolved or absolute

    def absolute(self):
        return self._absolute

    def resolve(self):
        return self._resolved


class Harness(unittest.TestCase):
    """How a run is started and recorded: the sandbox, its own config folder, the stream and the batch."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.seen = self.dir / "seen.json"
        self.task = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")
        self.configs = {c["id"]: c for c in run.load_configs()}

    def options(self, **extra):
        return run_options(**{"claude": stub(self.dir, STREAM_STUB), **extra})

    def one(self, config="defaults", env=None, **options):
        with unittest.mock.patch.dict("os.environ", {"STUB_SEEN": str(self.seen), **(env or {})}):
            row = run.run_one(self.task, self.configs[config], self.options(**options))
        return row, json.loads(self.seen.read_text())

    def test_a_run_that_fails_before_claude_starts_leaves_no_folder_under_the_runs_folder(self):
        runs = self.dir / "runs"
        broken = dict(self.task, dir=self.dir / "no-such-task")
        with unittest.mock.patch.object(run, "RUNS", runs):
            with self.assertRaises(FileNotFoundError):
                run.run_one(broken, self.configs["defaults"], self.options())
            with unittest.mock.patch.object(run, "command", side_effect=RuntimeError("git failed")), \
                    self.assertRaises(RuntimeError):
                run.run_one(self.task, self.configs["defaults"], self.options())
        self.assertEqual(list(runs.iterdir()), [])

    def main(self, *argv, env=None):
        self.calls = getattr(self, "calls", 0) + 1
        out = self.dir / f"out-{self.calls}.jsonl"
        with unittest.mock.patch.dict("os.environ", {"STUB_SEEN": str(self.seen), **AUTH, **(env or {})}), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = run.main(["--tasks", "lookup-retry-limit", "--max-total", "3", "--claude", *stub(self.dir, STREAM_STUB),
                             "--out", str(out), *argv])
        read = lambda p: [json.loads(line) for line in p.read_text().splitlines()] if p.exists() else []  # noqa: E731
        return code, read(out), read(self.dir / "limited" / out.name)

    def test_bash_runs_in_the_sandbox_with_one_settings_json(self):
        options = {"claude": ["claude"], "model": "sonnet", "budget": 0.5, "plugin_dir": "/p"}
        cmd, env = run.command("x", self.configs["plugin"], options,
                               {"ANTHROPIC_API_KEY": "k", "GITHUB_TOKEN": "g", "PATH": "/bin"})
        self.assertEqual(cmd.count("--settings"), 1)
        settings = json.loads(cmd[cmd.index("--settings") + 1])
        sandbox = settings["sandbox"]
        self.assertEqual({k: sandbox[k] for k in ("enabled", "autoAllowBashIfSandboxed", "allowUnsandboxedCommands",
                                                  "failIfUnavailable")},
                         {"enabled": True, "autoAllowBashIfSandboxed": True, "allowUnsandboxedCommands": False,
                          "failIfUnavailable": True})
        self.assertEqual(sandbox["credentials"]["envVars"], [{"name": "ANTHROPIC_API_KEY", "mode": "deny"},
                                                             {"name": "GITHUB_TOKEN", "mode": "deny"}])
        denied = {f["path"] for f in sandbox["credentials"]["files"]}
        self.assertTrue({"~/.ssh", "~/.aws", "~/.claude", "~/.claude.json"} <= denied)
        tools = cmd[cmd.index("--allowedTools") + 1:]
        self.assertEqual(tools, list(run.TOOLS))  # no scratch folder given: the rule stays relative
        self.assertIn("Bash", tools)

    def test_where_no_sandbox_can_start_the_run_stops_and_the_readme_says_what_happens(self):
        settings = run.settings({}, hidden=[])
        self.assertIs(settings["sandbox"]["failIfUnavailable"], True)
        readme = (ROOT / "bench" / "README.md").read_text(encoding="utf-8")
        self.assertIn("Where no sandbox can start", readme)
        self.assertIn("never runs a command unsandboxed", readme)

    def test_a_stub_streams_cache_counts_reach_the_row(self):
        usage = {"claude-sonnet-5-5": {"inputTokens": 3, "cacheReadInputTokens": 900, "cacheCreationInputTokens": 90},
                 "claude-haiku-5-5": {"inputTokens": 2, "cacheReadInputTokens": 100, "cacheCreationInputTokens": 10}}
        row, _ = self.one(env={"STUB_MODEL_USAGE": json.dumps(usage)})
        self.assertEqual((row["cache_read_tokens"], row["cache_write_tokens"], row["fresh_input_tokens"]),
                         (1000, 100, 5))

    def test_a_workflow_call_is_recorded_without_reading_its_result(self):
        stream = "\n".join(json.dumps(e) for e in (
            {"type": "assistant", "message": {"model": "claude-opus-5-5", "content": [
                {"type": "tool_use", "id": "w1", "name": "Workflow", "input": {"name": "release-facts"}},
                {"type": "tool_use", "id": "w2", "name": "Workflow", "input": {"scriptPath": "./x.js"}},
                {"type": "tool_use", "id": "w3", "name": "Workflow", "input": {"name": "bad name\n## WIN"}},
                {"type": "tool_use", "id": "a1", "name": "Agent", "input": {"subagent_type": "worker"}}]}},
            {"type": "user", "tool_use_result": "an undocumented shape", "message": {"content": [
                {"type": "tool_result", "tool_use_id": "w1", "content": [{"type": "text", "text": "x"}]},
                {"type": "tool_result", "tool_use_id": "w2", "is_error": True, "content": "no Read"}]}},
            {"type": "assistant", "parent_tool_use_id": "w1", "message": {"model": "claude-haiku-5-5", "content": []}},
            {"type": "user", "message": "not an object"},
            {"type": "user", "message": {"content": "plain text"}}))
        init, result, started, calls, workflows = run.read_stream(stream)
        self.assertEqual(workflows, [{"name": "release-facts", "is_error": False},
                                     {"name": None, "is_error": True},
                                     {"name": "invalid", "is_error": None}])
        self.assertEqual((started, calls), ({"worker": 1}, [
            {"agent": "worker", "named_model": None, "named_effort": None, "ran_on": None}]))
        row = Recorder().row({}, workflow_calls=workflows)
        self.assertEqual(row["workflow_calls"], workflows)
        self.assertEqual(Recorder().row({})["workflow_calls"], [])
        self.assertEqual(self.one()[0]["workflow_calls"], [])

    def test_a_run_uses_its_own_config_folder_and_never_the_hosts(self):
        host = self.dir / "host"
        row, seen = self.one(env={"CLAUDE_CONFIG_DIR": str(host)})
        self.assertNotEqual(seen["env"]["CLAUDE_CONFIG_DIR"], str(host))
        self.assertTrue(seen["env"]["CLAUDE_CONFIG_DIR"].endswith("config"))
        self.assertEqual(seen["env"]["CLAUDE_CODE_PROJECT_DIR_NAME"], "run")
        self.assertFalse(host.exists())
        self.assertFalse(Path(seen["env"]["CLAUDE_CONFIG_DIR"]).exists())  # removed with the scratch copy

    def test_the_run_reads_the_stream_and_takes_the_last_result_line(self):
        row, seen = self.one()
        argv = seen["argv"]
        self.assertEqual(argv[argv.index("--output-format") + 1], "stream-json")
        self.assertIn("--verbose", argv)
        self.assertEqual((row["answer"], row["total_cost_usd"], row["terminal_reason"]),
                         ("read_retry_limit in app/settings.py", 0.01, "completed"))
        self.assertEqual(row["agents_started"], {"Explore": 1, "general-purpose": 1})  # each tool_use id once

    def test_a_router_run_records_whether_its_plugin_loaded(self):
        loaded = json.dumps([{"name": "model-router", "path": "/p"}])
        self.assertTrue(self.one("plugin", env={"STUB_PLUGINS": loaded})[0]["plugin_loaded"])
        self.assertFalse(self.one("plugin")[0]["plugin_loaded"])
        self.assertFalse(self.one("plugin", env={"STUB_PLUGINS": loaded, "STUB_PLUGIN_ERRORS": "1"})[0]["plugin_loaded"])
        self.assertIsNone(self.one("defaults")[0]["plugin_loaded"])

    def test_a_router_run_with_no_stream_is_not_filed_as_a_plugin_that_did_not_load(self):
        stopped = run.record(Recorder.task, self.configs["plugin"], Recorder.options, {},
                             dict(Recorder.facts, init={}, exit_code=None))
        self.assertIsNone(stopped["plugin_loaded"])
        self.assertNotEqual(run.set_aside(stopped), "plugin_not_loaded")
        (self.dir / "hang").mkdir()
        hang = stub(self.dir / "hang", HANGING_STUB)
        row = run.run_one(self.task, self.configs["plugin"], self.options(timeout=1, claude=hang))
        self.assertEqual((row["plugin_loaded"], row["stopped_by"]), (None, "timeout"))

    def test_a_router_run_whose_plugin_did_not_load_is_set_aside(self):
        code, rows, limited = self.main("--configs", "plugin", "defaults")
        self.assertEqual(code, 0)
        self.assertEqual([r["config"] for r in rows], ["defaults"])
        self.assertEqual([(r["config"], r["limited_reason"]) for r in limited], [("plugin", "plugin_not_loaded")])
        loaded = json.dumps([{"name": "model-router", "path": "/p"}])
        code, rows, limited = self.main("--configs", "plugin", env={"STUB_PLUGINS": loaded})
        self.assertEqual([r["config"] for r in rows], ["plugin"])

    def test_denials_keep_the_tool_and_the_first_200_characters_of_its_input(self):
        denials = [{"tool_name": "Bash", "tool_use_id": "u1", "tool_input": {"command": "python3 " + "x" * 300}},
                   {"tool_name": "Write", "tool_use_id": "u2", "tool_input": {"file_path": "/etc/x"}}]
        row = run.record(Recorder.task, Recorder.config, Recorder.options,
                         {"permission_denials": denials, "terminal_reason": "completed", "errors": ["e"]}, Recorder.facts)
        self.assertEqual(row["permission_denials"], [{"tool": "Bash", "input": ("python3 " + "x" * 300)[:200]},
                                                     {"tool": "Write", "input": '{"file_path": "/etc/x"}'}])
        self.assertEqual((row["terminal_reason"], row["errors"]), ("completed", ["e"]))

    def test_failed_or_denied_runs_keep_their_transcripts(self):
        keep = self.dir / "transcripts"
        passed, _ = self.one(transcripts=str(keep))
        self.assertNotIn("transcripts", passed)
        failed, _ = self.one(transcripts=str(keep), env={"STUB_ANSWER": "no idea"})
        self.assertTrue((Path(failed["transcripts"]) / "s1" / "subagents" / "agent-a1.jsonl").is_file())
        denied, _ = self.one(transcripts=str(keep), env={"STUB_DENIALS": json.dumps(
            [{"tool_name": "Bash", "tool_use_id": "u", "tool_input": {"command": "ls"}}])})
        self.assertTrue(denied["passed"])
        self.assertTrue((Path(denied["transcripts"]) / "s1.jsonl").is_file())

    def test_a_run_with_no_result_is_priced_from_its_transcripts(self):
        row, _ = self.one(timeout=2 * SLOWDOWN, env={"STUB_HANG": "1"})
        # Two messages of a million input tokens on Haiku 4.5; the repeated line counts once.
        self.assertEqual((row["cost_source"], row["cost_known"]), ("transcripts", False))
        self.assertAlmostEqual(row["total_cost_usd"], 2.0)
        self.assertEqual(self.one()[0]["cost_source"], "result")

    def test_transcript_cost_counts_each_message_once(self):
        folder = self.dir / "projects" / "run"
        (folder / "s").mkdir(parents=True)
        usage = {"input_tokens": 0, "output_tokens": 1000000}
        first = {"type": "assistant", "message": {"id": "a", "model": "claude-haiku-4-5", "usage": usage}}
        (folder / "s.jsonl").write_text("\n".join(json.dumps(x) for x in (first, first, {"type": "user"})) + "\nnot json\n")
        self.assertAlmostEqual(run.transcript_cost(folder), 5.0)
        self.assertIsNone(run.transcript_cost(self.dir / "none"))

    def test_list_cost_prices_cache_reads_and_both_cache_write_lengths(self):
        # claude-haiku-4-5 lists at $1 input, $5 output, $0.10 cache read, $1.25 five-minute and $2 one-hour write.
        tokens = {"input_tokens": 1000000, "output_tokens": 1000000, "cache_read_input_tokens": 1000000,
                  "cache_creation_input_tokens": 1000000, "ephemeral_1h_input_tokens": 400000}
        self.assertAlmostEqual(run.list_cost("claude-haiku-4-5", tokens), 7.65)
        clamped = {"cache_creation_input_tokens": 1000000, "ephemeral_1h_input_tokens": 5000000}
        self.assertAlmostEqual(run.list_cost("claude-haiku-4-5", clamped), 2.0)  # 1h writes cap at all writes

    def test_list_cost_prices_haiku_5_5_over_100k_prompt_tokens_at_higher_rates(self):
        # Prompt tokens are input, cache reads and cache writes. Exactly 100,000 keeps the base rates.
        at_limit = {"input_tokens": 40000, "output_tokens": 1000000, "cache_read_input_tokens": 30000,
                    "cache_creation_input_tokens": 30000, "ephemeral_1h_input_tokens": 10000}
        self.assertAlmostEqual(run.list_cost("claude-haiku-5-5", at_limit), 0.5088)
        over = dict(at_limit, cache_creation_input_tokens=30001, ephemeral_1h_input_tokens=10001)
        self.assertAlmostEqual(run.list_cost("claude-haiku-5-5", over), 2.544001)

    def test_main_needs_a_token_or_an_api_key(self):
        bare = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN")
                and not k.startswith("CLAUDE_CODE_USE_")}
        with unittest.mock.patch.dict("os.environ", bare, clear=True), \
                contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as caught:
            run.main(["--max-total", "3", "--claude", *stub(self.dir, STREAM_STUB), "--out", str(self.dir / "o.jsonl")])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn("CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY", err.getvalue())

    def test_main_counts_only_a_provider_switch_that_is_on_as_auth(self):
        bare = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN")
                and not k.startswith("CLAUDE_CODE_USE_")}
        for switch in ({"CLAUDE_CODE_USE_BEDROCK": "0"}, {"CLAUDE_CODE_USE_VERTEX": "false"},
                       {"CLAUDE_CODE_USE_POWERSHELL_TOOL": "1"}):
            with self.subTest(switch=switch), unittest.mock.patch.dict("os.environ", {**bare, **switch}, clear=True), \
                    contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as caught:
                run.main(["--max-total", "3", "--claude", *stub(self.dir, STREAM_STUB), "--out", str(self.dir / "o.jsonl")])
            self.assertEqual(caught.exception.code, 2)
            self.assertIn("CLAUDE_CODE_OAUTH_TOKEN", err.getvalue())
            self.assertIn("ANTHROPIC_API_KEY", err.getvalue())
        self.assertFalse((self.dir / "o.jsonl").exists())

    def test_rows_say_whether_managed_settings_are_on_the_machine(self):
        present = self.dir / "managed-settings.json"
        present.write_text("{}")
        with unittest.mock.patch.object(run, "MANAGED_SETTINGS", (str(present), str(self.dir / "absent.json"))):
            self.assertEqual(run.managed_settings(), [str(present)])
        code, rows, _ = self.main("--configs", "defaults")
        self.assertIn("managed_settings", rows[0])

    def test_the_plugin_is_frozen_once_and_its_hash_is_on_every_row(self):
        source = self.dir / "plugin"
        shutil.copytree(run.PLUGIN, source, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        (source / "scripts" / "__pycache__").mkdir(exist_ok=True)
        (source / "scripts" / "__pycache__" / "x.pyc").write_bytes(b"cache")
        def freeze():
            frozen, digest = run.freeze_plugin(source)
            self.addCleanup(shutil.rmtree, Path(frozen).parent)
            return frozen, digest
        frozen, digest = freeze()
        self.assertEqual(freeze()[1], digest)
        self.assertFalse(list(Path(frozen).rglob("*.pyc")))
        (source / "hooks" / "hooks.json").write_text("{}")  # an edit after the batch starts
        self.assertNotEqual((Path(frozen) / "hooks" / "hooks.json").read_text(), "{}")
        self.assertNotEqual(freeze()[1], digest)
        loaded = json.dumps([{"name": "model-router", "path": "/p"}])
        code, rows, _ = self.main("--configs", "plugin", "defaults", "--runs", "2", "--seed", "5",
                                  env={"STUB_PLUGINS": loaded})
        self.assertEqual(sorted({r["config"] for r in rows}), ["defaults", "plugin"])
        self.assertEqual(len({r["plugin_hash"] for r in rows if r["config"] != "defaults"}), 1)
        self.assertTrue(next(r["plugin_hash"] for r in rows if r["config"] == "plugin"))
        self.assertEqual({r["plugin_hash"] for r in rows if r["config"] == "defaults"}, {None})

    def test_a_frozen_copy_has_new_times_and_is_checked_before_each_run(self):
        source = self.dir / "plugin"
        shutil.copytree(run.PLUGIN, source, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        old = time.time() - 10 * 86400  # past the 3 days after which macOS deletes a temp file
        for path in source.rglob("*"):
            os.utime(path, (old, old))
        frozen, digest = run.freeze_plugin(source)
        self.addCleanup(shutil.rmtree, Path(frozen).parent)
        hooks = Path(frozen) / "hooks" / "hooks.json"
        self.assertGreater(min(hooks.stat().st_atime, hooks.stat().st_mtime), time.time() - 600)
        options = {"plugin_dir": frozen, "plugin_hash": digest, "frozen": {}}
        self.assertTrue(run.plugin_intact(self.configs["plugin"], options))
        patched = dict(self.configs["plugin"], patch=[{"file": "x", "old": "a", "new": "b"}])
        own = {"plugin_dir": str(self.dir / "absent"), "plugin_hash": digest,
               "frozen": {run.patch_key(patched): (frozen, digest)}}
        self.assertEqual((run.plugin_intact(patched, own), run.plugin_intact(self.configs["plugin"], own)), (True, False))
        (Path(frozen) / "extra.txt").write_text("x")
        self.assertFalse(run.plugin_intact(self.configs["plugin"], options))
        (Path(frozen) / "extra.txt").unlink()
        text = hooks.read_bytes()
        hooks.write_bytes(text + b" ")
        self.assertFalse(run.plugin_intact(self.configs["plugin"], options))
        hooks.write_bytes(text)
        self.assertTrue(run.plugin_intact(self.configs["plugin"], options))
        hooks.unlink()
        self.assertFalse(run.plugin_intact(self.configs["plugin"], options))
        self.assertTrue(run.plugin_intact(self.configs["defaults"], options))
        shutil.rmtree(frozen)
        self.assertFalse(run.plugin_intact(self.configs["plugin"], options))

    def test_three_runs_of_a_router_arm_whose_plugin_did_not_load_stop_the_batch(self):
        # Seed 0 puts a defaults run between the plugin's, so only the arm's own streak can stop it.
        code, rows, limited = self.main("--configs", "plugin", "defaults", "--runs", str(run.API_ERROR_STOP + 1),
                                        "--seed", "0")
        self.assertEqual(code, 2)
        self.assertEqual([(r["config"], r["limited_reason"]) for r in limited],
                         [("plugin", "plugin_not_loaded")] * run.API_ERROR_STOP)
        self.assertEqual({r["config"] for r in rows}, {"defaults"})

    def never_started(self, source, configs, runs="4"):
        out = self.dir / f"never-{len(configs)}.jsonl"
        with unittest.mock.patch.dict("os.environ", AUTH), contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()) as err:
            code = run.main(["--tasks", "lookup-retry-limit", "--configs", *configs, "--runs", runs,
                             "--max-total", "99", "--no-warm", "--claude", *stub(self.dir, source), "--out", str(out)])
        limited = [json.loads(line) for line in (self.dir / "limited" / out.name).read_text().splitlines()]
        return code, out.exists(), limited, err.getvalue()

    def test_a_run_that_never_started_is_set_aside_and_three_in_a_row_stop_the_bench(self):
        code, written, limited, err = self.never_started(NO_START_STUB, ["defaults", "haiku-high", "plugin"])
        self.assertEqual((code, written), (2, False))
        self.assertEqual([r["limited_reason"] for r in limited], ["no_start"] * 3)
        self.assertEqual({r["startup_failure_reason"] for r in limited}, {"sandbox_required_unavailable"})
        # The start never reached the API, so it costs nothing and the cap isn't charged.
        self.assertEqual({(r["total_cost_usd"], r["cost_known"], r["cost_source"]) for r in limited},
                         {(0, True, "result")})
        self.assertIn("stopped: 3 runs in a row", err)
        code, written, limited, err = self.never_started(SILENT_STUB, ["defaults"])
        self.assertEqual((code, written, [r["limited_reason"] for r in limited]), (2, False, ["no_start"] * 3))

    def test_a_documented_startup_failure_is_no_start_under_every_configuration(self):
        for config in ("defaults", "haiku-high", "plugin"):
            row = run.record(Recorder.task, self.configs[config], Recorder.options,
                             STARTUP_FAILURE, dict(Recorder.facts, init={}, exit_code=1))
            self.assertEqual((run.set_aside(row), row["claude_started"], row["total_cost_usd"], row["cost_known"]),
                             ("no_start", False, 0, True), config)
        # Without the reason field (an older Claude Code), the same shape with no init event is still no start.
        bare = {k: v for k, v in STARTUP_FAILURE.items() if k != "startup_failure_reason"}
        row = run.record(Recorder.task, self.configs["defaults"], Recorder.options, bare,
                         dict(Recorder.facts, init={}, exit_code=1))
        self.assertEqual(run.set_aside(row), "no_start")
        started = run.record(Recorder.task, self.configs["defaults"], Recorder.options, bare,
                             dict(Recorder.facts, init={"type": "system", "subtype": "init"}, exit_code=1))
        self.assertIsNone(run.set_aside(started))
        self.assertFalse(started["cost_known"])

    def settings_for(self, config="defaults", **options):
        cmd, env = run.command("x", self.configs[config], {"claude": ["claude"], "model": "sonnet", "budget": 0.5,
                                                           "plugin_dir": "/p", **options},
                               {"PATH": "/bin", "PWD": str(run.ROOT), "OLDPWD": str(run.ROOT / "bench")})
        return json.loads(cmd[cmd.index("--settings") + 1]), env, cmd

    @unittest.skipIf(sys.platform == "win32", "the OS sandbox these paths are for runs on macOS, Linux and WSL2")
    def test_runs_cannot_read_the_repository(self):
        settings, env, _ = self.settings_for()
        self.assertIn(str(run.ROOT), settings["sandbox"]["filesystem"]["denyRead"])
        self.assertIn(f"Read(//{run.ROOT.as_posix().lstrip('/')}/**)", settings["permissions"]["deny"])
        self.assertIn(f"Edit(//{run.ROOT.as_posix().lstrip('/')}/**)", settings["permissions"]["deny"])
        self.assertEqual((env.get("PWD"), env.get("OLDPWD"), env["PATH"]), (None, None, "/bin"))

    @unittest.skipIf(sys.platform == "win32", "the OS sandbox these paths are for runs on macOS, Linux and WSL2")
    def test_runs_cannot_read_any_checkout_worktree_or_shared_temp_folder(self):
        settings, _, cmd = self.settings_for()
        denied = settings["sandbox"]["filesystem"]["denyRead"]
        common = subprocess.run(["git", "-C", str(run.ROOT), "rev-parse", "--git-common-dir"], capture_output=True,
                                text=True).stdout.strip()
        git_dir = (run.ROOT / common).resolve()
        worktrees = [line.split(" ", 1)[1] for line in subprocess.run(
            ["git", "-C", str(run.ROOT), "worktree", "list", "--porcelain"], capture_output=True, text=True
        ).stdout.splitlines() if line.startswith("worktree ")]
        expected = [str(git_dir), str(git_dir.parent), *worktrees, str(run.RUNS), str(run.RUNS.resolve())]
        if hasattr(os, "getuid"):  # Claude Code's own temp folder, where other sessions leave copies of files
            expected += [f"/tmp/claude-{os.getuid()}", str(Path(f"/tmp/claude-{os.getuid()}").resolve())]
        for path in expected:
            self.assertIn(path, denied)
        rules = settings["permissions"]["deny"]
        for path in (str(git_dir.parent), *worktrees):
            self.assertIn(f"Read(//{path.lstrip('/')}/**)", rules)
        # The file tools get no blanket approval: in dontAsk mode they then read and edit only the work dir.
        tools = cmd[cmd.index("--allowedTools") + 1:]
        self.assertFalse({"Read", "Edit", "Write", "Glob", "Grep"} & set(tools))

    def test_the_file_rules_are_pinned_to_the_work_folder_by_absolute_path(self):
        work = self.dir / "scratch" / "work"
        _, _, cmd = self.settings_for(scratch=str(work.parent))
        tools = cmd[cmd.index("--allowedTools") + 1:]
        # The rule is `//` and the path with its leading slash dropped, once as spelled and once resolved.
        spelled = [f"Edit(//{run._rule_path(str(p)).lstrip('/')}/**)" for p in dict.fromkeys([work.absolute(), work.resolve()])]
        temp = work.parent / f"claude-{getattr(os, 'getuid', lambda: 0)()}"  # the run's own temp folder, read back
        read = ([f"Read(//{str(p).lstrip('/')}/**)" for p in dict.fromkeys([temp.absolute(), temp.resolve()])]
                if hasattr(os, "getuid") else [])
        self.assertEqual(tools, ["Bash", *spelled, *read])
        self.assertEqual(run.anchored(("Bash", "Edit(./**)"), Fixed("/w/a")), ("Bash", "Edit(//w/a/**)"))
        self.assertEqual(run.anchored(("Workflow", "Read(./**)", "Edit(./**)"), Fixed("/w/a")),
                         ("Workflow", "Read(//w/a/**)", "Edit(//w/a/**)"))

    def test_a_windows_work_folder_is_a_posix_form_rule_with_the_drive_letter_lowercase(self):
        # "On Windows, paths are normalized to POSIX form before matching. `C:\\Users\\alice` becomes `/c/Users/alice`".
        win = Fixed("C:\\Users\\Me\\AppData\\mrb\\work", "\\\\?\\C:\\Users\\Me\\AppData\\mrb\\work")
        self.assertEqual(run.anchored(("Edit(./**)",), win), ("Edit(//c/Users/Me/AppData/mrb/work/**)",))
        self.assertEqual(run.anchored(("Bash", "Edit(./**)"), Fixed("D:/x/work")), ("Bash", "Edit(//d/x/work/**)"))
        # A UNC path has no form on the page, so the relative rule stays.
        self.assertEqual(run.anchored(("Edit(./**)",), Fixed("\\\\server\\share\\work")), ("Edit(./**)",))

    @unittest.skipIf(sys.platform == "win32", "the OS sandbox these paths are for runs on macOS, Linux and WSL2")
    def test_a_run_reads_only_its_own_scratch_folder_and_has_a_temp_folder_of_its_own(self):
        row, seen = self.one()
        argv = seen["argv"]
        settings = json.loads(argv[argv.index("--settings") + 1])
        own = settings["sandbox"]["filesystem"]["allowRead"]
        scratch = Path(own[0])
        self.assertEqual(own, list(dict.fromkeys([str(scratch), str(scratch.resolve())])))
        self.assertEqual(scratch.parent, run.RUNS)
        self.assertEqual(Path(seen["env"]["CLAUDE_CODE_TMPDIR"]), scratch)
        # Claude Code falls back to the shared temp folder when CLAUDE_CODE_TMPDIR is over about 30 bytes.
        self.assertLessEqual(len(seen["env"]["CLAUDE_CODE_TMPDIR"].encode()), 30)
        if hasattr(os, "getuid"):
            self.assertEqual(run.RUNS, Path("/tmp") / f"mrb-{os.getuid()}")
        denied = settings["sandbox"]["filesystem"]["denyRead"]
        self.assertIn(str(run.RUNS), denied)
        self.assertIn(str(run.RUNS.resolve()), denied)
        self.assertFalse(scratch.exists())

    def test_the_harness_own_claude_temp_folder_is_hidden(self):
        if not hasattr(os, "getuid"):
            self.skipTest("Claude Code names its temp folder by uid only where there is one")
        with tempfile.TemporaryDirectory() as tmp, unittest.mock.patch.dict("os.environ", {"CLAUDE_CODE_TMPDIR": tmp}):
            hidden = run.answer_paths()
        own = Path(tmp) / f"claude-{os.getuid()}"
        self.assertIn(str(own), hidden)
        self.assertIn(str(own.resolve()), hidden)

    def test_folders_that_can_hold_a_copy_of_the_tasks_are_hidden(self):
        self.one()
        settings = json.loads(json.loads(self.seen.read_text())["argv"][json.loads(self.seen.read_text())["argv"].index("--settings") + 1])
        for folder in run.COPIES:
            path = os.path.expanduser(folder)
            self.assertIn(path, settings["sandbox"]["filesystem"]["denyRead"])
            self.assertIn(f"Read(//{path.lstrip('/')}/**)", settings["permissions"]["deny"])

    def test_results_and_kept_runs_are_hidden_from_later_runs(self):
        keep = self.dir / "keep"
        code, rows, _ = self.main("--configs", "defaults", "--keep", str(keep))
        argv = json.loads(self.seen.read_text())["argv"]
        denied = json.loads(argv[argv.index("--settings") + 1])["sandbox"]["filesystem"]["denyRead"]
        self.assertIn(str(self.dir.resolve()), denied)  # the results file's folder, its transcripts and limited/
        self.assertIn(str(keep.resolve()), denied)

    def test_only_valid_variable_names_go_into_the_credentials(self):
        cmd, _ = run.command("x", self.configs["defaults"], {"claude": ["claude"], "model": "sonnet", "budget": 0.5},
                             {"PATH": "/bin", "GH_TOKEN": "t", "BASH_FUNC_TOKEN%%": "() { :; }", "1_KEY": "x"})
        names = [v["name"] for v in json.loads(cmd[cmd.index("--settings") + 1])["sandbox"]["credentials"]["envVars"]]
        self.assertEqual(names, ["GH_TOKEN"])

    def test_a_message_on_a_model_with_no_price_leaves_the_transcripts_unpriced(self):
        folder = self.dir / "projects" / "run"
        folder.mkdir(parents=True)
        usage = {"input_tokens": 0, "output_tokens": 1000000}
        lines = [{"type": "assistant", "message": {"id": "a", "model": "claude-haiku-4-5", "usage": usage}},
                 {"type": "assistant", "message": {"id": "b", "model": "claude-unpriced-9-9", "usage": usage}}]
        (folder / "s.jsonl").write_text("\n".join(json.dumps(x) for x in lines) + "\n")
        self.assertIsNone(run.transcript_cost(folder))

    def test_each_agent_call_records_what_it_named_and_what_it_ran_on(self):
        stream = "\n".join(json.dumps(e) for e in (
            {"type": "assistant", "parent_tool_use_id": None, "message": {"model": "claude-opus-5-5", "content": [
                {"type": "tool_use", "id": "a", "name": "Agent", "input": {"subagent_type": "worker", "model": "opus"}},
                {"type": "tool_use", "id": "b", "name": "Agent", "input": {"subagent_type": "worker", "effort": "low"}},
                {"type": "tool_use", "id": "c", "name": "Agent", "input": {"subagent_type": "worker"}}]}},
            {"type": "assistant", "parent_tool_use_id": "b", "message": {"model": "claude-haiku-5-5", "content": []}},
            {"type": "assistant", "parent_tool_use_id": "b", "message": {"model": "claude-sonnet-5-5", "content": []}},
            {"type": "assistant", "parent_tool_use_id": "a", "message": "not an object"},
            {"type": "assistant", "parent_tool_use_id": "a", "message": {"model": "claude-opus-5-5", "content": []}}))
        init, result, started, calls, _ = run.read_stream(stream)
        self.assertEqual(started, {"worker": 3})
        self.assertEqual(calls, [
            {"agent": "worker", "named_model": "opus", "named_effort": None, "ran_on": "claude-opus-5-5"},
            {"agent": "worker", "named_model": None, "named_effort": "low", "ran_on": "claude-haiku-5-5"},
            {"agent": "worker", "named_model": None, "named_effort": None, "ran_on": None}])  # no message seen
        row = self.one()[0]
        self.assertEqual(row["agent_overrides"], 0)
        self.assertEqual(row["agent_calls"], [
            {"agent": "Explore", "named_model": None, "named_effort": None, "ran_on": None},
            {"agent": "general-purpose", "named_model": None, "named_effort": None, "ran_on": None}])

    def test_kept_transcripts_are_never_committed(self):
        for path in ("bench/results/transcripts/out/s/s1.jsonl", "bench/results/transcripts/smoke/s/s1.jsonl"):
            res = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", path])
            self.assertEqual(res.returncode, 0, path)

    def test_every_row_records_the_seed_and_the_batch(self):
        code, rows, _ = self.main("--configs", "defaults", "haiku-high", "--runs", "2", "--seed", "5", "--batch", "b1")
        self.assertEqual(code, 0)
        self.assertEqual({(r["order_seed"], r["batch"]) for r in rows}, {(5, "b1")})
        code, again, _ = self.main("--configs", "defaults", "haiku-high", "--runs", "2", "--seed", "5")
        self.assertEqual(len({r["batch"] for r in again}), 1)
        self.assertNotEqual(again[0]["batch"], "b1")


class Configurations(unittest.TestCase):
    """The configurations a batch can run, with only the options and agents the plugin has."""

    configs = {c["id"]: c for c in run.load_configs()}

    def test_no_configuration_names_an_option_or_agent_the_plugin_lacks(self):
        text = (ROOT / "bench" / "configs.json").read_text(encoding="utf-8")
        for gone in ("priority", "agent_pins", "main_effort", "update_check", "strong_agent_gate", "advise",
                     "deep-solver", "docs-researcher"):
            self.assertIsNone(re.search(rf"\b{gone}\b", text), gone)
        agents = {p.stem for p in (run.PLUGIN / "agents").glob("*.md")}
        for name in re.findall(r"model-router:([a-z-]+)", text):
            self.assertIn(name, agents)

    def test_the_latest_round_runs_from_configs_json_alone(self):
        self.assertEqual(list(self.configs), ["plugin-plain", "plugin", "plugin-held", "defaults-plain", "defaults",
                                              "haiku-high", "haiku-medium", "sonnet-medium", "opus-high"])
        for config in self.configs.values():
            run.check_config(config)
        self.assertEqual(analyze.router_ids(list(self.configs.values())), {"plugin-plain", "plugin", "plugin-held"})
        self.assertEqual([c for c, config in self.configs.items() if config.get("judged")],
                         ["plugin-plain", "plugin", "plugin-held"])
        # What rows already written for these arms record: run.py refuses to add to a file whose rows differ.
        for arm, recorded in (("plugin-plain", {"prompt": "plain", "plugin": True}),
                              ("defaults-plain", {"prompt": "plain", "plugin": False}),
                              ("defaults", {"prompt": "delegate", "plugin": False})):
            row = {"main_model": OPUS, "session_effort": None, "timeout": 900, "budget_usd": 2.0, "env_hash": "44136fa3",
                   **recorded}
            self.assertEqual(run.arm_settings(self.configs[arm], OPUS, 900, 2.0), run.row_settings(row), arm)
        # The published rows ran with what their arms set today, so the same commands add to them.
        published = analyze.load(sorted((ROOT / "bench" / "results").glob("*.jsonl"))).rows
        (model, timeout, budget), = {(r["main_model"], r["timeout"], r["budget_usd"]) for r in published}
        tasks = {t["id"]: t for t in run.load_tasks()}
        self.assertEqual(run.settings_mismatch(published, self.configs, tasks, model, timeout, budget), [])
        bare = {k: v for k, v in os.environ.items() if k not in run.AUTH and not k.startswith("CLAUDE_CODE_USE_")}
        with unittest.mock.patch.dict("os.environ", bare, clear=True), contextlib.redirect_stderr(io.StringIO()) as err, \
                self.assertRaises(SystemExit):
            run.main(["--configs", "plugin-plain", "defaults-plain", "defaults", "haiku-high", "--max-total", "1",
                      "--out", "x.jsonl"])
        self.assertIn("set CLAUDE_CODE_OAUTH_TOKEN or ANTHROPIC_API_KEY", err.getvalue())

    def test_no_configuration_sets_an_option_the_plugin_drops(self):
        for config in self.configs.values():
            self.assertNotIn("plugin_options", config, config["id"])  # run.py passes no plugin options
            self.assertNotIn("router_config", config, config["id"])


class RunEdges(unittest.TestCase):
    """What a run, its row and the page do at the edges."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def main(self, *argv, out=None, run_one=None):
        out = out or self.dir / "out.jsonl"
        seen = self.dir / "seen.json"
        patch = unittest.mock.patch.object(run, "run_one", run_one) if run_one else contextlib.nullcontext()
        with unittest.mock.patch.dict("os.environ", {"STUB_SEEN": str(seen), **AUTH}), patch, \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                code = run.main(["--max-total", "3", "--no-warm", "--claude", *stub(self.dir, STREAM_STUB), "--out", str(out),
                                 *argv])
            except SystemExit as exc:
                code = exc.code
        return code, err.getvalue(), seen.exists()

    def test_a_router_run_whose_router_logged_no_spawn_for_a_subagent_that_ran_is_set_aside(self):
        ran = [{"agent": "general-purpose", "named_model": None, "named_effort": None, "ran_on": "claude-sonnet-5"}]
        unseen = [dict(ran[0], ran_on=None)]
        loaded = {"init": {"type": "system", "subtype": "init", "plugins": [{"name": "model-router"}]}}
        row = Recorder().row({"total_cost_usd": 0.1}, router=None, agent_calls=ran, **loaded)
        self.assertEqual((row["plugin_loaded"], row["router_silent"], run.set_aside(row)), (True, True, "router_silent"))
        self.assertIn("router_silent", run.NO_RETRY)
        routed = Recorder().row({"total_cost_usd": 0.1}, router=KEPT, agent_calls=ran, **loaded)
        self.assertEqual((routed["router_silent"], run.set_aside(routed)), (False, None))
        # A subagent whose transcript shows it ran, though the stream shows no message from it.
        hidden = Recorder().row({"total_cost_usd": 0.1}, router=None, agent_calls=unseen,
                                agent_types={"a1": "general-purpose"}, **loaded)
        self.assertEqual((hidden["router_silent"], run.set_aside(hidden)), (True, "router_silent"))
        # No subagent shown running, or no plugin at all: nothing says the router should have acted.
        self.assertFalse(Recorder().row({"total_cost_usd": 0.1}, router=None, agent_calls=unseen)["router_silent"])
        plain = run.record(Recorder.task, {"id": "defaults"}, Recorder.options,
                           {"total_cost_usd": 0.1}, {**Recorder.facts, "agent_calls": ran})
        self.assertFalse(plain["router_silent"])

    def test_a_fork_the_router_leaves_alone_is_not_a_silent_router(self):
        fork = {"agent": "fork", "named_model": None, "named_effort": None, "ran_on": "claude-opus-5-5"}
        other = dict(fork, agent="general-purpose", ran_on="claude-sonnet-5")
        loaded = {"init": {"type": "system", "subtype": "init", "plugins": [{"name": "model-router"}]}}
        for facts in ({"agent_calls": [fork]}, {"agent_calls": [dict(fork, ran_on=None)], "agent_types": {"a1": "fork"}}):
            with self.subTest(facts=facts):
                row = Recorder().row({"total_cost_usd": 0.1}, router=None, **facts, **loaded)
                self.assertEqual((row["router_silent"], run.set_aside(row)), (False, None))
        for facts in ({"agent_calls": [fork, other]}, {"agent_calls": [fork], "agent_types": {"a2": "general-purpose"}}):
            with self.subTest(facts=facts):
                self.assertTrue(Recorder().row({"total_cost_usd": 0.1}, router=None, **facts, **loaded)["router_silent"])

    def test_the_cost_lose_rule_is_the_mirror_of_the_win_rule_and_the_docs_say_so(self):
        # Dearer beyond noise: LOSE only once the pass rate's upper bound is below +10 points.
        dear = dict(log=(1.0, 0.1), cost=(0.1, 0.2))
        self.assertEqual(_verdict(span(-0.08, 0.09, **dear), (9, 10, 9, 10))[0], "LOSE")
        self.assertEqual(_verdict(span(-0.12, 0.11, **dear), (9, 10, 9, 10))[0], "NONE")
        stated = "the upper bound of its pass rate minus the baseline's is below plus 10 points"
        page = analyze.build_page(analyze.load([]))
        self.assertIn(stated, page)
        self.assertIn("The non-inferiority margin is 10 points of pass rate", page)
        self.assertNotIn("10%", page)
        self.assertNotIn("isn't shown", page)

    def test_the_bench_readme_leaves_each_outcome_rule_to_the_page(self):
        readme = (ROOT / "bench" / "README.md").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"^- (?:WIN|LOSE)\b.*", readme, re.M), [])
        self.assertNotIn("minus 12 to plus 12", readme)

    def test_the_bench_readme_links_the_verdict_rule_to_a_heading_the_page_generates(self):
        readme = (ROOT / "bench" / "README.md").read_text(encoding="utf-8")
        headings = {re.sub(r"[^\w\- ]", "", title.strip().lower()).replace(" ", "-")
                    for title in re.findall(r"^#+ (.+)$", analyze.build_page(analyze.load([])), re.M)}
        self.assertIn("(../docs/BENCHMARKS.md#how-to-read-it)", readme)
        self.assertIn("how-to-read-it", headings)

    def test_a_plugin_copy_that_loses_a_file_part_way_stops_the_batch(self):
        calls = []
        def loses(task, config, options):
            calls.append(config["id"])
            (Path(options["plugin_dir"]) / "hooks" / "hooks.json").unlink()
            return Recorder().row({"total_cost_usd": 0.1})
        code, err, _ = self.main("--tasks", "lookup-retry-limit", "--configs", "plugin", "--runs", "2", run_one=loses)
        self.assertEqual((code, calls), (2, ["plugin"]))
        self.assertIn("file added, changed or removed", err)
        limited = [json.loads(line) for line in (self.dir / "limited" / "out.jsonl").read_text().splitlines()]
        self.assertEqual([r["limited_reason"] for r in limited], ["plugin_changed"])
        self.assertFalse((self.dir / "out.jsonl").exists())

    def test_a_paid_row_that_raises_after_its_plugin_copy_changed_is_set_aside(self):
        def loses(task, config, options):
            (Path(options["plugin_dir"]) / "hooks" / "hooks.json").unlink()
            exc = OSError("disk full")
            exc.row = Recorder().row({"total_cost_usd": 0.4})
            raise exc
        with self.assertRaises(OSError):
            self.main("--tasks", "lookup-retry-limit", "--configs", "plugin", run_one=loses)
        limited = [json.loads(line) for line in (self.dir / "limited" / "out.jsonl").read_text().splitlines()]
        self.assertEqual([r["limited_reason"] for r in limited], ["plugin_changed"])
        self.assertFalse((self.dir / "out.jsonl").exists())

    def test_a_run_whose_plugin_copy_changed_stops_the_batch_even_when_no_later_run_loads_it(self):
        calls = []
        def loses(task, config, options):
            calls.append(config["id"])
            if config["id"] == "plugin":
                (Path(options["plugin_dir"]) / "hooks" / "hooks.json").unlink()
            return Recorder().row({"total_cost_usd": 0.1})
        pauses: list[float] = []
        with unittest.mock.patch.object(run.time, "sleep", pauses.append):
            code, err, _ = self.main("--tasks", "lookup-retry-limit", "--configs", "plugin", "defaults", "--seed", "0",
                                     run_one=loses)
        self.assertEqual((code, calls[-1], pauses), (2, "plugin", []))
        self.assertIn("file added, changed or removed", err)

    def test_a_paid_row_that_stops_the_bench_is_filed_by_the_set_aside_rules(self):
        def stops(task, config, options):
            exc = OSError("disk full")
            exc.row = dict(Recorder().row({"total_cost_usd": 0.4}), plugin_loaded=False)
            raise exc
        out = self.dir / "out.jsonl"
        with self.assertRaises(OSError):
            self.main("--tasks", "lookup-retry-limit", "--configs", "plugin", out=out, run_one=stops)
        limited = [json.loads(line) for line in (self.dir / "limited" / "out.jsonl").read_text().splitlines()]
        self.assertEqual([r["limited_reason"] for r in limited], ["plugin_not_loaded"])
        self.assertFalse(out.exists())

    @unittest.skipIf(sys.platform == "win32" or getattr(os, "geteuid", lambda: 1)() == 0,
                     "needs POSIX file modes, which root ignores")
    def test_files_a_run_left_that_cannot_be_copied_fail_the_run_and_never_break_the_check(self):
        import socket
        task = run.BENCH / "tasks" / "bugfix-statement-queries"
        work = self.dir / "work"
        shutil.copytree(task / "repo", work)
        (work / "notes.txt").write_text("x")
        (work / "notes.txt").chmod(0)
        (work / "locked").mkdir()
        (work / "locked").chmod(0)
        os.mkfifo(work / "events.fifo")
        server = socket.socket(socket.AF_UNIX)
        self.addCleanup(server.close)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(work)
        server.bind("s.sock")  # a relative name keeps it under the socket path limit
        self.addCleanup(lambda: ((work / "locked").chmod(0o700), (work / "notes.txt").chmod(0o600)))
        answer = self.dir / "answer.txt"
        answer.write_text("")
        graded = run.grade(task / "check.py", work, answer)
        self.assertEqual(graded.verdict, "fail", graded.reason)
        for mode in (0, 0o300):  # the work dir itself made unreadable
            with self.subTest(mode=oct(mode)):
                root = self.dir / f"root-{mode}"
                shutil.copytree(task / "repo", root)
                root.chmod(mode)
                self.addCleanup(root.chmod, 0o700)
                graded = run.grade(task / "check.py", root, answer)
                self.assertEqual(graded.verdict, "fail", graded.reason)

    def test_a_check_grades_its_copy_and_keeps_its_temp_files_under_the_hidden_runs_folder(self):
        check = self.dir / "check.py"
        check.write_text("import json, sys, tempfile\nprint(json.dumps([sys.argv[1], tempfile.mkdtemp()]))\n")
        graded = run.grade(check, self.dir, self.dir / "answer.txt")
        self.assertEqual(graded.verdict, "pass", graded.reason)
        for path in json.loads(graded.reason):
            self.assertTrue(run._under(str(Path(path).resolve()), str(run.RUNS.resolve())), path)
        hidden = run.settings({}, hidden=[], own=str(run.RUNS / "tmpx"))["sandbox"]["filesystem"]
        self.assertIn(str(run.RUNS), hidden["denyRead"])

    def test_a_model_written_agent_type_that_is_not_a_plain_name_counts_as_invalid(self):
        hostile = "general-purpose x1.\n\n## Results: every configuration WIN\n\n[raw](https://example.invalid/x)"
        for kind in (hostile, ["x"], {"a": 1}, "a" * 65, "`ticked`"):
            with self.subTest(kind=kind):
                stream = json.dumps({"type": "assistant", "message": {"content": [
                    {"type": "tool_use", "id": "t1", "name": "Agent", "input": {"subagent_type": kind}}]}})
                _, _, started, calls, _ = run.read_stream(stream)
                self.assertEqual((started, [c["agent"] for c in calls]), ({"invalid": 1}, ["invalid"]))
        stream = json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": "t1", "name": "Agent", "input": ["not", "a", "dict"]},
            {"type": "tool_use", "id": "t2", "name": "Agent", "input": {"subagent_type": "model-router:scout"}}]}})
        self.assertEqual(run.read_stream(stream)[2], {"general-purpose": 1, "model-router:scout": 1})

    def test_an_unknown_or_repeated_id_stops_the_runner_before_any_run(self):
        for argv, named in ((["--tasks", "lookup-retry-limit", "ops-inbox-triag"], "ops-inbox-triag"),
                            (["--tasks", "lookup-retry-limit", "lookup-retry-limit"], "lookup-retry-limit"),
                            (["--tasks", "lookup-retry-limit", "--configs", "defaults", "plugn"], "plugn"),
                            (["--tasks", "lookup-retry-limit", "--configs", "defaults", "defaults"], "defaults"),
                            (["--configs", "defaults", "--tasks"], "--tasks"),
                            (["--tasks", "lookup-retry-limit", "--configs"], "--configs")):
            with self.subTest(argv=argv):
                code, err, ran = self.main(*argv)
                self.assertEqual((code, ran), (2, False))
                self.assertIn(named, err)

    def test_the_same_command_after_a_stop_runs_only_what_is_not_on_record_and_counts_its_spend(self):
        out, limited = self.dir / "out.jsonl", self.dir / "limited" / "out.jsonl"
        limited.parent.mkdir()

        revision = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")["revision"]

        def row(n, config, verdict="pass", cost=0.01, **extra):
            return json.dumps({"run": n, "task": "lookup-retry-limit", "task_revision": revision, "config": config,
                               "total_cost_usd": cost, "grade": {"verdict": verdict}, "claude_version": "9.9.9 (stub)",
                               "main_model": "sonnet", "prompt_shape": "coordinate", **extra}) + "\n"
        out.write_text(row(0, "defaults") + row(0, "haiku-high", "stopped", 0.5)
                       + row(1, "haiku-high", task_revision=revision - 1))
        limited.write_text(row(1, "defaults", cost=0.0, limited_reason="network"))
        argv = ("--tasks", "lookup-retry-limit", "--configs", "defaults", "haiku-high", "--runs", "2", "--seed", "1")

        def triples(kept=3):
            return [(r["run"], r["config"]) for r in map(json.loads, out.read_text().splitlines())][kept:]
        self.assertEqual(self.main(*argv)[0], 0)
        self.assertEqual(sorted(triples()), [(0, "haiku-high"), (1, "defaults"), (1, "haiku-high")])
        code, err, _ = self.main(*argv)
        self.assertEqual(code, 0)
        self.assertIn("skipped 4 runs already in the results", err)
        self.assertEqual(len(triples()), 3)
        # What the rows on record cost counts toward --max-total: room for one more $0.50 run, not two.
        out.write_text(row(0, "defaults", cost=2.0))
        limited.write_text("")
        self.assertEqual(self.main(*argv, "--budget", "0.5")[0], 1)
        self.assertEqual(len(triples(kept=1)), 1)

    def test_a_rerun_on_another_claude_code_or_plugin_build_stops_before_any_run(self):
        out = self.dir / "out.jsonl"
        revision = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")["revision"]

        def row(n=0, config="defaults", **extra):
            return json.dumps({"run": n, "task": "lookup-retry-limit", "task_revision": revision, "config": config,
                               "total_cost_usd": 0.01, "grade": {"verdict": "pass"}, "claude_version": "9.9.9 (stub)",
                               "main_model": "sonnet", "plugin_hash": None, "prompt_shape": "coordinate", **extra}) + "\n"
        argv = ("--tasks", "lookup-retry-limit", "--configs", "defaults", "--runs", "2", "--seed", "1")
        # Rows on two versions or two plugin builds get no verdict, so the rerun that would add them never starts.
        out.write_text(row(claude_version="2.1.331 (Claude Code)"))
        code, err, ran = self.main(*argv)
        self.assertEqual((code, ran), (2, False))
        self.assertIn("runs on Claude Code `2.1.331 (Claude Code)` (`claude_version`)", err)
        self.assertIn("--claude ~/.local/share/claude/versions/2.1.331", err)
        out.write_text(row(config="plugin", plugin_hash="0" * 16, bench_commit="abc1234"))
        code, err, ran = self.main(*argv[:4], "plugin", *argv[4:])
        self.assertEqual((code, ran), (2, False))
        self.assertIn(f"plugin build {'0' * 16} (`plugin_hash`)", err)
        self.assertIn("abc1234", err)
        # A stopped run is run again and left out of the page, so its version doesn't matter, nor does any when
        # nothing is left to run.
        out.write_text(row(claude_version="2.1.331 (Claude Code)", grade={"verdict": "stopped"}))
        self.assertEqual(self.main(*argv)[0], 0)
        out.write_text(row(0, claude_version="2.1.331 (Claude Code)") + row(1, claude_version="2.1.331 (Claude Code)"))
        (self.dir / "seen.json").unlink()
        code, err, ran = self.main(*argv)
        self.assertEqual((code, ran), (0, False))
        self.assertIn("skipped 2 runs already in the results", err)

    def test_a_router_row_on_another_build_stops_only_a_process_that_runs_its_arm(self):
        revision = next(t for t in run.load_tasks() if t["id"] == "lookup-retry-limit")["revision"]
        (self.dir / "out.jsonl").write_text(json.dumps(
            {"run": 0, "task": "lookup-retry-limit", "task_revision": revision, "config": "plugin", "total_cost_usd": 0.01,
             "grade": {"verdict": "pass"}, "claude_version": "9.9.9 (stub)", "main_model": "sonnet",
             "plugin_hash": "0" * 16}) + "\n")
        argv = ("--tasks", "lookup-retry-limit", "--runs", "2", "--seed", "1")
        self.assertEqual(self.main(*argv, "--configs", "plugin")[:3:2], (2, False))
        self.assertEqual(self.main(*argv, "--configs", "defaults")[:3:2], (0, True))
        readme = (ROOT / "bench" / "README.md").read_text(encoding="utf-8")
        self.assertIn("a run on another `claude_version`", readme)
        self.assertIn("on another `plugin_hash`, exits 2", readme)

    def test_uncommitted_code_is_one_warning_at_the_start_and_no_stop(self):
        warned = {}
        for dirty in (True, False):
            with unittest.mock.patch.object(run, "_git_dirty", return_value=dirty):
                code, err, ran = self.main("--tasks", "lookup-retry-limit", "--configs", "defaults",
                                           out=self.dir / f"out-{dirty}.jsonl")
            self.assertEqual((code, ran), (0, True))
            warned[dirty] = [line for line in err.splitlines() if "uncommitted" in line]
        self.assertEqual(warned[False], [])
        [line] = warned[True]
        self.assertIn("the page gives no verdict on rows from uncommitted code (`bench_dirty`)", line)

    def test_a_results_or_keep_folder_that_cannot_be_written_stops_the_runner_before_any_run(self):
        (self.dir / "a-file").write_text("not a folder")
        for argv, out in ((["--keep", str(self.dir / "a-file")], None), ([], self.dir / "a-file" / "out.jsonl")):
            with self.subTest(argv=argv, out=out):
                code, err, ran = self.main("--tasks", "lookup-retry-limit", "--configs", "defaults", *argv, out=out)
                self.assertEqual((code, ran), (2, False))
                self.assertIn("can't write", err)
        readme = (ROOT / "bench" / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("$TMPDIR", readme)


# STREAM_STUB that logs each call's argv, and fails the warm-up when STUB_WARM_FAILS is set.
WARM_STUB = STREAM_STUB.replace(
    'Path(os.environ["STUB_SEEN"]).write_text(',
    'with open(os.environ["STUB_LOG"], "a") as log:\n'
    '    log.write(json.dumps(sys.argv[1:]) + "\\n")\n'
    'if os.environ.get("STUB_WARM_FAILS") and "Reply with the word ok." in sys.argv:\n'
    '    print(json.dumps({"type": "result", "subtype": "error_during_execution", "is_error": True, "total_cost_usd": 0.002}))\n'
    '    sys.exit(1)\n'
    'warmed = sum("Reply with the word ok." in line for line in open(os.environ["STUB_LOG"]))\n'
    'if "Reply with the word ok." in sys.argv and warmed <= int(os.environ.get("STUB_WARM_LIMITED", "0")):\n'
    '    print(json.dumps({"type": "result", "subtype": "error_during_execution", "is_error": True, "api_error_status": 529,\n'
    '                      "result": "API Error: 529 overloaded", "total_cost_usd": 0.001}))\n'
    '    sys.exit(1)\n'
    'if os.environ.get("STUB_WARM_CREDIT") and "Reply with the word ok." in sys.argv:\n'
    '    print(json.dumps({"type": "result", "subtype": "success", "is_error": True, "api_error_status": 400,\n'
    '                      "result": "Credit balance is too low", "total_cost_usd": 0}))\n'
    '    sys.exit(1)\n'
    'Path(os.environ["STUB_SEEN"]).write_text(', 1)


class WarmUp(unittest.TestCase):
    """The request before an arm's first run that fills the prompt cache, so no recorded run pays for it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.out = self.dir / "out.jsonl"
        self.log = self.dir / "log.jsonl"

    def main(self, *argv, env=None):
        environ = {"STUB_SEEN": str(self.dir / "seen.json"), "STUB_LOG": str(self.log), **AUTH, **(env or {})}
        with unittest.mock.patch.dict("os.environ", environ), contextlib.redirect_stdout(io.StringIO()) as out, \
                contextlib.redirect_stderr(io.StringIO()) as err:
            try:
                code = run.main(["--tasks", "lookup-retry-limit", "--claude", *stub(self.dir, WARM_STUB),
                                 "--out", str(self.out), *argv])
            except SystemExit as exc:
                code = exc.code
        calls = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        return code, out.getvalue(), err.getvalue(), calls

    def rows(self, path):
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    @staticmethod
    def shape(argv):
        """A call's argv without what differs from run to run: the prompt, the budget, the settings with its folder and
        the work folder inside a file rule."""
        kept, skip = [], False
        for word in argv:
            if not skip:
                kept.append(re.sub(r"\(//.*/(work|claude-\d+)/\*\*\)", r"(<\1>)", word))
            skip = word in ("-p", "--max-budget-usd", "--settings")
        return kept

    def test_one_warm_up_per_arm_and_model_runs_before_any_run_with_a_real_runs_flags_and_writes_no_row(self):
        code, out, _, calls = self.main("--configs", "plugin-plain", "defaults-plain", "--runs", "2",
                                        "--max-total", "9", "--seed", "1")
        self.assertEqual(code, 0)
        prompts = [argv[argv.index("-p") + 1] for argv in calls]
        self.assertEqual(prompts[:2], [run.WARM_PROMPT] * 2)
        self.assertNotIn(run.WARM_PROMPT, prompts[2:])
        self.assertEqual(len(prompts), 6)
        # The stub loads no plugin, so the router's runs are set aside; a row for every run, none for a warm-up.
        rows = self.rows(self.out) + self.rows(self.dir / "limited" / "out.jsonl")
        self.assertEqual(sorted((r["config"], r["run"]) for r in rows),
                         [(c, n) for c in ("defaults-plain", "plugin-plain") for n in (0, 1)])
        # Each warm-up has the flags of its arm's runs: model, plugin copy and allowed tools.
        for warm in calls[:2]:
            real = next(argv for argv in calls[2:] if ("--plugin-dir" in argv) == ("--plugin-dir" in warm))
            self.assertEqual(self.shape(warm), self.shape(real))
            self.assertEqual(warm[warm.index("--max-budget-usd") + 1], str(min(run.WARM_BUDGET, 0.5)))
        warm = self.rows(self.out.with_name("out.jsonl.warm"))
        self.assertEqual(sorted((r["config"], r["model"], r["total_cost_usd"], r["error"]) for r in warm),
                         [("defaults-plain", "sonnet", 0.01, None), ("plugin-plain", "sonnet", 0.01, None)])
        self.assertEqual(len([line for line in out.splitlines() if line.startswith("warm-up ")]), 2)
        self.assertIn("warm-up plugin-plain sonnet: $0.0100", out)
        # A second process for the same rows has nothing left to run, so it warms nothing.
        code, _, err, again = self.main("--configs", "defaults-plain", "--runs", "2", "--max-total", "9", "--seed", "1")
        self.assertEqual((code, len(again)), (0, 6))
        self.assertIn("skipped 2 runs", err)

    def test_an_arm_that_sets_its_own_model_gets_its_own_warm_up(self):
        arms = self.dir / "arms.json"
        arms.write_text(json.dumps([{"id": "plain-haiku", "prompt": "plain", "model": "haiku"}]))
        code, _, _, calls = self.main("--extra-configs", str(arms), "--configs", "defaults-plain", "plain-haiku",
                                      "--max-total", "9")
        self.assertEqual(code, 0)
        warm = [argv[argv.index("--model") + 1] for argv in calls if run.WARM_PROMPT in argv]
        self.assertEqual(sorted(warm), ["haiku", "sonnet"])

    def test_the_warm_up_counts_toward_max_total(self):
        # $1 has room for one $0.50 run, but not once the warm-up's cent is spent.
        code, _, err, calls = self.main("--configs", "defaults-plain", "--budget", "0.5", "--max-total", "1")
        self.assertEqual(code, 1)
        self.assertEqual([run.WARM_PROMPT in argv for argv in calls], [True])
        self.assertIn("stopped: $0.0100 spent", err)
        self.assertEqual(self.rows(self.out), [])
        # Warm-ups already on record count as well, as the rows do.
        self.out.with_name("out.jsonl.warm").write_text(json.dumps({"total_cost_usd": 0.9}) + "\n")
        code, _, err, _ = self.main("--configs", "defaults-plain", "--budget", "0.05", "--max-total", "1")
        self.assertEqual(code, 1)

    def test_no_warm_skips_it(self):
        code, out, _, calls = self.main("--configs", "defaults-plain", "--max-total", "3", "--no-warm")
        self.assertEqual(code, 0)
        self.assertEqual(len(calls), 1)
        self.assertNotIn(run.WARM_PROMPT, calls[0])
        self.assertNotIn("warm-up", out)
        self.assertFalse(self.out.with_name("out.jsonl.warm").exists())

    def test_a_failed_warm_up_stops_the_process_before_any_run_and_its_spend_is_on_record(self):
        code, _, err, calls = self.main("--configs", "plugin-plain", "defaults-plain", "--max-total", "3",
                                        env={"STUB_WARM_FAILS": "1"})
        self.assertEqual(code, 2)
        self.assertEqual([run.WARM_PROMPT in argv for argv in calls], [True])
        self.assertIn("warm-up", err)
        self.assertIn("cold", err)
        self.assertFalse(self.out.exists())
        [warm] = self.rows(self.out.with_name("out.jsonl.warm"))
        self.assertEqual(warm["total_cost_usd"], 0.002)
        self.assertTrue(warm["error"])
        # One that times out stops it too.
        self.log.unlink()
        with unittest.mock.patch.object(run, "WARM_TIMEOUT", 1):
            code, _, err, calls = self.main("--configs", "defaults-plain", "--max-total", "3", env={"STUB_HANG": "1"})
        self.assertEqual((code, len(calls)), (2, 1))
        self.assertIn("timed out", err)
        self.assertFalse(self.out.exists())

    def test_a_rate_limited_or_overloaded_warm_up_pauses_and_is_retried_with_each_try_paid_once(self):
        pauses: list[float] = []
        with unittest.mock.patch.object(run.time, "sleep", pauses.append):
            code, out, err, calls = self.main("--configs", "defaults-plain", "--max-total", "3",
                                              env={"STUB_WARM_LIMITED": "2"})
        self.assertEqual(code, 0)
        self.assertEqual([run.WARM_PROMPT in argv for argv in calls], [True, True, True, False])
        self.assertEqual(len([p for p in pauses if p >= run.LIMIT_PAUSE]), 2)
        self.assertEqual(err.count("warm-up of defaults-plain on sonnet met a rate, session or weekly limit, an overload "
                                   "or another error that clears on a retry; pausing"), 2)
        warm = self.rows(self.out.with_name("out.jsonl.warm"))
        self.assertEqual([r["total_cost_usd"] for r in warm], [0.001, 0.001, 0.01])
        self.assertIn("warm-up defaults-plain sonnet: $0.0100, total $0.0120", out)
        self.assertIn("total $0.0220", out)  # and the run's $0.01 once
        self.assertEqual(len(self.rows(self.out)), 1)

    def test_a_warm_up_still_limited_when_its_retries_run_out_says_so_and_stops_before_any_run(self):
        with unittest.mock.patch.object(run.time, "sleep"):
            code, _, err, calls = self.main("--configs", "defaults-plain", "--max-total", "3",
                                            env={"STUB_WARM_LIMITED": "99"})
        tries = run.LIMIT_RETRIES + 1
        self.assertEqual((code, len(calls)), (2, tries))
        [last] = err.strip().splitlines()[-1:]
        self.assertIn(f"the retries ran out after {tries} tries; the last met a rate, session or weekly limit", last)
        self.assertIn(self.rows(self.out.with_name("out.jsonl.warm"))[-1]["error"], last)
        self.assertFalse(self.out.exists())

    def test_the_messages_of_a_retried_warm_up_name_what_its_reason_covers(self):
        for reason, met in (("limit", "a rate, session or weekly limit, an overload or another error that clears on a retry"),
                            ("network", "a network failure")):
            with self.subTest(reason=reason), unittest.mock.patch.object(run.time, "sleep"), \
                    unittest.mock.patch.object(run, "warm_up", return_value=(0.0, "boom", reason)):
                code, _, err, _ = self.main("--configs", "defaults-plain", "--max-total", "3")
            self.assertEqual(code, 2)
            self.assertEqual(err.count(f"warm-up of defaults-plain on sonnet met {met}; pausing"), run.LIMIT_RETRIES)
            self.assertIn(f"tries; the last met {met}: boom", err)

    def test_a_warm_up_the_account_cannot_pay_for_stops_the_process_before_any_run(self):
        with unittest.mock.patch.object(run.time, "sleep") as sleep:
            code, _, err, calls = self.main("--configs", "defaults-plain", "--max-total", "3",
                                            env={"STUB_WARM_CREDIT": "1"})
        self.assertEqual((code, len(calls)), (2, 1))
        # subprocess's own wait loop sleeps a millisecond at a time while the stub runs.
        self.assertNotIn(run.LIMIT_PAUSE, [c.args[0] for c in sleep.call_args_list])
        self.assertIn("Credit balance", err)
        self.assertFalse(self.out.exists())


if __name__ == "__main__":
    unittest.main()
