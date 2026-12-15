"""Tests for bench/round.py. Run: python3 -m unittest discover -s tests"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))
import round as bench_round  # noqa: E402


def row(config, task, passed, cost, wall=100_000, **extra):
    return {"config": config, "task": task, "passed": passed, "total_cost_usd": cost, "wall_ms": wall,
            "grade": {"verdict": "pass" if passed else "fail"}, **extra}


def arm(config, solved, runs, cost, task="a"):
    """`runs` rows of one task, the first `solved` of them passed, each costing `cost`."""
    return [row(config, task, i < solved, cost) for i in range(runs)]


def no_real_tasks(case):
    """Reads with no tasks, so no task in bench/tasks can share a fixture's name and leave its rows out."""
    return unittest.mock.patch.object(bench_round.run, "load_tasks", lambda: [])(case)


@no_real_tasks
class Counts(unittest.TestCase):
    def test_an_arm_has_its_runs_solved_stopped_cost_cost_per_solved_and_median_wall(self):
        rows = [row("x", "a", True, 0.10, 100_000), row("x", "a", True, 0.20, 200_000),
                row("x", "a", False, 0.60, 900_000, stopped_by="timeout"),
                row("x", "b", False, 0.10, 300_000), row("y", "a", False, 0.50, 50_000)]
        x = bench_round.arms(rows)["x"]
        self.assertEqual((x["runs"], x["solved"], x["stopped"]), (4, 2, 1))
        self.assertAlmostEqual(x["cost"], 1.00)
        self.assertAlmostEqual(x["per_solved"], 0.50)
        self.assertEqual(x["median_wall"], 250)  # 100, 200, 300 and 900 seconds
        y = bench_round.arms(rows)["y"]
        self.assertEqual((y["solved"], y["per_solved"]), (0, None))

    def test_a_run_whose_check_broke_or_that_the_bench_stopped_is_left_out(self):
        rows = [row("x", "a", True, 0.1), dict(row("x", "a", False, 0.1), grade={"verdict": "broken"}),
                dict(row("x", "a", False, 0.1), grade={"verdict": "stopped"}), row("x", "a", False, 0.1)]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "rows.jsonl"
            path.write_text("".join(json.dumps(r) + "\n" for r in rows) + "\n", encoding="utf-8")
            rows = bench_round.load([path])
            self.assertEqual(len(rows), 4)
            self.assertEqual([r["passed"] for r in bench_round.usable(rows)], [True, False])


class Fisher(unittest.TestCase):
    def test_hand_computed_values(self):
        # 6 of 10 against 10 of 10: the 4 misses all fall in the first arm, C(16,6) / C(20,10) = 8008 / 184756.
        gain, loss = bench_round.fisher(6, 10, 10, 10)
        self.assertAlmostEqual(loss, 0.0433, places=4)
        self.assertEqual(gain, 1.0)
        self.assertAlmostEqual(bench_round.fisher(7, 10, 10, 10)[1], 0.1053, places=4)  # C(17,7) / C(20,10)
        self.assertAlmostEqual(bench_round.fisher(4, 8, 8, 8)[1], 0.0385, places=4)  # C(12,4) / C(16,8)

    def test_it_is_one_sided_and_the_mirror_of_itself(self):
        gain, loss = bench_round.fisher(10, 10, 6, 10)
        self.assertAlmostEqual(gain, 0.0433, places=4)
        self.assertEqual(loss, 1.0)
        equal = bench_round.fisher(5, 10, 5, 10)
        self.assertAlmostEqual(equal[0], equal[1])
        self.assertAlmostEqual(bench_round.fisher(4, 4, 0, 4)[0], 1 / 70)  # one way of 70 puts all 4 solves in arm 1
        self.assertEqual(bench_round.fisher(0, 5, 0, 5), (1.0, 1.0))  # nobody solved anything


