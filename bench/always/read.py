"""The reading of RULES.md: what each side solved, what it cost and how long it took, any two sides against each other, and the same for each kind of task. A trial is read over its
complete rounds, a proof once, when `main` is closed; before that nothing by side is shown. Single requests and conversations never stand in one line."""
import collections, json, statistics as st, sys

import conf, money, rule, step

SAY = {
    "holds": "SHOWN: {side} against {against}: {words}.",
    "fails": "NOT SHOWN: {side} against {against}: {words}. What holds of it alone: {some}.",
    "won": "Model Router won this benchmark.",
    "lost": "Model Router didn't win this benchmark.",
    "fewer": "{side} solves fewer than {against}.",
    "beside": "{side} against {against}: a task cost {cost:.2f} times as much until it was solved (95% range {cost_low:.2f} to {cost_high:.2f}), and all tasks together {bill:.2f} times. The difference in what was solved is {more:+.1f} in 100 (95% range {more_low:+.1f} to {more_high:+.1f}).",
    "stopped": "{side} was stopped after round {n}: {why}.",
    "trial": "This is a trial. It chooses what to prove, and nothing in it may be used as proof.",
    "ranges": "Each range is a 95% range by itself. Among many of them some are wrong by chance.",
    "runs": "The range beside a side's solved runs counts each run as a trial of its own. The runs of one task are alike, so that range is too narrow, and no claim goes by it.",
    "tasks": "All of it speaks of these tasks. Other tasks can come out differently.",
    "how": "The sessions ran without a person at the keyboard (claude -p), in a sandbox, with no CLAUDE.md.",
    "unsorted": "In {n} of {of} runs of {side} the plugin sorted nothing.",
}


def crowded(row: dict) -> bool:
    """Whether the fixed small job took more than OVER times its CPU time just before the run or just after it."""
    return any(got and step.overloaded(got) for got in (row.get("load_start"), row.get("load_end")))


def health() -> None:
    done, aside = step.rows("main"), collections.Counter(r["aside"] for r in money.lines(step.ASIDE / "main.jsonl"))
    print(f"a {conf.USE}: {len(done)} of {len(step.groups())} runs on record, set aside {dict(aside) or 0}, {sum(any(p['answers'] > 1 for p in r['prompts'] if 'answers' in p) for r in done)} with a follow-up, "
          f"{sum(t['ended_by'] == 'time' for r in done for t in r['turns'])} sessions ended by their time, {sum(bool(r.get('thin')) for r in done)} with a thin record, "
          f"{sum(map(crowded, done))} that began or ended on an overloaded machine")


def held() -> str:
    """Why the reading may not be trusted, or nothing: it must use the rules, the code, the builds and the tasks that were frozen before the first run, and so must each row."""
    frozen = json.loads((conf.OUT / "FROZEN.json").read_text())
    now = step.frozen_now()
    odd = [k for k in now if k not in ("claude", "claude_hash") and now[k] != frozen.get(k)]
    rows = [r["id"] for r in step.rows("main") if any(r[k] != frozen[k] for k in ("rules_hash", "code_hash")) or r["plugin_hash"] != frozen["plugins"].get(r["side"])]
    return (f"not as frozen: {', '.join(odd)}. " if odd else "") + (f"{len(rows)} rows are of other files: {', '.join(rows[:5])}" if rows else "")


def times(v: tuple) -> str:
    """A ratio with its range; a single task has none."""
    return f"x{v[0]:.2f}" + (f" ({v[1]:.2f} to {v[2]:.2f})" if v[1] is not None else " (one task: no range)")


