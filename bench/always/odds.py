"""How often the rules are wrong and how often they see what is there, by their own code (rule.py) on made-up runs, to help choose the numbers of conf.py. Free, a minute or so.
run.sh odds [TASKS ROUNDS [LOOK_FROM FEWER DEARER MARGIN]]: what isn't given comes from conf.py, and where that is blank from the example below.
The runs: each task has its own share of solved runs (a third of the tasks are always solved, the others spread evenly from 35 to 100 in 100), one run's price spreads by 0.35 around
its task's, and what a side costs on a task by 0.3 around its ratio over all. Single requests: a conversation of eight prompts tells somewhat more than one."""
import math, os, random, sys
from multiprocessing import Pool

import conf, rule

EXAMPLE = {"tasks": 20, "rounds": 3, "look_from": 1, "fewer": 20, "dearer": 1.5, "margin": 10}
N = int(os.environ.get("REAL_N") or 600)
SIDE = "router"


def study(rng, tasks: int, rounds: int, less: float, cost: float) -> dict:
    """The blocks of a made-up study in which SIDE solves `less` fewer of its runs, over the tasks that can fail, and costs `cost` times as much."""
    out = {}
    for t in range(tasks):
        p = 1.0 if t % 3 == 0 else rng.uniform(.35, 1)
        q, price, own = min(1.0, max(0.0, p - less)), math.exp(rng.gauss(0, .6)), cost * math.exp(rng.gauss(0, .3))
        def run(share, usd):
            ok, usd = rng.random() < share, usd * math.exp(rng.gauss(0, .35))
            return {"usd": usd, "share": int(ok), "prompts": [{"usd": usd, "solved": ok}]}
        out[t] = [{conf.BASE: run(p, price), SIDE: run(q, price * own)} for _ in range(rounds)]
    return out


def ask(args) -> tuple:
    """(how often a trial stops the side by its last look, how often a proof says each word), of N studies."""
    seed, n, less, cost = args
    conf.SIDES.clear()
    conf.SIDES.update({conf.BASE: {}, SIDE: {"plugin": "x"}})
    conf.NUMBERS.update(rounds=n["rounds"], look_from=n["look_from"], fewer=n["fewer"], dearer=n["dearer"], margin=n["margin"], least_tasks=2)
    rng, stop, words = random.Random(seed), 0, dict.fromkeys(("solves more", "solves as often", "costs less"), 0)
    for _ in range(N):
        tasks = study(rng, n["tasks"], n["rounds"], less, cost)
        stop += any(rule.stops({t: b[:at] for t, b in tasks.items()}, at) for at in range(1, n["rounds"]))
        got = rule.pair(tasks, conf.BASE, SIDE)
        for w in words:  # "costs less" without leaving each task out, which only makes it rarer
            words[w] += rule.holds(got, w)
    return stop / N, {w: v / N for w, v in words.items()}


TRUE = [("as good, the same price", 0, 1.0), ("as good, 0.8 of the price", 0, .8), ("as good, 0.6 of the price", 0, .6), ("10 in 100 fewer, the same price", .1, 1.0), ("20 in 100 fewer, 0.6 of the price", .2, .6),
        ("30 in 100 fewer, 0.6 of the price", .3, .6), ("10 in 100 more, the same price", -.1, 1.0), ("20 in 100 more, 1.5 times the price", -.2, 1.5), ("as good, twice the price", 0, 2.0)]


if __name__ == "__main__":
    given = dict(zip(EXAMPLE, map(float, sys.argv[1:])))
    n = {**EXAMPLE, **{k: v for k, v in conf.NUMBERS.items() if k in EXAMPLE and v is not None}, **({"tasks": len(conf.TASKS)} if conf.TASKS else {}), **given}
    n.update({k: int(n[k]) for k in ("tasks", "rounds", "look_from")})
    print(f"{n['tasks']} tasks, {n['rounds']} rounds, a trial's look from round {n['look_from']} on, stopped at {n['fewer']:g} in 100 fewer or {n['dearer']:g} times as much, a proof's margin {n['margin']:g} in 100. In 100 studies, {N} made up for each line")
    print(f"  {'what is true of the side':38} {'stopped early':>14} | {'solves more':>12} {'solves as often':>16} {'costs less':>11}")
    with Pool(2) as pool:
        for (name, _, _), (stop, words) in zip(TRUE, pool.imap(ask, [(i, n, less, cost) for i, (_, less, cost) in enumerate(TRUE)])):
            print(f"  {name:38} {100 * stop:14.0f} | " + f"{100 * words['solves more']:12.1f} {100 * words['solves as often']:16.1f} {100 * words['costs less']:11.1f}")