class MannWhitney(unittest.TestCase):
    def test_ten_runs_all_cheaper_than_ten(self):
        # U = 100, mean 50, ties 1,980 in the pooled 20, variance 100/12 * (21 - 1980/380) = 131.58,
        # z = (100 - 50 - 0.5) / 11.471 = 4.315, p = 7.97e-6.
        self.assertAlmostEqual(bench_round.mann_whitney_lower([0.5] * 10, [1.0] * 10), 7.969e-6, places=8)

    def test_two_runs_at_nothing_among_ten_dear_ones_is_not_enough(self):
        # U = 2 * 10 + 0.5 * 80 = 60, ties 5,820, variance 47.37, z = 9.5 / 6.883 = 1.380, p = 0.0837.
        self.assertAlmostEqual(bench_round.mann_whitney_lower([0.0] * 2 + [1.0] * 8, [1.0] * 10), 0.0837, places=4)

    def test_the_other_way_round_is_not_shown(self):
        self.assertGreater(bench_round.mann_whitney_lower([1.0] * 10, [0.5] * 10), 0.99)
        self.assertEqual(bench_round.mann_whitney_lower([1.0] * 4, [1.0] * 4), 1.0)  # no spread at all

    def test_a_side_with_no_values_shows_nothing(self):
        for values, other in (([], []), ([1.0], []), ([], [1.0, 2.0])):
            self.assertEqual(bench_round.mann_whitney_lower(values, other), 1.0)