def table(title: str, tasks: dict, pairs: list) -> None:
    """One set of tasks, {task: blocks}: a line for each side, then a line for each of `pairs`."""
    rows = {s: [b[s] for v in tasks.values() for b in v if s in b] for s in conf.SIDES}
    talk = any(len(r["prompts"]) > 1 for some in rows.values() for r in some)
    print(f"\n{title}: {len(tasks)} {'conversations' if talk else 'tasks'}\n  {'side':18}{'solved':>12}{'95% range':>14}{'seen/hidden':>13}{'$ a run':>9}{'$ a solved':>12}{'own $':>8}{'minutes':>9}")
    for s, some in rows.items():
        if not some:
            continue
        asked = [p for r in some for p in r["prompts"]]
        k, usd, (_, low, high) = sum(p["solved"] for p in asked), sum(r["usd"] for r in some), rule.span([r["share"] for r in some])
        why = collections.Counter(p["failure"] for p in asked)
        print(f"  {s:18}{f'{k} of {len(asked)}':>12}{f'{100 * low:.0f} to {100 * high:.0f}%':>14}{f'''{why['seen'] + why['not reached']}/{why['hidden']}''':>13}{usd / len(some):>9.2f}"
              f"{f'{usd / k:.2f}' if k else 'none':>12}{sum(r['unseen'] for r in some) / len(some):>8.3f}{st.median(r['seconds'] for r in some) / 60:>9.1f}")
    for a, b in pairs:
        got = rule.pair(tasks, a, b)
        if got["blocks"]:
            mean, low, high = (100 * x for x in got["solved"])
            print(f"  {f'{b} against {a}':34} solved {mean:+.1f} in 100 ({low:+.1f} to {high:+.1f}), cost {times(got['spent'])}, until solved {times(got['until'])}, {got['blocks']} pairs of runs")


def by_prompt(tasks: dict) -> None:
    """Where in a conversation its prompts are solved and what each costs there."""
    print("\nby the place of the prompt in its conversation: solved, dollars, share of its runs that found a warm cache")
    for s in conf.SIDES:
        rows = [b[s] for v in tasks.values() for b in v if s in b]
        each = collections.defaultdict(list)
        for r in rows:
            for p in r["prompts"]:
                each[p["n"]].append(p)
        if rows:
            print(f"  {s:18}" + "  ".join(f"{n}: {sum(p['solved'] for p in v)}/{len(v)} ${sum(p.get('usd', 0) for p in v) / len(v):.2f} {sum(bool(p.get('cached_at_start')) for p in v)}/{len(v)}{' after a pause' if v[0]['pause'] else ''}" for n, v in sorted(each.items())))


def ran(rows: list) -> None:
    print("\nwhat the requests went out on, and the plugin's own")
    for s in conf.SIDES:
        some = [r for r in rows if r["side"] == s]
        if not some:
            continue
        count = {who: collections.Counter() for who in ("main", "agent")}
        for r in some:
            for t in r["turns"]:
                for q in t["requests"]:
                    count[q[0]][f"{q[1].replace('claude-', '')} at {q[2]}"] += 1
        say = lambda c: ", ".join(f"{k} {n}" for k, n in c.most_common()) or "none"  # noqa: E731
        print(f"  {s}: conversation: {say(count['main'])}; agents: {say(count['agent'])}")
        if conf.SIDES[s].get("plugin"):
            own = collections.defaultdict(collections.Counter)
            for r in some:
                for sort, x in r["own"].items():
                    own[sort].update({"n": x["n"], "answered": x["answered"], **{f"as {w}": n for w, n in x["words"].items()}, **{f"on {m.replace('claude-', '')}": n for m, n in x["models"].items()}})
            print(f"  {'':{len(s)}}  its own requests, ${sum(r['unseen'] for r in some):.3f} in all: " + ("; ".join(f"{sort} {c['n']} ({c['answered']} answered, {', '.join(f'{k} {n}' for k, n in c.items() if k[:3] in ('as ', 'on '))})" for sort, c in own.items()) or "none"))
        if conf.sorts(s):
            print("  " + SAY["unsorted"].format(n=sum(not r["own"] for r in some), of=len(some), side=s))


