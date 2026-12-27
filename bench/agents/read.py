"""The reading of RULES.md. Nothing by side is shown until `main` is closed: then by the rule in rule.py, over the tasks that are whole on all four sides."""
import collections, statistics as st, sys

import conf, money, rule, step

SAY = {
    "won": "Model Router won this benchmark: work that starts agents cost less with it in a Fable 5.2 session, and in neither session was it shown to cost more or to solve fewer tasks.",
    "lost": "Model Router didn't win this benchmark: {why}.",
    "waits": "There is no verdict before `again` is over.",
    rule.LESS: "On {n} tasks, each set off once by a command that starts agents, in the {session} session at medium, the work cost {x:.0f}% less with Model Router until it was solved (95% range {lo:.0f}% to {hi:.0f}% less).",
    rule.MORE: "On {n} tasks, each set off once by a command that starts agents, in the {session} session at medium, the work cost {x:.0f}% more with Model Router until it was solved (95% range {lo:.0f}% to {hi:.0f}% more).",
    rule.NONE: "In the {session} session at medium we found no proven difference in cost: the work cost {r:.2f} times as much with Model Router as without (95% range {rlo:.2f} to {rhi:.2f}, {n} tasks).",
    rule.FEW: "In the {session} session too few tasks were finished to say anything about cost ({n}, and 16 are needed).",
    "solved": "In the {session} session {b} of {n} tasks were solved with Model Router and {a} without it, one run each (difference {d:+d}). So few runs can hardly show that a side solves fewer, and they don't show that both solve as many.",
    "all solved": "Every side solved every task, so these tasks can't show a loss of quality.",
    "the plugin fails it": "{task} in the {session} session: with Model Router {b} of 3 runs failed, and without it none.",
    "plain fails it": "{task} in the {session} session: without Model Router {a} of 3 runs failed, and with it none.",
    "nothing shown": "{task} in the {session} session: one side alone solved it the first time, and three runs on each side ({a} failed without Model Router, {b} with it) don't show which is better.",
    "not run again yet": "{task} in the {session} session: one side alone solved it. It decides nothing until `again` has run it twice more.",
    "the plugin lost it": "{task} in the {session} session: only without Model Router was it solved, and the money ended before its repeats. It counts as a task that Model Router fails.",
    "plain lost it": "{task} in the {session} session: only with Model Router was it solved, and the money ended before its repeats. It counts for nothing.",
    "cross": "With Model Router in a Fable 5.2 session the work cost {r:.2f} times as much as without it in an Opus 5.6 session (95% range {rlo:.2f} to {rhi:.2f}, {n} tasks).",
    "typed": "In an Opus 5.6 session, typed plainly and without such a command, Claude Code at medium started no agent on 24 tasks of this kind, and an earlier build of Model Router changed nothing there (cost 1.00, 95% range 0.94 to 1.06).",
    "known": "These tasks aren't new to Model Router: a line of its guide for agents was changed after sessions on them had been read. So this round says whether the build saves on them, and not how much it saves on other work.",
    "before": "In the round on Model Router 0.3.1 the same 20 tasks cost 0.56 times as much with it in a Fable 5.2 session (95% range 0.48 to 0.66) and 0.94 times in an Opus 5.6 session (0.83 to 1.05). The rounds didn't run side by side, so a difference between them proves nothing.",
}
WHY = {"too few": "too few tasks were finished", "not less": "no lower cost was proven in the Fable 5.2 session", "more in fable": "it cost more in the Fable 5.2 session",
       "more in opus": "it cost more in the Opus 5.6 session", "fewer in fable": "it solved fewer tasks in the Fable 5.2 session", "fewer in opus": "it solved fewer tasks in the Opus 5.6 session"}


def whole() -> dict:
    """The tasks whose four arms are there, each as {arm: row}."""
    by = collections.defaultdict(dict)
    for r in step.rows("main"):
        by[r["task"]][r["arm"]] = r
    return {t: by[t] for t, _ in step.groups("main") if len(by[t]) == len(conf.ARMS)}


def deciding() -> list:
    """The tasks that `again` runs, as (task, session, whether the plugin lost it), the plugin's losses first. Nothing before `main` is closed."""
    if not step.closed("main"):
        return []
    found = [(t, s, arms[f"plain-{s}"]["solved"]) for t, arms in whole().items() for s in conf.SESSIONS if rule.decides(arms[f"plain-{s}"]["solved"], arms[f"plugin-{s}"]["solved"])]
    return sorted(found, key=lambda f: not f[2])