@no_real_tasks
class Verdicts(unittest.TestCase):
    def label(self, candidate, control):
        return bench_round.compare(candidate + control, "cand", "ctrl")

    def test_a_pass_rate_gain_shown_is_a_gain(self):
        found = self.label(arm("cand", 10, 10, 1.0), arm("ctrl", 6, 10, 1.0))
        self.assertEqual(found["pass_rate"], "gain shown")
        self.assertAlmostEqual(found["p_higher"], 0.0433, places=4)
        self.assertEqual(found["cost"]["verdict"], "no difference shown")

    def test_a_pass_rate_loss_shown_is_a_loss_whatever_it_costs(self):
        found = self.label(arm("cand", 6, 10, 0.1), arm("ctrl", 10, 10, 1.0))
        self.assertEqual(found["pass_rate"], "loss shown")
        self.assertAlmostEqual(found["p_lower"], 0.0433, places=4)
        self.assertEqual(found["cost"]["verdict"], "lower shown")

    def test_7_of_10_against_10_of_10_is_no_difference_shown(self):
        found = self.label(arm("cand", 7, 10, 1.0), arm("ctrl", 10, 10, 1.0))
        self.assertEqual(found["pass_rate"], "no difference shown")
        self.assertAlmostEqual(found["p_lower"], 0.1053, places=4)

    def test_cost_lower_shown_with_the_same_solved_is_lower_shown_and_no_pass_rate_gain(self):
        found = self.label(arm("cand", 10, 10, 0.5), arm("ctrl", 10, 10, 1.0))
        self.assertEqual((found["pass_rate"], found["cost"]["verdict"]), ("no difference shown", "lower shown"))
        self.assertAlmostEqual(found["cost"]["change"], -0.5)
        self.assertAlmostEqual(found["cost"]["p_lower"], 7.969e-6, places=8)
        self.assertGreater(found["cost"]["p_higher"], 0.99)

    def test_cost_higher_shown_is_the_mirror_of_lower_shown(self):
        found = self.label(arm("cand", 10, 10, 2.0), arm("ctrl", 10, 10, 1.0))
        self.assertEqual(found["cost"]["verdict"], "higher shown")
        self.assertAlmostEqual(found["cost"]["change"], 1.0)
        self.assertAlmostEqual(found["cost"]["p_higher"], 7.969e-6, places=8)
        self.assertGreater(found["cost"]["p_lower"], 0.99)

    def test_runs_paid_with_two_credentials_keep_their_pass_rate_verdict_and_get_no_cost_verdict(self):
        key, token = ({"auth": a} for a in ("ANTHROPIC_API_KEY", "none"))
        found = self.label([dict(r, **token) for r in arm("cand", 10, 10, 0.5)],
                           [dict(r, **(key if i else token)) for i, r in enumerate(arm("ctrl", 6, 10, 1.0))])
        self.assertEqual((found["pass_rate"], found["cost"]), ("gain shown", None))
        self.assertEqual(found["credentials"], ["ANTHROPIC_API_KEY", "none"])
        # A row from before `auth` was recorded says nothing about it.
        found = self.label(arm("cand", 10, 10, 0.5), [dict(r, **token) for r in arm("ctrl", 10, 10, 1.0)])
        self.assertEqual(found["cost"]["verdict"], "lower shown")

    def test_a_pass_rate_gain_that_costs_more_says_both(self):
        found = self.label(arm("cand", 10, 10, 2.0), arm("ctrl", 6, 10, 1.0))
        self.assertEqual((found["pass_rate"], found["cost"]["verdict"]), ("gain shown", "higher shown"))

    def test_a_cost_gap_under_15_percent_is_not_shown_either_way_however_clean_the_runs(self):
        for cost, change in ((0.9, -0.1), (1.1, 0.1)):
            found = self.label(arm("cand", 10, 10, cost), arm("ctrl", 10, 10, 1.0))
            self.assertAlmostEqual(found["cost"]["change"], change)
            self.assertEqual(found["cost"]["verdict"], "no difference shown")
        self.assertAlmostEqual(self.label(arm("cand", 10, 10, 0.9), arm("ctrl", 10, 10, 1.0))["cost"]["p_lower"], 7.969e-6,
                               places=8)

    def test_the_higher_threshold_mirrors_the_lower_one(self):
        # Lower needs 0.85 times the control's cost; higher needs the control's at most 0.85 times the arm's.
        for cost, verdict in ((0.84, "lower shown"), (0.86, "no difference shown"), (1.17, "no difference shown"),
                              (1.18, "higher shown")):
            found = self.label(arm("cand", 10, 10, cost), arm("ctrl", 10, 10, 1.0))
            self.assertEqual(found["cost"]["verdict"], verdict, cost)

    def test_a_gap_of_20_percent_that_two_odd_runs_make_is_not_shown(self):
        for odd, verdict_p in ((0.0, "p_lower"), (2.0, "p_higher")):
            cand = [row("cand", "a", True, c) for c in [odd] * 2 + [1.0] * 8]
            found = self.label(cand, arm("ctrl", 10, 10, 1.0))
            self.assertAlmostEqual(abs(found["cost"]["change"]), 0.2)
            self.assertAlmostEqual(found["cost"][verdict_p], 0.0837, places=4)
            self.assertEqual(found["cost"]["verdict"], "no difference shown")

    def test_cheaper_but_solving_fewer_is_lower_shown_and_not_a_gain(self):
        found = self.label(arm("cand", 9, 10, 0.5), arm("ctrl", 10, 10, 1.0))
        self.assertEqual((found["pass_rate"], found["cost"]["verdict"]), ("no difference shown", "lower shown"))

    def test_cost_is_read_against_each_tasks_own_control_median(self):
        ctrl = arm("ctrl", 5, 5, 1.0, "a") + arm("ctrl", 5, 5, 10.0, "b")
        cand = arm("cand", 5, 5, 0.5, "a") + arm("cand", 5, 5, 5.0, "b")  # half the control's cost on both tasks
        self.assertEqual(sorted(set(bench_round.cost_ratios(cand + ctrl, "cand", "ctrl"))), [0.5])
        self.assertEqual(self.label(cand, ctrl)["cost"]["verdict"], "lower shown")

    def test_one_costly_control_run_does_not_move_the_median_every_ratio_is_read_against(self):
        ctrl = [row("ctrl", "a", True, c) for c in (1.0, 1.0, 1.0, 1.0, 21.0)]  # median 1, mean 5
        cand = arm("cand", 5, 5, 1.0)
        self.assertEqual(bench_round.cost_ratios(cand + ctrl, "cand", "ctrl"), [1.0] * 5)
        self.assertEqual(bench_round.cost_ratios(cand + ctrl, "ctrl", "ctrl"), [1.0, 1.0, 1.0, 1.0, 21.0])
        odd = [row("cand", "a", True, c) for c in (1.0, 1.0, 1.0, 1.0, 21.0)]
        self.assertEqual(self.label(odd, arm("ctrl", 5, 5, 1.0))["cost"]["run_change"], 0.0)

    def test_a_stopped_run_counts_failed_in_the_pass_test_and_its_cost_stays(self):
        cand = [row("cand", "a", i < 6, 1.0 + (i >= 6), stopped_by="timeout" if i >= 6 else None) for i in range(10)]
        found = self.label(cand, arm("ctrl", 10, 10, 1.0))
        self.assertEqual((found["pass_rate"], bench_round.arms(cand)["cand"]["stopped"]), ("loss shown", 4))
        total = bench_round.arms(cand)["cand"]
        self.assertAlmostEqual(total["cost"], 14.0)  # the 4 stopped runs cost 2.0 each and stay in the total
        self.assertAlmostEqual(total["per_solved"], 14.0 / 6)

    def test_a_control_that_solved_nothing_gives_no_cost_verdict_and_a_pass_rate_gain(self):
        found = self.label(arm("cand", 10, 10, 1.0), arm("ctrl", 0, 10, 1.0))
        self.assertEqual((found["pass_rate"], found["cost"]), ("gain shown", None))
        self.assertIn("cost: no difference shown - per solved task is n/a", bench_round.report(
            arm("cand", 10, 10, 1.0) + arm("ctrl", 0, 10, 1.0), "ctrl"))

    def test_a_task_only_one_arm_ran_is_left_out_of_the_cost_ratios_and_does_not_crash(self):
        ctrl = arm("ctrl", 5, 5, 1.0, "a") + arm("ctrl", 5, 5, 1.0, "b")
        cand = arm("cand", 5, 5, 0.5, "a") + arm("cand", 5, 5, 9.0, "c")  # c has no control run, b no candidate run
        self.assertEqual(sorted(set(bench_round.cost_ratios(cand + ctrl, "cand", "ctrl"))), [0.5])
        out = bench_round.report(cand + ctrl, "ctrl")
        self.assertIn("  b: cand 0/0 n/a, ctrl 5/5 $1.0000", out)
        self.assertIn("  c: cand 5/5 $9.0000, ctrl 0/0 n/a", out)

    def test_a_cost_ratio_has_no_control_median_to_divide_by_when_the_control_was_free(self):
        free = arm("ctrl", 10, 10, 0.0)
        self.assertEqual(bench_round.cost_ratios(arm("cand", 10, 10, 1.0) + free, "cand", "ctrl"), [])

    def test_a_control_that_cost_nothing_gives_no_cost_change_and_no_error(self):
        found = self.label(arm("cand", 10, 10, 1.0), arm("ctrl", 10, 10, 0.0))
        self.assertEqual((found["cost"]["change"], found["cost"]["verdict"]), (None, "no difference shown"))
        both = self.label(arm("cand", 10, 10, 0.0), arm("ctrl", 10, 10, 0.0))
        self.assertEqual(both["cost"]["verdict"], "no difference shown")
        self.assertIn("per solved task n/a", bench_round.report(arm("cand", 10, 10, 1.0) + arm("ctrl", 10, 10, 0.0), "ctrl"))


