"""How often the rule is wrong, found with the rule's own code (rule.py). sim.py prints the tables; sim.py check ends with 1 unless each of their lines is in RULES.md.
Standard library, fixed seeds."""
import math, os, random, sys
from multiprocessing import Pool
from pathlib import Path

import conf, rule

N, TASKS, RUNS = 3000, len(conf.TASKS), conf.RUNS
RUN = .30  # the spread of one run's price around its task's
PRICES = [.2, .3, .3, .4, .4, .5, .5, .6, .6, .8, 1.0, 1.4]  # dollars a task


def prices(args) -> list:
    """How often the rule says less and more at one true ratio, where the tasks' own ratios spread by `task` around it and `unsolved` of the runs are charged one more."""
    seed, ratio, task, n, unsolved = args
    rng, words, err = random.Random(seed), {}, -RUN * RUN / 2
    for _ in range(N):
        pairs = []
        for i in range(n):
            c, own = PRICES[i % len(PRICES)], ratio * math.exp(rng.gauss(0, task))
            pairs.append(tuple(sum(c * r * math.exp(rng.gauss(err, RUN)) + c * (rng.random() < unsolved) for _ in range(RUNS)) / RUNS for r in (1.0, own)))
        w = rule.compare(pairs)["word"]
        words[w] = words.get(w, 0) + 1
    return [words.get(w, 0) / N for w in (rule.LESS, rule.MORE)]


def moved(args) -> list:
    """The same where nothing is saved in all: `off` is saved on each of the cheaper three quarters of the tasks, and lost again on the dear ones, some more, some less."""
    seed, off = args
    rng, words, err = random.Random(seed), {}, -RUN * RUN / 2
    costs = sorted(PRICES[i % len(PRICES)] for i in range(TASKS))
    cheap = costs[:TASKS * 3 // 4]
    dear = costs[len(cheap):]
    back = 1 + off * sum(cheap) / sum(dear)
    for _ in range(N):
        true = [(c, 1 - off) for c in cheap] + [(c, 1 + (back - 1) * rng.choice((0, 1, 2))) for c in dear]
        pairs = [tuple(sum(c * r * math.exp(rng.gauss(err, RUN)) for _ in range(RUNS)) / RUNS for r in (1.0, own)) for c, own in true]
        w = rule.compare(pairs)["word"]
        words[w] = words.get(w, 0) + 1
    return [words.get(w, 0) / N for w in (rule.LESS, rule.MORE)]


def solves(args) -> float:
    """How often the rule says that quality is kept. Plain fails `both` of the runs of every task. The plugin fails `extra` more over all tasks, spread over `on` of them."""
    seed, both, extra, on = args
    rng, hit = random.Random(seed), 0
    for _ in range(N):
        more = {i: extra * TASKS / on for i in rng.sample(range(TASKS), on)} if extra else {}
        tasks = [([rng.random() >= both for _ in range(RUNS)], [rng.random() >= min(1, both + more.get(i, 0)) for _ in range(RUNS)]) for i in range(TASKS)]
        hit += rule.quality(tasks)["word"] == rule.KEPT
    return hit / N


RATIOS = (1.15, 1.0, .9, .85, .8, .7, .6)
SPREADS = ((.2, 0, "by 0.2"), (.35, 0, "by 0.35"), (.5, 0, "by 0.5"), (.35, .05, "by 0.35, and 5 runs in 100 unsolved on both sides"))
MOVED = (.2, .4)
FAIL = (0, .02, .05, .10)
WORSE = ((.10, TASKS, "on every task a little"), (.10, 6, "on six tasks"), (.10, 3, "on three tasks"), (.15, TASKS, "15 in 100, on every task"), (.15, 4, "15 in 100, on four tasks"))


def main() -> list:
    with Pool(min(6, os.cpu_count() or 2)) as pool:
        cost = pool.map(prices, [(100 * i + j, r, s, TASKS, u) for i, (s, u, _) in enumerate(SPREADS) for j, r in enumerate(RATIOS)], chunksize=1)
        none = pool.map(moved, [(700 + i, off) for i, off in enumerate(MOVED)], chunksize=1)
        same = pool.map(solves, [(500 + i, f, 0, 1) for i, f in enumerate(FAIL)], chunksize=1)
        bad = pool.map(solves, [(600 + 10 * i + j, f, w, on) for i, (w, on, _) in enumerate(WORSE) for j, f in enumerate(FAIL)], chunksize=1)
    pc = lambda v: f"{100 * v:.0f}" if v >= .0995 or not v else f"{100 * v:.1f}"  # noqa: E731
    out = ["| True cost, says less / more in % | " + " | ".join(f"x{r}" for r in RATIOS) + " |", "| :- |" + " :- |" * len(RATIOS)]
    for i, (_, _, name) in enumerate(SPREADS):
        out.append(f"| tasks' own ratios spread {name} | " + " | ".join(f"{pc(a)} / {pc(b)}" for a, b in cost[i * len(RATIOS):(i + 1) * len(RATIOS)]) + " |")
    out += ["", "| Nothing saved in all: what cheap tasks save, dear ones lose | says less / more in % |", "| :- | :- |"]
    out += [f"| {100 * off:.0f}% off on three quarters of the tasks | {pc(a)} / {pc(b)} |" for off, (a, b) in zip(MOVED, none)]
    out += ["", "| Says that quality is kept, in % | " + " | ".join(f"plain fails {100 * f:.0f} in 100" for f in FAIL) + " |", "| :- |" + " :- |" * len(FAIL),
            "| the plugin fails as often | " + " | ".join(map(pc, same)) + " |"]
    for i, (w, _, name) in enumerate(WORSE):
        out.append(f"| it fails {'10 in 100 more, ' if w == .10 else ''}{name}{'' if w == .10 else ''} | " + " | ".join(map(pc, bad[i * len(FAIL):(i + 1) * len(FAIL)])) + " |")
    return out


if __name__ == "__main__":
    lines = main()
    print("\n".join(lines))
    if sys.argv[1:] == ["check"]:
        have = (Path(__file__).resolve().parent / "RULES.md").read_text(encoding="utf-8").splitlines()
        lost = [x for x in lines if x not in have]
        print("every line is in RULES.md" if not lost else "NOT IN RULES.md:\n" + "\n".join(lost))
        sys.exit(bool(lost))
