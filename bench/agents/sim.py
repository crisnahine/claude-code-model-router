"""How often the rule is wrong, found with the rule's own code (rule.py), on made-up rounds with the published prices and spreads of the two rounds of 0.3.1.
sim.py prints the tables; sim.py check ends with 1 unless each of their lines is in RULES.md. Standard library, fixed seeds, about a minute on two cores."""
import math, os, random, statistics, sys
from multiprocessing import Pool
from pathlib import Path

import conf, rule

N = 20000
PAIRS = {s: [(t["usd"][f"plain-{s}"], t["usd"][f"plugin-{s}"]) for t in conf.TASKS] for s in conf.SESSIONS}
LOGS = {s: [math.log(b / a) for a, b in v] for s, v in PAIRS.items()}
SEEN = {s: [x - statistics.mean(v) for x in v] for s, v in LOGS.items()}  # how each published pair differs from the mean of its round
# The spread of one run and of a task's own ratio. Two runs and a task together give what the published pairs show: 0.34 in the Fable session and 0.25 in the Opus session.
SPREAD = {"fable": (.19, .212), "opus": (.14, .159), "wide": (.30, .23)}


def studies(args) -> tuple:
    """How often N made-up rounds say "costs less" and "costs more" in one session at one true cost ratio. `spread`: a key of SPREAD, or "seen" for the published pairs' own
    differences drawn with replacement. `redo`: how many runs in 100 are done again at 1.3 times their price more. `never`: how many are never mended, after four sessions
    for 2.3 times the price, and charged one more plain run. `tasks`: how many are whole."""
    seed, session, spread, ratio, redo, never, tasks = args
    rng, words, plain = random.Random(seed), {}, [a for a, _ in PAIRS[session]]
    run, task = SPREAD.get(spread, (0, 0))
    for _ in range(N):
        pairs = []
        for c in (plain if tasks == len(plain) else rng.sample(plain, tasks)):
            own, row = rng.choice(SEEN[session]) if spread == "seen" else rng.gauss(0, task), []
            for r in (1.0, ratio * math.exp(own)):
                usd, luck = c * r * math.exp(rng.gauss(-run * run / 2, run)), rng.random() * 100
                row.append((usd * (2.3 if luck < never + redo else 1), luck >= never))
            pairs.append(tuple(rule.until_solved(usd, ok, row[0][0]) for usd, ok in row))
        w = rule.compare(pairs)["word"]
        words[w] = words.get(w, 0) + 1
    return tuple(words.get(w, 0) / N for w in (rule.LESS, rule.MORE))


def fewer(args) -> float:
    """How often the rule says that the plugin solves fewer tasks in one session of 21. Every run fails with the chances `plain` and `plugin`; `one`: one task that the plugin
    alone fails, with that chance."""
    seed, plain, plugin, one = args
    rng, hit = random.Random(seed), 0
    for _ in range(N):
        tasks = []
        for i in range(21):
            runs = [[rng.random() >= p] for p in (plain, max(plugin, one if i == 0 else 0))]
            if rule.decides(runs[0][0], runs[1][0]):
                for side, p in zip(runs, (plain, max(plugin, one if i == 0 else 0))):
                    side += [rng.random() >= p, rng.random() >= p]
            tasks.append(tuple(runs))
        hit += rule.solves_fewer(tasks)
    return hit / N


RATIOS = (1.3, 1.15, 1.0, .94, .9, .8, .7, .56)
CASES = [("Fable, the spread seen (0.34)", "fable", "fable", 0, 0, 20), ("Fable, the published pairs' own differences", "fable", "seen", 0, 0, 20),
         ("Fable, a wide spread (0.48), 4 runs in 100 done again, 2 never mended", "fable", "wide", 4, 2, 20), ("Fable, 0.34, and 16 tasks whole", "fable", "fable", 0, 0, 16),
         ("Opus, the spread seen (0.25)", "opus", "opus", 0, 0, 20), ("Opus, the published pairs' own differences", "opus", "seen", 0, 0, 20)]
ALIKE = [(.01, .01, 0), (.02, .02, 0), (.05, .05, 0), (.10, .10, 0)]
WORSE = [(0, 0, 1.0), (0, 0, .5), (0, .10, 0), (0, .20, 0), (0, .30, 0)]
TRUE = [(1.0, 1.0), (.9, 1.0), (.8, 1.0), (.7, .94), (.56, .94), (.56, 1.15), (.56, 1.3)]


def main() -> list:
    with Pool(int(os.environ.get("REAL_PARTS") or 2)) as pool:
        got = pool.map(studies, [(100 * i + j, session, spread, r, redo, never, n) for i, (_, session, spread, redo, never, n) in enumerate(CASES) for j, r in enumerate(RATIOS)], chunksize=1)
        same, worse = (pool.map(fewer, [(seed + i, *c) for i, c in enumerate(cells)], chunksize=1) for seed, cells in ((1000, ALIKE), (2000, WORSE)))
    pc = lambda v: f"{100 * v:.0f}"  # noqa: E731
    cell = lambda case, r: got[case * len(RATIOS) + RATIOS.index(r)]  # noqa: E731
    line = lambda name, cells: f"| {name} | " + " | ".join(cells) + " |"  # noqa: E731
    out = [line("True cost, says less / more in %", [f"x{r}" for r in RATIOS]), "| :- |" + " :- |" * len(RATIOS)]
    out += [line(name, [f"{pc(a)} / {pc(b)}" for a, b in (cell(i, r) for r in RATIOS)]) for i, (name, *_) in enumerate(CASES)]
    worst = max(cell(i, 1.0)[0] for i, c in enumerate(CASES) if c[1] == "fable")
    out += ["", f"Where nothing is saved in the Fable session, it says \"costs less\" there in at most {100 * worst:.1f} of 100 rounds.", "",
            line("Both sides fail each run in", [f"{100 * a:.0f} in 100" for a, _, _ in ALIKE]), "| :- |" + " :- |" * len(ALIKE),
            line("Wrongly \"solves fewer\" in a session, in %", [f"{100 * v:.1f}" for v in same]), "",
            line("The plugin alone fails", ["one task every time", "one task half the time", "every task 10 in 100", "every task 20 in 100", "every task 30 in 100"]), "| :- |" + " :- |" * len(WORSE),
            line("\"Solves fewer\" in that session, in %", [pc(v) for v in worse]), "",
            line("True cost in the Fable / in the Opus session", [f"x{f} / x{o}" for f, o in TRUE]), "| :- |" + " :- |" * len(TRUE)]
    for name, ok in (("\"Won\" in %, every run solved", 1.0), ("\"Won\" in %, both sides fail 2 runs in 100", (1 - same[1]) ** 2), ("\"Won\" in %, both sides fail 5 runs in 100", (1 - same[2]) ** 2)):
        out.append(line(name, [f"{100 * cell(0, f)[0] * (1 - cell(4, o)[1]) * ok:.1f}" for f, o in TRUE]))
    return out


if __name__ == "__main__":
    lines = main()
    print("\n".join(lines))
    if sys.argv[1:] == ["check"]:
        have = (Path(__file__).resolve().parent / "RULES.md").read_text(encoding="utf-8").splitlines()
        lost = [x for x in lines if x not in have]
        print("every line is in RULES.md" if not lost else "NOT IN RULES.md:\n" + "\n".join(lost))
        sys.exit(bool(lost))