@no_real_tasks
class SharedTasks(unittest.TestCase):
    def test_every_figure_and_verdict_comes_from_the_tasks_both_arms_ran(self):
        ctrl = arm("ctrl", 5, 5, 0.10, "a") + arm("ctrl", 5, 5, 1.00, "b")
        cand = arm("cand", 5, 5, 0.09, "a")
        out = bench_round.report(cand + ctrl, "ctrl")
        self.assertIn("  pass rate: no difference shown - solved 5 of 5 against 5 of 5", out)
        self.assertIn("  cost: no difference shown - per solved task -10.0%, per run -10.0% (median)", out)
        self.assertNotIn("lower shown", out)
        found = bench_round.compare(cand + ctrl, "cand", "ctrl")
        self.assertAlmostEqual(found["cost"]["change"], -0.1)

    def test_the_note_says_each_comparison_uses_only_the_tasks_both_arms_ran(self):
        rows = arm("ctrl", 2, 2, 1.0, "a") + arm("ctrl", 2, 2, 1.0, "b") + arm("cand", 2, 2, 1.0, "a")
        out = bench_round.report(rows, "ctrl")
        self.assertIn("note: the arms did not run the same tasks: cand lacks b (each comparison uses only the tasks "
                      "both arms ran)", out)

    def test_arms_with_no_task_in_common_cannot_be_compared_and_get_no_verdict(self):
        out = bench_round.report(arm("ctrl", 5, 5, 1.0, "a") + arm("cand", 5, 5, 0.1, "b"), "ctrl")
        self.assertIn("cand against ctrl\n  cannot be compared: the arms ran no task in common", out)
        self.assertNotIn("shown", out)
        self.assertIsNone(bench_round.compare(arm("ctrl", 5, 5, 1.0, "a") + arm("cand", 5, 5, 0.1, "b"), "cand", "ctrl"))


