"""How often a proof's claim is SHOWN, by rule.py, where the truth is known: on studies drawn from the published runs of bench/everyday, and on made-up ones. Free, some minutes.
run.sh odds_seen [ROUNDS [STUDIES]]; the number of tasks and the margin come from conf.py. RULES.md has what it printed.
A study drawn from the records: its tasks are drawn with replacement from the 40 there, and for each side the runs of a task from the six there. That takes what came out there for the
truth. The rule itself is rule.claim(). `shown` gives the same words and is far faster; `same` holds the two against each other."""
import csv, math, random, sys
from pathlib import Path

import conf, rule

A, B = conf.BASE, "router"
RUNS = next((p for p in (conf.HERE.parent / "everyday/runs.csv", conf.REPO / "bench/everyday/runs.csv") if p.is_file()), None)
mean = lambda v: sum(v) / len(v)  # noqa: E731
_most = {}


def records() -> list:
    """For each task of the everyday round: the dollars of its runs and which were solved, without the plugin and with it."""
    out = {}
    with open(RUNS, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not r["aside"] and r["side"] != "sonnet":
                usd, won = out.setdefault(r["task"], {"plain": ([], []), "plugin": ([], [])})[r["side"]]
                usd.append(float(r["usd"]))
                won.append(int(r["solved"]))
    return [out[t] for t in sorted(out)]


def bill(tasks: list, power: float) -> float:
    """What all tasks together cost with the plugin, against without, once each task's own ratio is taken to a power: 1 is as it came out, 0 is no difference on any task."""
    pairs = [(mean(t["plain"][0]), mean(t["plugin"][0])) for t in tasks]
    return sum(a * (b / a) ** power for a, b in pairs) / sum(a for a, _ in pairs)


def power_for(tasks: list, want: float) -> float:
    lo, hi = 0.0, 1.0
    for _ in range(50):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if bill(tasks, mid) < want else (mid, hi)
    return lo


def drawn(rng, records_: list, tasks: int, rounds: int, solved="seen", power=1.0, scale=1.0) -> list:
    """[(dollars and solved runs without the plugin, the same with it) for each task]. `solved`: as seen, as without the plugin, or that and so many fewer: (share, of which share of the tasks)."""
    out = []
    for t in rng.choices(records_, k=tasks):
        (ua, wa), (ub, wb) = t["plain"], t["plugin"]
        by = (mean(ub) / mean(ua)) ** (power - 1) * scale
        i, j = [rng.randrange(len(ua)) for _ in range(rounds)], [rng.randrange(len(ub)) for _ in range(rounds)]
        won = [wb[k] for k in j]
        if solved != "seen":
            won = [rng.choice(wa) for _ in j]
            if solved != "plain":
                less = solved[0] / solved[1] if rng.random() < solved[1] else 0
                won = [int(w and rng.random() >= less) for w in won]
        out.append(([ua[k] for k in i], [wa[k] for k in i], [ub[k] * by for k in j], won))
    return out


def made(rng, _, tasks: int, rounds: int, ratio: float, own: float, dear=0.0, less=0.0) -> list:
    """A made-up study. A task's price spreads by 0.42 and one run by 0.15, about as in the everyday round; the tasks' own ratios spread by `own` around `ratio`, and dear tasks save less by
    `dear`. One task in seven fails one run in six on either side."""
    out = []
    for _ in range(tasks):
        z, fail = rng.gauss(0, 1), 1 / 6 if rng.random() < 1 / 7 else 0
        price = .5 * math.exp(.42 * z)
        with_ = price * ratio * math.exp(dear * z + rng.gauss(0, own))
        usd = lambda x: [x * math.exp(rng.gauss(0, .15)) for _ in range(rounds)]  # noqa: E731
        out.append((usd(price), [int(rng.random() >= fail) for _ in range(rounds)], usd(with_), [int(rng.random() >= fail + less) for _ in range(rounds)]))
    return out


def most(hits: int, of: int) -> float:
    if (hits, of) not in _most:
        _most[hits, of] = rule.most(hits, of)
    return _most[hits, of]


def below(values: list) -> bool:
    """Whether the upper limit is below zero, also with any one value left out."""
    n, total, squares = len(values), sum(values), sum(v * v for v in values)
    up = lambda n, s, q: s / n + math.sqrt(max(0.0, q - s * s / n) / (n - 1) / n) * rule.quantile(n - 1)  # noqa: E731
    return up(n, total, squares) < 0 and all(up(n - 1, total - v, squares - v * v) < 0 for v in values)


def shown(study: list) -> tuple:
    """(costs less, solves as often) of a study without a missing run."""
    paid = [(b := mean(ua), b + b * (1 - mean(wa)), mean(ub) + b * (1 - mean(wb)))[1:] for ua, wa, ub, wb in study]
    each, pairs = [mean(wb) - mean(wa) for _, wa, _, wb in study], [p for _, wa, _, wb in study for p in zip(wa, wb)]
    lost, won, n = sum(a > b for a, b in pairs), sum(b > a for a, b in pairs), len(pairs)
    _, low, high = rule.limits(each)
    low, high = min(low, won / n - most(lost, n)), max(high, most(won, n) - lost / n)
    return below([math.log(b / a) for a, b in paid]) and below([b - a for a, b in paid]), low >= -conf.NUMBERS["margin"] / 100 and high >= 0


def same(studies: list) -> int:
    """On how many studies rule.claim() gives the same words."""
    side = lambda usd, won: {"usd": usd, "share": won, "prompts": [{"usd": usd, "solved": bool(won)}]}  # noqa: E731
    hits = 0
    for study in studies:
        tasks = {i: [{A: side(ua[k], wa[k]), B: side(ub[k], wb[k])} for k in range(len(ua))] for i, (ua, wa, ub, wb) in enumerate(study)}
        hits += tuple(rule.claim(tasks, B, A, ["costs less", "solves as often"]).values()) == shown(study)
    return hits


def main() -> None:
    seen, tasks = records(), len(conf.TASKS)
    rounds, studies = (list(map(int, sys.argv[1:])) + [conf.NUMBERS["rounds"], 4000][len(sys.argv) - 1:])[:2]
    truths = [("as the everyday round came out", {}), ("the same, but it solves as often as Opus alone", {"solved": "plain"}), ("and all tasks together cost 0.92 times as much", {"solved": "plain", "power": power_for(seen, .92)}),
              ("nothing is saved on any task", {"solved": "plain", "power": 0}), ("small tasks save, and dear ones lose as much", {"solved": "plain", "scale": 1 / bill(seen, 1)}),
              ("5 in 100 fewer solved, a little on every task", {"solved": (.05, 1)}), ("5 in 100 fewer solved, on one task in ten", {"solved": (.05, .1)}),
              ("10 in 100 fewer solved, a little on every task", {"solved": (.1, 1)}), ("10 in 100 fewer solved, on one task in ten", {"solved": (.1, .1)})]
    spreads = [("0.8 times the cost, tasks' own ratios spread by 0.2", {"ratio": .8, "own": .2}), ("0.8 times, spread by 0.35", {"ratio": .8, "own": .35}), ("0.8 times, spread by 0.35, and dear tasks save less", {"ratio": .8, "own": .35, "dear": .15}),
               ("0.8 times, spread by 0.5", {"ratio": .8, "own": .5}), ("0.9 times, spread by 0.35", {"ratio": .9, "own": .35}), ("the same cost, spread by 0.35", {"ratio": 1, "own": .35}),
               ("0.8 times, spread by 0.35, and 10 in 100 fewer solved", {"ratio": .8, "own": .35, "less": .1})]
    rng = random.Random(conf.SEED)
    some = [make(rng, seen, tasks, 4 + i % 3, **kinds[i % len(kinds)][1]) for i in range(60) for make, kinds in ((drawn, truths), (made, spreads))]
    print(f"rule.claim() gives the same words on {same(some)} of {len(some)} studies")
    print(f"{tasks} tasks, {rounds} rounds, {studies} studies a line. Of 100 studies: the claim is shown, costs less holds, solves as often holds")
    for title, make, kinds in (("Drawn from the everyday round's runs", drawn, truths), ("Made up", made, spreads)):
        print(f"\n| {title} | Shown | Costs less | Solves as often |\n| :- | -: | -: | -: |")
        for name, truth in kinds:
            got = [shown(make(rng, seen, tasks, rounds, **truth)) for _ in range(studies)]
            of = lambda n: f"{100 * n / studies:.1f}" if 0 < n < .1 * studies else f"{100 * n / studies:.0f}"  # noqa: E731
            print(f"| {name} | {of(sum(a and b for a, b in got))} | {of(sum(a for a, _ in got))} | {of(sum(b for _, b in got))} |", flush=True)


if __name__ == "__main__":
    main()