def main() -> int:
    health()
    if held():
        print("NO READING: " + held())
        return 1
    if conf.USE == "proof" and not step.closed("main"):
        print("Nothing by side is shown before the step is closed.")
        return 0
    if conf.USE == "trial":
        looked = money.lines(step.LOOKS)
        if not looked:
            print("No round is complete yet.")
            return 0
        tasks = step.blocks("main", len(looked))
        print(f"\nREADING of a trial after {len(looked)} of {conf.NUMBERS['rounds']} rounds")
        for look in looked:
            for s, why in look["stop"].items():
                print("STOPPED  " + SAY["stopped"].format(side=s, n=look["round"], why=why))
    else:
        tasks = {t: [b for b in v if len(b) == len(conf.SIDES)] for t, v in step.blocks("main", conf.NUMBERS["rounds"]).items()}
        print(f"\nREADING of a proof over {sum(map(bool, tasks.values()))} of {len(conf.TASKS)} tasks, {sum(map(len, tasks.values()))} blocks with a run of each side")
    tasks = {t: v for t, v in tasks.items() if any(v)}
    if not tasks:
        print("No block has a run of each side.")
        return 0
    if conf.USE == "proof":
        won = True
        for side, against, words in conf.CLAIMS:
            got = rule.claim(tasks, side, against, words)
            won &= all(got.values())
            if rule.fewer(rule.pair(tasks, against, side)):
                print("VERDICT  " + SAY["fewer"].format(side=side, against=against))
            print("VERDICT  " + SAY["holds" if all(got.values()) else "fails"].format(side=side, against=against, words=", ".join(words), some=", ".join(w for w, ok in got.items() if ok) or "nothing"))
        print("VERDICT  " + SAY["won" if won else "lost"])
    for side in (s for s, x in conf.SIDES.items() if x.get("plugin")):
        for against in (s for s, x in conf.SIDES.items() if not x.get("plugin")):
            got = rule.pair(tasks, against, side)
            if got["tasks"] > 1:
                (cost, cost_low, cost_high), (more, more_low, more_high) = got["until"], (100 * x for x in got["solved"])
                print("ALWAYS   " + SAY["beside"].format(side=side, against=against, cost=cost, cost_low=cost_low, cost_high=cost_high, bill=got["all"], more=more, more_low=more_low, more_high=more_high))
    one = lambda v: next(r for b in v for r in b.values())  # noqa: E731
    names = list(conf.SIDES)
    every = [(a, b) for i, a in enumerate(names) for b in names[i + 1:]]
    kinds = collections.defaultdict(dict)
    for t, v in tasks.items():
        kinds[len(one(v)["prompts"]) > 1, one(v)["class"]][t] = v
    for talk, title in ((False, "SINGLE REQUESTS"), (True, "CONVERSATIONS")):
        some = {t: v for t, v in tasks.items() if (len(one(v)["prompts"]) > 1) == talk}
        if some:
            table(title, some, every)
            if talk:
                by_prompt(some)
            for (is_talk, kind), v in sorted(kinds.items()):
                if is_talk == talk and len(v) < len(some):
                    table(f"kind {kind}", v, [(conf.BASE, b) for b in names if b != conf.BASE])
    if len({k for k, _ in kinds}) > 1:
        print("\nboth together, each task as one, as the rules count them")
        for a, b in every:
            got = rule.pair(tasks, a, b)
            if got["blocks"]:
                print(f"  {f'{b} against {a}':34} solved {100 * got['solved'][0]:+.1f} in 100 ({100 * got['solved'][1]:+.1f} to {100 * got['solved'][2]:+.1f}), until solved {times(got['until'])}")
    rows = [r for v in tasks.values() for b in v for r in b.values()]
    ran(rows)
    print("\nsolved prompts and dollars a run, by task" + "".join(f"{s:>18}" for s in names))
    for t, v in tasks.items():
        cell = lambda some: f"{sum(p['solved'] for r in some for p in r['prompts'])}/{sum(len(r['prompts']) for r in some)} ${sum(r['usd'] for r in some) / len(some):.2f}" if some else "-"  # noqa: E731
        print(f"  {t:39}" + "".join(f"{cell([b[s] for b in v if s in b]):>18}" for s in names))
    print()
    print(*("ALWAYS   " + SAY[k] for k in (("trial",) if conf.USE == "trial" else ()) + ("ranges", "runs", "tasks", "how")), sep="\n")
    aside = money.lines(step.ASIDE / "main.jsonl")
    print("\nset aside, by side: " + "; ".join(f"{s} {dict(collections.Counter(r['aside'] for r in aside if r['side'] == s)) or 0}" for s in names))
    odd = [f"{r['id'][:8]} ({r['task']}, {r['side']}, ${r['unseen']:.3f})" for r in rows if r["unseen"] > .05]
    late = [r for r in rows if crowded(r)]
    print("on an overloaded machine at the start or the end: " + (", ".join(f"{r['id'][:8]} ({r['task']}, {r['side']}, {r['load_start']} to {r['load_end']}, {sum(t['ended_by'] == 'time' for t in r['turns'])} sessions out of time)" for r in late) or "none"))
    print("on no transcript, more than 5 cents: " + (", ".join(odd) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