@no_real_tasks
class UnequalRuns(unittest.TestCase):
    def rows(self):
        return (arm("ctrl", 20, 20, 1.0, "a") + arm("ctrl", 0, 10, 1.0, "b")
                + arm("cand", 20, 20, 1.0, "a") + arm("cand", 0, 2, 1.0, "b"))

    def test_a_task_with_different_numbers_of_runs_is_named_in_a_note(self):
        out = bench_round.report(self.rows(), "ctrl")
        self.assertIn("note: cand and ctrl ran different numbers of runs on b, so the pooled figures weight it unequally",
                      out)
        self.assertNotIn("weight", bench_round.report(arm("ctrl", 2, 2, 1.0) + arm("cand", 2, 2, 1.0), "ctrl"))

    def test_a_gain_or_a_loss_no_task_shows_is_no_difference_shown(self):
        found = bench_round.compare(self.rows(), "cand", "ctrl")
        self.assertEqual((found["pass_rate"], found["tasks"]), ("no difference shown", (0, 0, 2)))
        self.assertLess(found["p_higher"], 0.05)  # the pooled test alone would have said gain
        self.assertIn("pass rate: no difference shown - solved 20 of 22 against 20 of 30", bench_round.report(self.rows(), "ctrl"))
        flipped = bench_round.compare(self.rows(), "ctrl", "cand")
        self.assertEqual((flipped["pass_rate"], flipped["tasks"]), ("no difference shown", (0, 0, 2)))
        self.assertLess(flipped["p_lower"], 0.05)


@no_real_tasks
class TaskCounts(unittest.TestCase):
    def rows(self):
        cand, ctrl = [], []
        for task in "abcd":
            cand += arm("cand", 5, 5, 1.0, task)
            ctrl += arm("ctrl", 0 if task == "d" else 5, 5, 1.0, task)
        return cand + ctrl

    def test_a_pass_rate_verdict_says_on_how_many_tasks_the_rate_is_higher_lower_and_the_same(self):
        found = bench_round.compare(self.rows(), "cand", "ctrl")
        self.assertEqual((found["pass_rate"], found["tasks"]), ("gain shown", (1, 0, 3)))
        out = bench_round.report(self.rows(), "ctrl")
        self.assertIn("for lower; by task, higher 1, lower 0, same 3", out)

    def test_lower_counts_the_tasks_where_the_arm_solved_fewer(self):
        found = bench_round.compare(arm("cand", 1, 5, 1.0, "a") + arm("cand", 5, 5, 1.0, "b") + arm("ctrl", 4, 5, 1.0, "a")
                                    + arm("ctrl", 5, 5, 1.0, "b"), "cand", "ctrl")
        self.assertEqual(found["tasks"], (0, 1, 1))

    def test_a_round_with_more_than_10_verdicts_says_how_many_chance_alone_would_show(self):
        rows = arm("ctrl", 5, 5, 1.0)
        for i in range(6):
            rows += arm(f"c{i}", 5, 5, 1.0)
        out = bench_round.report(rows, "ctrl")
        self.assertIn("note: this round prints 12 verdicts; at 0.05 in each of 2 directions, chance alone gives at most about 1.2 of them as shown", out)

    def test_a_round_with_10_verdicts_or_fewer_has_no_chance_note(self):
        rows = arm("ctrl", 5, 5, 1.0)
        for i in range(5):
            rows += arm(f"c{i}", 5, 5, 1.0)
        self.assertNotIn("chance alone", bench_round.report(rows, "ctrl"))


