"""How often the page's rule is wrong: made-up studies, read by the rule itself (`analyze.sequential`). No paid call.

  python3 bench/simulate.py

The page names these rates (`analyze.SIMULATED`), so after a change to the rule run it again: it takes about 6 minutes, and
ends with 1 where one of them differs.
"""
from __future__ import annotations

import math
import random
import sys
from collections import Counter

import analyze

TASKS, STUDIES = 35, 2000
# As in the round of 0.2.9: the spread, on a log scale, of the tasks' costs, of the arms' ratio from task to task, and of a task's runs.
TASK_SPREAD, RATIO_SPREAD, RUN_SPREAD = 0.5, 0.2, 0.2
SOLVED = 0.9  # each task's chance to be solved; with a higher or a lower one an equal router is called LOSE less often
# The router's summed cost over the baseline's, the points it solves less, and how its ratio grows with a task's cost, so that a router
# with the last above 0 saves on small tasks and pays more on dear ones.
CASES = {"equal": (1.0, 0.0, 0.0), "same bill": (1.0, 0.0, 0.25), "worse": (0.6, 0.1, 0.0), "cheaper": (0.85, 0.0, 0.0),
         "class": (1.0, 0.0, 0.0)}
CLASS = 4  # tasks in a class of the case "class", which counts the studies where at least one class ends so


def study(rng: random.Random, bill: float, behind: float, lean: float) -> tuple[list[dict], list[dict]]:
    """The router's rows and the baseline's, up to the last look."""
    # The means of the two log-normal costs, so that the expected bills stand as `bill` says.
    level = math.log(bill) + TASK_SPREAD ** 2 / 2 - ((1 + lean) * TASK_SPREAD) ** 2 / 2 - RATIO_SPREAD ** 2 / 2
    ours, theirs = [], []
    for task in range(TASKS):
        cost = rng.gauss(0, TASK_SPREAD)
        for side, usd, chance in ((ours, level + (1 + lean) * cost + rng.gauss(0, RATIO_SPREAD), SOLVED - behind), (theirs, cost, SOLVED)):
            side += [{"task": f"t{task:02}", "run": n, "total_cost_usd": math.exp(usd + rng.gauss(0, RUN_SPREAD)), "passed": rng.random() < chance}
                     for n in range(max(analyze.LOOKS))]
    return ours, theirs


def rates(case: str, studies: int = STUDIES) -> dict[str, float]:
    """The share of studies of a case that end in a WIN and in a LOSE."""
    rng, codes = random.Random(f"{case}/1"), Counter()
    for _ in range(studies):
        arms = study(rng, *CASES[case])
        size = CLASS if case == "class" else TASKS
        parts = [{f"t{n:02}" for n in range(first, min(first + size, TASKS))} for first in range(0, TASKS, size)]
        codes.update({analyze.sequential(*([r for r in arm if r["task"] in part] for arm in arms), "", 1)[0] for part in parts})
    return {code: codes[code] / studies for code in ("WIN", "LOSE")}


def main() -> int:
    same = True
    for case, named in analyze.SIMULATED.items():
        got = rates(case)
        same &= got == named
        print(f"{case}: {got}" + ("" if got == named else f", where the page says {named}"), flush=True)
    return int(not same)


if __name__ == "__main__":
    sys.exit(main())
