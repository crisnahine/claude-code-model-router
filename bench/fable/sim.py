"""How often the rule is wrong, found with the rule's own code (rule.py): the review's simulation (verify/bench-tools/simple.py) run again, then what it left out.
sim.py prints the tables; sim.py check ends with 1 unless each of their lines is in RULES.md. Standard library, fixed seeds, about 20 seconds."""
import math, os, random, sys
from multiprocessing import Pool
from pathlib import Path

import conf, rule

COST, N = [t["usd"] for t in conf.TASKS], 20000
REVIEW = dict(run=.18, task=.20)  # the spread of a run and of a task's own ratio, as in the stored 5.6 pairs: a pair of runs differs by 0.32
DRAFT = dict(run=.30, task=.23)  # as the draft supposed: 0.48


def studies(args) -> list:
    """The words of N studies at one true cost ratio. `redo`: how many runs in 100 are done again at 1.3 times their price more, as in the review. `never`: how many are
    never mended, after four sessions for 2.3 times the price, and charged one more plain run. `tasks`: how many are whole."""
    seed, ratio, run, task, redo, never, tasks = args
    rng, words, err = random.Random(seed), {}, -run * run / 2
    for _ in range(N):
        pairs = []
        for c in (COST if tasks == len(COST) else rng.sample(COST, tasks)):
            row = []
            for r in (1.0, ratio * math.exp(rng.gauss(0, task))):
                usd, luck = c * r * math.exp(rng.gauss(err, run)), rng.random() * 100
                row.append((usd * (2.3 if luck < never else 2.3 if luck < never + redo else 1), luck >= never))
            plain = row[0][0]
            pairs.append(tuple(rule.until_solved(usd, ok, plain) for usd, ok in row))
        w = rule.compare(pairs)["word"]
        words[w] = words.get(w, 0) + 1
    return [words.get(w, 0) / N for w in (rule.LESS, rule.MORE)]


def weak(args) -> tuple:
    """How often three runs a side name the plugin as failing a task: anywhere among 21 tasks at 2 efforts where both sides fail alike, and on one task where it alone fails."""
    seed, both, alone = args
    rng, hit = random.Random(seed), 0
    for _ in range(N):
        for _ in range(42 if alone is None else 1):
            a, b = ([rng.random() >= p for _ in range(3)] for p in ((both, both) if alone is None else (0, alone)))
            if rule.decides(a[0], b[0]) and rule.loss(a, b) == "the plugin fails it":
                hit += 1
                break
    return hit / N


RATIOS = (1.3, 1.15, 1.0, .9, .8, .7, .6)
CASES = [("the review's spread (0.32)", REVIEW, 0, 0, 20), ("the draft's spread (0.48)", DRAFT, 0, 0, 20), ("0.48, 4 runs in 100 done again", DRAFT, 4, 0, 20),
         ("0.48, 4 done again and 2 never mended", DRAFT, 4, 2, 20), ("0.48, 4 done again, and the money ends after 15 tasks", DRAFT, 4, 0, 15)]


def main() -> list:
    jobs = [(100 * i + j, r, s["run"], s["task"], redo, never, n) for i, (_, s, redo, never, n) in enumerate(CASES) for j, r in enumerate(RATIOS)]
    with Pool(min(6, os.cpu_count() or 2)) as pool:
        got = pool.map(studies, jobs, chunksize=1)
        same = pool.map(weak, [(1, q, None) for q in (.01, .02, .05, .10)])
        lone = pool.map(weak, [(2, 0, q) for q in (.25, .5, .75, 1.0)])
    pc = lambda v: f"{100 * v:.0f}"  # noqa: E731
    out = ["| True cost, says less / more in % | " + " | ".join(f"x{r}" for r in RATIOS) + " |", "| :- |" + " :- |" * len(RATIOS)]
    for i, (name, *_) in enumerate(CASES):
        out.append(f"| {name} | " + " | ".join(f"{pc(a)} / {pc(b)}" for a, b in got[i * len(RATIOS):(i + 1) * len(RATIOS)]) + " |")
    worst = max(got[i * len(RATIOS) + RATIOS.index(1.0)][0] for i in range(len(CASES)))
    out += ["", f"A false \"less\" at one effort or the other, where nothing is saved: at most {100 * (1 - (1 - worst) ** 2):.1f}%.", "",
            "| Both sides fail each task in | 1 in 100 | 2 in 100 | 5 in 100 | 10 in 100 |", "| :- | :- | :- | :- | :- |",
            "| The page wrongly names a task that the plugin fails, in % | " + " | ".join(f"{100 * v:.1f}" for v in same) + " |", "",
            "| On one task the plugin alone fails in | 25 in 100 | 50 in 100 | 75 in 100 | 100 in 100 |", "| :- | :- | :- | :- | :- |",
            "| The page names it, in % | " + " | ".join(pc(v) for v in lone) + " |"]
    return out


if __name__ == "__main__":
    lines = main()
    print("\n".join(lines))
    if sys.argv[1:] == ["check"]:
        have = (Path(__file__).resolve().parent / "RULES.md").read_text(encoding="utf-8").splitlines()
        lost = [x for x in lines if x not in have]
        print("every line is in RULES.md" if not lost else "NOT IN RULES.md:\n" + "\n".join(lost))
        sys.exit(bool(lost))