def cost(arms: dict, arm: str) -> float:
    return rule.until_solved(arms[arm]["usd"], arms[arm]["visible_ok"], arms["plain-" + arm.split("-")[1]]["usd"])


def verdict() -> dict:
    """All that the rule says, once `main` is closed: the comparison of the costs in each session and across, the runs of each task as solved or not, what they say, and the
    reasons why the round isn't won, or None before `again` is over."""
    tasks, again = whole(), collections.defaultdict(list)
    for r in sorted(step.rows("again"), key=lambda r: r["run"]):
        again[(r["task"], r["arm"])].append(r["solved"])
    base = [v for t, v in tasks.items() if t in {x["name"] for x in conf.TASKS}]
    pair = lambda a, b: rule.compare([(cost(v, a), cost(v, b)) for v in base])  # noqa: E731
    costs = {**{s: pair(f"plain-{s}", f"plugin-{s}") for s in conf.SESSIONS}, "cross": pair("plain-opus", "plugin-fable")}
    runs = {s: {t: tuple([v[a]["solved"], *again[(t, a)]] for a in (f"plain-{s}", f"plugin-{s}")) for t, v in tasks.items()} for s in conf.SESSIONS}
    over = step.closed("again")
    said = [(t, s, rule.loss(*runs[s][t], over)) for t, s, _ in deciding()]
    why = rule.why_not({s: costs[s]["word"] for s in conf.SESSIONS}, {s: rule.solves_fewer(list(runs[s].values())) for s in conf.SESSIONS}) if over else None
    return {"tasks": tasks, "base": len(base), "costs": costs, "runs": runs, "said": said, "why": why}


def result(why: list) -> str:
    return SAY["waits"] if why is None else SAY["lost"].format(why=", and ".join(WHY[w] for w in why)) if why else SAY["won"]


def gate() -> tuple:
    """Whether the gate has passed, and what it says."""
    got, out = {r["arm"]: r for r in step.rows("gate")}, []
    def say(ok, text):
        out.append(("ok   " if ok else "BAD  ") + text)
        return ok
    if not say(len(got) == len(conf.ARMS), f"{len(got)} of its {len(conf.ARMS)} runs are there"):
        return False, "\n".join(out)
    good = [say(all(r["agents"] >= 2 for r in got.values()), f"the command starts agents on every side, at least {min(r['agents'] for r in got.values())}")]
    first = got["plain-fable"]
    turns = first["turns"]
    good.append(say(len(turns) >= 2 and turns[0]["wrong"] and turns[1]["how"] == "same" and turns[1]["session"] == turns[0]["session"] and first["visible_ok"],
                    f"the answer that was taken away is back after {len(turns) - 1} follow-up in the same session" + (f", for ${turns[1]['usd']:.2f}" if len(turns) > 1 else "")))
    gaps = [t["usd_gap"] / t["usd"] for r in got.values() for t in r["turns"] if t["usd_gap"] is not None and t["usd"]]
    good.append(say(gaps and max(gaps) < .05, f"the transcripts' price is Claude Code's own to {100 * max(gaps, default=1):.1f}%"))
    good.append(say(not any(r.get("thin") for r in got.values()), "each agent's record has its type, model, effort, tokens, cost and time"))
    seen, main, room = step.measured("gate"), step.forecast("main"), money.left("main")
    out += [f"     its runs cost {seen:.2f} times what these runs cost in the rounds of 0.3.1, all sides together",
            f"     `main` should cost about ${main:.0f}, and ${main * seen:.0f} if every task went as this one. ${room:.0f} may be spent on it: " + ("it can start" if main <= room else "IT WON'T START")]
    return all(good), "\n".join(out)


def health() -> None:
    for s in conf.CEILING:
        done, aside = step.rows(s), collections.Counter(r["aside"] for r in money.lines(step.ASIDE / f"{s}.jsonl"))
        if done or aside:
            busy = sum(any(x and step.overloaded(x) for x in (r["load_start"], r["load_end"])) for r in done)
            print(f"{s}: {len(done)} runs on record, set aside {dict(aside) or 0}, {sum(len(r['turns']) > 1 for r in done)} with a follow-up, {sum(bool(r.get('thin')) for r in done)} with a thin record, "
                  f"{busy} that began or ended on an overloaded machine, {sum(bool(t['left']) for r in done for t in r['turns'])} sessions that left jobs behind, which were ended")