class Revisions(unittest.TestCase):
    tasks = [{"id": "a", "revision": 2}]

    def test_a_run_on_an_earlier_revision_of_its_task_does_not_count(self):
        old = dict(row("x", "a", True, 0.1), task_revision=1)
        current = dict(row("x", "a", False, 0.1), task_revision=2)
        self.assertEqual(bench_round.usable([old, current], self.tasks), [current])

    def test_the_table_counts_the_current_runs_only(self):
        rows = [dict(row(c, "a", True, 1.0), task_revision=r) for c in ("ctrl", "cand") for r in (1, 1, 2, 2)]
        out = bench_round.report(rows, "ctrl", self.tasks)
        ctrl = next(line for line in out.splitlines() if line.startswith("ctrl "))
        self.assertEqual(ctrl.split(), ["ctrl", "2", "2", "0", "$2.0000", "$1.0000", "100s"])
        self.assertIn("cand against ctrl\n  pass rate: no difference shown - solved 2 of 2 against 2 of 2", out)

    def test_the_note_counts_earlier_revisions_apart_from_broken_and_stopped_rows(self):
        broken = {"verdict": "broken"}
        rows = [dict(row(c, "a", True, 1.0), task_revision=2) for c in ("ctrl", "cand")] + [
            dict(row("cand", "a", False, 1.0), task_revision=1),
            dict(row("cand", "a", False, 1.0, grade=broken), task_revision=1),
            dict(row("cand", "a", False, 1.0, grade=broken), task_revision=2),
            dict(row("ctrl", "a", False, 1.0, grade={"verdict": "stopped"}), task_revision=2)]
        out = bench_round.report(rows, "ctrl", self.tasks)
        self.assertIn("note: 4 rows left out: 2 on an earlier revision of their task, 1 whose check broke, "
                      "1 that the bench stopped before the check finished; by arm, cand 3, ctrl 1", out)
        self.assertEqual(out.count("note:"), 1)


