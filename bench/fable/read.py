"""The reading of RULES.md. Nothing by arm is shown until `main` is closed: then once, by the rule in rule.py, over the tasks whose four arms are whole."""
import collections, statistics as st, sys

import conf, money, rule, step

SAY = {
    rule.LESS: "On {n} tasks, each set off once by a command that starts agents, in a Fable 5.2 session at {effort}, the work cost {x:.0f}% less with Model Router until it was solved (95% range {lo:.0f}% to {hi:.0f}% less).",
    rule.MORE: "On {n} tasks, each set off once by a command that starts agents, in a Fable 5.2 session at {effort}, the work cost {x:.0f}% more with Model Router until it was solved (95% range {lo:.0f}% to {hi:.0f}% more).",
    rule.NONE: "At {effort} we found no proven difference in cost: the work cost {r:.2f} times as much with Model Router as without (95% range {rlo:.2f} to {rhi:.2f}, {n} tasks).",
    rule.FEW: "At {effort} too few tasks were finished to say anything about cost ({n}, and 12 are needed).",
    "cross": "With Model Router in a session at xhigh the work cost {r:.2f} times as much as without it in a session at medium, which is what Claude Code starts with (95% range {rlo:.2f} to {rhi:.2f}, {n} tasks).",
    "typed": "In an Opus 5.6 session, typed plainly and without such a command, Claude Code at medium started no agent on 24 tasks of this kind, and an earlier build of Model Router changed nothing there (cost 1.00, 95% range 0.94 to 1.06).",
    "all solved": "Every arm solved every task, so these tasks can't show a loss of quality.",
    "the plugin fails it": "{task} at {effort}: with Model Router {b} of 3 runs failed, and without it none.",
    "plain fails it": "{task} at {effort}: without Model Router {a} of 3 runs failed, and with it none.",
    "nothing shown": "{task} at {effort}: one side alone solved it the first time, and three runs on each side ({a} failed without Model Router, {b} with it) don't show which is better.",
    "not run again yet": "{task} at {effort}: one side alone solved it. It decides nothing until `again` has run it twice more.",
}
EFFORTS = ("medium", "xhigh")


def whole() -> dict:
    """The tasks whose four arms are there, each as {arm: row}."""
    by = collections.defaultdict(dict)
    for r in step.rows("main"):
        by[r["task"]][r["arm"]] = r
    return {t: by[t] for t, _ in step.groups("main") if len(by[t]) == len(conf.ARMS)}


def deciding() -> list:
    """The tasks that `again` runs, as (task, effort, whether the plugin lost it), the plugin's losses first. Nothing before `main` is closed."""
    if not step.closed("main"):
        return []
    found = [(t, e, arms[f"plain-{e}"]["solved"]) for t, arms in whole().items() for e in EFFORTS
             if rule.decides(arms[f"plain-{e}"]["solved"], arms[f"plugin-{e}"]["solved"])]
    return sorted(found, key=lambda f: not f[2])


def cost(arms: dict, arm: str) -> float:
    return rule.until_solved(arms[arm]["usd"], arms[arm]["visible_ok"], arms["plain-" + arm.split("-")[1]]["usd"])