def table(tasks: dict) -> None:
    print(f"\n{'dollars until solved (x: not solved, +: charged one more plain run)':68}" + "".join(f"{a:>16}" for a in conf.ARMS))
    for t, arms in tasks.items():
        print(f"  {t:66}" + "".join(f"{cost(arms, a):>14.2f}{' ' if arms[a]['solved'] else 'x'}{' ' if arms[a]['visible_ok'] else '+'}" for a in conf.ARMS))


def people(tasks: dict) -> None:
    print("\nwho did the work, by side (described, no verdict)")
    for a in conf.ARMS:
        rows_ = [arms[a] for arms in tasks.values()]
        who = [w for r in rows_ for w in r["who"]]
        agents = [w for w in who if w["who"] == "agent"]
        n = lambda f: ", ".join(f"{k} {v}" for k, v in collections.Counter(f(w) for w in agents).most_common(6))  # noqa: E731
        print(f"  {a}: main ${sum(w['usd'] for w in who if w['who'] == 'main'):.2f}, {len(agents)} agents ${sum(w['usd'] for w in agents):.2f}, median {st.median(r['seconds'] for r in rows_) / 60:.0f} min\n"
              f"    ran on {n(lambda w: '+'.join(m.replace('claude-', '') for m in w['models']) + '/' + '+'.join(w['efforts']))}\n    started to {n(lambda w: w['kind'])}")


def told(got: dict, say: str, session: str = "") -> str:
    """The sentence on cost with its figures in it."""
    if got["word"] == rule.FEW:
        return SAY[rule.FEW].format(session=session, n=got["n"])
    r, lo, hi = got["ratio"]
    k = dict(n=got["n"], session=session, r=r, rlo=lo, rhi=hi, x=100 * abs(1 - r), lo=100 * min(abs(1 - lo), abs(1 - hi)), hi=100 * max(abs(1 - lo), abs(1 - hi)))
    return SAY[say].format(**k) + f" In dollars a task: {got['dollars'][0]:+.2f} ({got['dollars'][1]:+.2f} to {got['dollars'][2]:+.2f})."


def main() -> int:
    if step.rows("gate") or (step.ASIDE / "gate.jsonl").is_file():
        print("GATE\n" + gate()[1])
    health()
    tasks, groups = whole(), step.groups("main")
    if not step.closed("main"):
        print(f"main: {len(tasks)} of {len(groups)} tasks have all four sides. Nothing by side is shown before the step is closed.")
        return 0
    got = verdict()
    lack = [t for t, _ in groups if t not in tasks]
    print(f"\nRESULT over {got['base']} of {len(conf.TASKS)} tasks and {len(tasks) - got['base']} of {len(conf.HARD)} hard ones, whole on all four sides" + (f". Not whole: {', '.join(lack)}" if lack else ""))
    print("VERDICT  " + result(got["why"]))
    lines = [(not said.startswith("the plugin"), SAY[said].format(task=t, session=conf.SESSIONS[s], a=sum(not x for x in got["runs"][s][t][0][:3]), b=sum(not x for x in got["runs"][s][t][1][:3])))
             for t, s, said in got["said"]]
    for _, text in sorted(lines):  # a task that the plugin fails stands first
        print("QUALITY  " + text)
    if tasks and all(r["solved"] for arms in tasks.values() for r in arms.values()):
        print("QUALITY  " + SAY["all solved"])
    for s, name in conf.SESSIONS.items():
        print("COST     " + told(got["costs"][s], got["costs"][s]["word"], name))
        a, b = (sum(arms[f"{side}-{s}"]["solved"] for arms in tasks.values()) for side in ("plain", "plugin"))
        print("SOLVED   " + SAY["solved"].format(session=name, n=len(tasks), a=a, b=b, d=b - a))
    if got["costs"]["cross"]["word"] != rule.FEW:
        print("ALWAYS   " + told(got["costs"]["cross"], "cross"))
    for k in ("typed", "known", "before"):
        print("ALWAYS   " + SAY[k])
    print()
    for a in conf.ARMS:
        score = [arms[a]["grade"]["score"] for arms in tasks.values() if arms[a]["grade"].get("score")]
        print(f"  {a}: solved {sum(arms[a]['solved'] for arms in tasks.values())} of {len(tasks)}, missed {sum(s['of'] - s['found'] for s in score)} of {sum(s['of'] for s in score)} items that can be counted, "
              f"{sum(s['stray'] for s in score)} false ones, needed a follow-up on {sum(len(arms[a]['turns']) > 1 for arms in tasks.values())}, never mended {sum(not arms[a]['visible_ok'] for arms in tasks.values())}")
    table(tasks)
    people(tasks)
    return 0


if __name__ == "__main__":
    sys.exit(main())