@no_real_tasks
class Report(unittest.TestCase):
    def run_main(self, rows, *argv):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "round.jsonl"
            path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()) as out, contextlib.redirect_stderr(io.StringIO()) as err:
                try:
                    code = bench_round.main([str(path), *argv])
                except SystemExit as exc:
                    code = exc.code
        return code, out.getvalue(), err.getvalue()

    def test_the_report_has_one_line_per_arm_and_a_pass_line_and_a_cost_line_per_candidate(self):
        rows = arm("ctrl", 6, 10, 0.20) + arm("good", 10, 10, 0.10) + arm("worse", 0, 10, 0.20)
        code, out, _ = self.run_main(rows, "--control", "ctrl")
        self.assertEqual(code, 0)
        lines = out.splitlines()
        head = lines.index("good against ctrl")
        self.assertEqual(lines[head + 1], "  pass rate: gain shown - solved 10 of 10 against 6 of 10, one-sided Fisher p "
                                          "0.043 for higher, 1.000 for lower; by task, higher 1, lower 0, same 0")
        self.assertEqual(lines[head + 2], "  cost: lower shown - per solved task -70.0%, per run -50.0% (median), one-sided "
                                          "Mann-Whitney on per-run cost p 0.000 for lower, 1.000 for higher")
        head = lines.index("worse against ctrl")
        self.assertTrue(lines[head + 1].startswith("  pass rate: loss shown - solved 0 of 10 against 6 of 10"))
        self.assertTrue(lines[head + 2].startswith("  cost: no difference shown - per solved task is n/a"))
        ctrl = next(line for line in lines if line.startswith("ctrl "))
        self.assertEqual(ctrl.split(), ["ctrl", "10", "6", "0", "$2.0000", "$0.3333", "100s"])
        self.assertNotIn("note:", out)

    def test_the_cost_line_names_the_per_solved_figure_and_the_per_run_figure_the_test_runs_on(self):
        # 5 of 10 solved at $1 a run is $2 per solved task; 10 of 10 at $1.25 a run is $1.25: 37.5% lower per solved
        # task, yet 25% dearer per run, so the test for lower cannot pass.
        rows = arm("ctrl", 5, 10, 1.0) + arm("cand", 10, 10, 1.25)
        out = self.run_main(rows, "--control", "ctrl")[1]
        self.assertIn("  cost: no difference shown - per solved task -37.5%, per run +25.0% (median), one-sided "
                      "Mann-Whitney on per-run cost p 1.000 for lower, 0.000 for higher", out)

    def test_each_task_has_a_line_with_every_arms_solved_runs_and_cost_per_solved_task(self):
        rows = arm("ctrl", 1, 2, 1.0, "a") + arm("ctrl", 2, 2, 3.0, "b") + arm("c", 0, 2, 1.0, "a") + arm("c", 2, 2, 2.0, "b")
        _, out, _ = self.run_main(rows, "--control", "ctrl")
        self.assertIn("  a: c 0/2 n/a, ctrl 1/2 $2.0000", out)
        self.assertIn("  b: c 2/2 $2.0000, ctrl 2/2 $3.0000", out)

    def test_a_control_with_no_rows_is_an_error(self):
        code, _, err = self.run_main(arm("x", 1, 1, 1.0), "--control", "missing")
        self.assertEqual(code, 2)
        self.assertIn("no rows for the control `missing`", err)

    def test_a_missing_file_is_an_error_not_a_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "nonexistent" / "round.jsonl"
            with contextlib.redirect_stderr(io.StringIO()) as err, self.assertRaises(SystemExit) as caught:
                bench_round.main([str(missing), "--control", "ctrl"])
        self.assertEqual(caught.exception.code, 2)
        self.assertIn(repr(str(missing)), err.getvalue())  # the OSError text quotes the path with repr, as escaped on Windows

    def test_a_cost_line_over_two_credentials_names_them_and_gives_no_verdict(self):
        rows = [dict(r, auth="ANTHROPIC_API_KEY") for r in arm("ctrl", 10, 10, 1.0)] + [
            dict(r, auth="none") for r in arm("cand", 10, 10, 0.5)]
        _, out, _ = self.run_main(rows, "--control", "ctrl")
        self.assertIn("cand against ctrl\n  pass rate: no difference shown - solved 10 of 10 against 10 of 10", out)
        self.assertIn("\n  cost: no verdict - the runs paid with 2 credentials (`auth`): `ANTHROPIC_API_KEY`, `none`; "
                      "they price cache writes differently\n", out)

    def test_a_control_that_cost_nothing_is_reported_not_a_crash(self):
        code, out, _ = self.run_main(arm("ctrl", 10, 10, 0.0) + arm("cand", 10, 10, 1.0), "--control", "ctrl")
        self.assertEqual(code, 0)
        self.assertIn("cost: no difference shown - per solved task n/a", out)

    def test_rows_from_two_batches_two_versions_or_a_dirty_tree_are_each_noted(self):
        rows = ([row("ctrl", "a", True, 1.0, batch="r1", claude_version="2.1.330", bench_dirty=False) for _ in range(3)]
                + [row("cand", "a", True, 1.0, batch="r2", claude_version="2.1.332", bench_dirty=i == 0) for i in range(3)])
        _, out, _ = self.run_main(rows, "--control", "ctrl")
        self.assertIn("note: the rows come from 2 batches: r1, r2", out)
        self.assertIn("note: the rows come from 2 Claude Code versions: 2.1.330, 2.1.332", out)
        self.assertIn("note: 1 of 6 rows ran from a tree with uncommitted changes (`bench_dirty`)", out)
        self.assertEqual(out.count("note:"), 3)

    def test_one_batch_one_version_and_clean_trees_say_nothing(self):
        rows = [row(c, "a", True, 1.0, batch="r1", claude_version="2.1.332", bench_dirty=False)
                for c in ("ctrl", "cand") for _ in range(3)]
        self.assertNotIn("note:", self.run_main(rows, "--control", "ctrl")[1])

    def test_an_arm_with_fewer_runs_than_the_others_is_noted_with_every_arms_count(self):
        _, out, _ = self.run_main(arm("ctrl", 4, 4, 1.0) + arm("a", 4, 4, 1.0) + arm("b", 3, 3, 1.0), "--control", "ctrl")
        self.assertIn("note: the arms have different numbers of runs: a 4, b 3, ctrl 4", out)
        self.assertEqual(out.count("note:"), 1)

    def test_arms_that_did_not_run_the_same_tasks_are_noted_with_the_tasks_each_lacks(self):
        rows = arm("ctrl", 2, 2, 1.0, "a") + arm("ctrl", 2, 2, 1.0, "b") + arm("cand", 2, 2, 1.0, "a") + arm("cand", 2, 2, 1.0, "c")
        _, out, _ = self.run_main(rows, "--control", "ctrl")
        self.assertIn("note: the arms did not run the same tasks: cand lacks b; ctrl lacks c", out)
        same = arm("ctrl", 2, 2, 1.0) + arm("cand", 2, 2, 1.0)
        self.assertNotIn("did not run the same tasks", self.run_main(same, "--control", "ctrl")[1])

    def test_rows_left_out_are_counted_by_why(self):
        rows = (arm("ctrl", 2, 2, 1.0) + arm("cand", 2, 2, 1.0)
                + [dict(row("cand", "a", False, 1.0), grade={"verdict": "broken"}),
                   dict(row("cand", "a", False, 1.0), grade={"verdict": "stopped"}),
                   dict(row("ctrl", "a", False, 1.0), grade={"verdict": "stopped"})])
        _, out, _ = self.run_main(rows, "--control", "ctrl")
        self.assertIn("note: 3 rows left out: 1 whose check broke, 2 that the bench stopped before the check finished", out)
        self.assertEqual(out.count("note:"), 1)
        one = rows[:-3] + [rows[-3]]
        self.assertIn("note: 1 row left out: 1 whose check broke, 0 that", self.run_main(one, "--control", "ctrl")[1])

    def test_a_row_on_an_earlier_task_revision_is_left_out_and_counted_in_the_note(self):
        rows = [dict(r, task_revision=2) for r in arm("ctrl", 2, 2, 1.0) + arm("cand", 2, 2, 1.0)]
        rows.append(dict(row("cand", "a", True, 1.0), task_revision=1))
        with unittest.mock.patch.object(bench_round.run, "load_tasks", lambda: [{"id": "a", "revision": 2}]):
            code, out, _ = self.run_main(rows, "--control", "ctrl")
        self.assertEqual(code, 0)
        self.assertEqual(next(line for line in out.splitlines() if line.startswith("cand ")).split()[1:3], ["2", "2"])
        self.assertIn("note: 1 row left out: 1 on an earlier revision of their task, 0 whose check broke", out)


if __name__ == "__main__":
    unittest.main()