def gate() -> tuple:
    """Whether the gate has passed, and what it says."""
    got, out = {r["arm"]: r for r in step.rows("gate")}, []
    for r in money.lines(step.ASIDE / "gate.jsonl"):  # the last run may be cut by the ceiling: what it was for had been seen by then
        if r["aside"] == "ceiling" and r["arm"] == "plugin-xhigh":
            got.setdefault(r["arm"], r)
    def say(ok, text):
        out.append(("ok   " if ok else "BAD  ") + text)
        return ok
    if not say(len(got) == 3, f"{len(got)} of its 3 runs are there"):
        return False, "\n".join(out)
    good = [say(all(r["agents"] >= 2 for r in got.values()), "the command starts agents without the plugin and with it: " + ", ".join(str(r["agents"]) for r in got.values()))]
    turns = got["plain-medium"]["turns"]
    good.append(say(len(turns) >= 2 and turns[0]["wrong"] and turns[1]["how"] == "same" and turns[1]["session"] == turns[0]["session"] and got["plain-medium"]["visible_ok"],
                    f"the answer that was taken away is back after {len(turns) - 1} follow-up in the same session" + (f", for ${turns[1]['usd']:.2f}" if len(turns) > 1 else "")))
    gaps = [t["usd_gap"] / t["usd"] for r in got.values() for t in r["turns"] if t["usd_gap"] is not None and t["usd"]]
    good.append(say(gaps and max(gaps) < .05, f"the transcripts' price is Claude Code's own to {100 * max(gaps, default=1):.1f}%"))
    good.append(say(not any(r.get("thin") for r in got.values() if not r["aside"]), "each agent's record has its type, model, effort, tokens, cost and time"))
    m = step.measured()
    price = lambda v: "not known" if v is None else f"{v:.2f}"  # noqa: E731
    main, room = step.forecast("main"), money.left("main")
    out += [f"     xhigh cost {price(m['xhigh'])} times medium here (1.75 was supposed), and the command {price(m['command'])} times the stored price",
            f"     `main` should cost about ${main:.0f}, and ${step.forecast('main', True):.0f} if every task went as this one. ${room:.0f} may be spent on it: " + ("it can start" if main <= room else "IT WON'T START")]
    return all(good), "\n".join(out)


def health() -> None:
    for s in conf.CEILING:
        done, aside = step.rows(s), collections.Counter(r["aside"] for r in money.lines(step.ASIDE / f"{s}.jsonl"))
        if done or aside:
            print(f"{s}: {len(done)} runs on record, set aside {dict(aside) or 0}, {sum(len(r['turns']) > 1 for r in done)} with a follow-up, {sum(bool(r.get('thin')) for r in done)} with a thin record")


def table(tasks: dict) -> None:
    print(f"\n{'dollars until solved (x: not solved, +: charged one more plain run)':68}" + "".join(f"{a:>16}" for a in conf.ARMS))
    for t, arms in tasks.items():
        print(f"  {t:66}" + "".join(f"{cost(arms, a):>14.2f}{' ' if arms[a]['solved'] else 'x'}{' ' if arms[a]['visible_ok'] else '+'}" for a in conf.ARMS))


def people(tasks: dict) -> None:
    print("\nwho did the work, by arm (described, no verdict)")
    for a in conf.ARMS:
        rows_ = [arms[a] for arms in tasks.values()]
        who = [w for r in rows_ for w in r["who"]]
        agents = [w for w in who if w["who"] == "agent"]
        n = lambda f: ", ".join(f"{k} {v}" for k, v in collections.Counter(f(w) for w in agents).most_common(6))  # noqa: E731
        print(f"  {a}: main ${sum(w['usd'] for w in who if w['who'] == 'main'):.2f}, {len(agents)} agents ${sum(w['usd'] for w in agents):.2f}, median {st.median(r['seconds'] for r in rows_) / 60:.0f} min\n"
              f"    ran on {n(lambda w: '+'.join(m.replace('claude-', '') for m in w['models']) + '/' + '+'.join(w['efforts']))}\n    started to {n(lambda w: w['kind'])}")


def main() -> int:
    if step.rows("gate") or (step.ASIDE / "gate.jsonl").is_file():
        print("GATE\n" + gate()[1])
    health()
    levels()
    tasks, groups = whole(), step.groups("main")
    if not step.closed("main"):
        print(f"main: {len(tasks)} of {len(groups)} tasks have all four arms. Nothing by arm is shown before the step is closed.")
        return 0
    base = {t: v for t, v in tasks.items() if t in {x["name"] for x in conf.TASKS}}
    hard = {t: v for t, v in tasks.items() if t not in base}
    print(f"\nRESULT over {len(base)} of {len(conf.TASKS)} tasks and {len(hard)} of {len(conf.HARD)} hard ones, whole in all four arms")
    again = collections.defaultdict(list)
    for r in step.rows("again"):
        again[(r["task"], r["arm"])].append(r["solved"])
    lines = []
    for t, e, _ in deciding():
        a, b = ([tasks[t][f"{s}-{e}"]["solved"], *again[(t, f"{s}-{e}")]] for s in ("plain", "plugin"))
        found = rule.loss(a, b)
        lines.append((found != "the plugin fails it", SAY[found].format(task=t, effort=e, a=sum(not x for x in a[:3]), b=sum(not x for x in b[:3]))))
    for _, text in sorted(lines):  # a task that the plugin fails stands first on the page
        print("QUALITY  " + text)
    if tasks and all(r["solved"] for arms in tasks.values() for r in arms.values()):
        print("QUALITY  " + SAY["all solved"])
    for a in conf.ARMS:
        score = [arms[a]["grade"]["score"] for arms in tasks.values() if arms[a]["grade"].get("score")]
        print(f"  {a}: solved {sum(arms[a]['solved'] for arms in tasks.values())} of {len(tasks)}, missed {sum(s['of'] - s['found'] for s in score)} of {sum(s['of'] for s in score)} items that can be counted, "
              f"{sum(s['stray'] for s in score)} false ones, needed a follow-up on {sum(len(arms[a]['turns']) > 1 for arms in tasks.values())}, never mended {sum(not arms[a]['visible_ok'] for arms in tasks.values())}")
    for name, plain, plugin in (("medium", "plain-medium", "plugin-medium"), ("xhigh", "plain-xhigh", "plugin-xhigh"), ("cross", "plain-medium", "plugin-xhigh")):
        got = rule.compare([(cost(v, plain), cost(v, plugin)) for v in base.values()])
        if "ratio" not in got:
            print(f"COST     too few whole tasks ({got['n']})")
            continue
        (r, lo, hi), word = got["ratio"], got["word"]
        k = dict(n=got["n"], effort=name, r=r, rlo=lo, rhi=hi, x=100 * abs(1 - r), lo=100 * min(abs(1 - lo), abs(1 - hi)), hi=100 * max(abs(1 - lo), abs(1 - hi)))
        print(f"COST     " + SAY["cross" if name == "cross" else word].format(**k) + f" In dollars a task: {got['dollars'][0]:+.2f} ({got['dollars'][1]:+.2f} to {got['dollars'][2]:+.2f}).")
    print("ALWAYS   " + SAY["typed"])
    table(tasks)
    people(tasks)
    return 0


def levels() -> None:
    done = step.rows("levels")
    if len(done) < len(conf.LISTS) * len(conf.LEVELS):  # the first round
        return
    print("\nLEVELS   single agents on lists, items missed or falsely named, of all (described: the plugin under test doesn't change by it)")
    full = [(t, n) for t in [x["name"] for x in conf.LISTS] for n in range(conf.LEVEL_RUNS) if sum((r["task"], r["run"]) == (t, n) for r in done) == len(conf.LEVELS)]
    sums = {}
    for a in conf.LEVELS:
        cell = {t: [r for r in done if r["arm"] == a and r["task"] == t and (t, r["run"]) in full] for t, _ in full}
        # a check without a score counts as one item
        score = {t: [r["grade"].get("score") or {"found": int(r["solved"]), "of": 1, "stray": 0} for r in v] for t, v in cell.items()}
        wrong = {t: (sum(min(s["of"], s["of"] - s["found"] + s["stray"]) for s in v), sum(s["of"] for s in v)) for t, v in score.items()}
        sums[a] = 100 * sum(w for w, _ in wrong.values()) / max(1, sum(n for _, n in wrong.values()))
        print(f"  {a:14} {sums[a]:5.1f} in 100, whole lists {sum(r['solved'] for v in cell.values() for r in v)} of {sum(map(len, cell.values()))}, mean ${st.mean(r['usd'] for v in cell.values() for r in v):.2f}   "
              + ", ".join(f"{t} {w}/{n}" for t, (w, n) in wrong.items() if w))
    for a in ("haiku-medium", "sonnet-medium"):
        print(f"  {a} missed {sums[a] - sums['opus-medium']:+.1f} in 100 against Opus: " + ("at most 2 more, so nothing here speaks against giving it such work" if sums[a] - sums["opus-medium"] <= 2 else "MORE THAN 2, so such work shouldn't go to it"))


if __name__ == "__main__":
    sys.exit(main())
