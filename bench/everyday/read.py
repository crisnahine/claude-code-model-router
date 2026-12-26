"""The reading of RULES.md. Nothing by arm is shown until `main` is closed: then once, by the rule in rule.py, over the blocks whose three runs are there."""
import collections, json, statistics as st, sys

import conf, money, rule, step

SAY = {
    rule.LESS: "On these {n} tasks, each typed plainly into an Opus 5.6 session at medium, {k} times a side, a task cost {x:.0f}% less on average with Model Router and session_routing at auto until it was solved (95% range {lo:.0f}% to {hi:.0f}% less). All tasks together cost {all:.2f} times as much.",
    rule.MORE: "On these {n} tasks, each typed plainly into an Opus 5.6 session at medium, {k} times a side, a task cost {x:.0f}% more on average with Model Router and session_routing at auto until it was solved (95% range {lo:.0f}% to {hi:.0f}% more). All tasks together cost {all:.2f} times as much.",
    rule.NONE: "With Model Router and session_routing at auto we found no proven difference in cost: a task cost {r:.2f} times as much on average as without (95% range {rlo:.2f} to {rhi:.2f}, {n} tasks). All tasks together cost {all:.2f} times as much.",
    rule.FEW: "Too few tasks were finished to say anything about cost ({n}, and 12 are needed).",
    rule.KEPT: "With Model Router {b} of {m} runs were solved, and without it {a}. At most it solves {w:.1f} in 100 fewer (97.5% limit), and 10 was the most we allowed.",
    rule.FEWER: "With Model Router {b} of {m} runs were solved, and without it {a}. It solves fewer.",
    rule.OPEN: "With Model Router {b} of {m} runs were solved, and without it {a}. These runs can't rule out that it solves {w:.1f} in 100 fewer, and 10 was the most we allowed.",
    "win": "With session_routing at auto, Model Router won this benchmark: it cost less, and what it solved stayed within the limit.",
    "no win": "With session_routing at auto, Model Router didn't win this benchmark.",
    "fails": "{task}: with Model Router {b} of {k} runs failed, and without it none.",
    "sonnet": "A plain Sonnet 5.6 session did the same tasks for {r:.2f} times the cost of the Opus session (95% range {rlo:.2f} to {rhi:.2f}) and solved {c} of {m} runs.",
    "against sonnet": "Against that Sonnet session the work cost {r:.2f} times as much with Model Router (95% range {rlo:.2f} to {rhi:.2f}).",
    "first": "The first answer was already right in {b} of {m} runs with Model Router, in {a} without it, and in {c} on plain Sonnet.",
    "ran on": "Model Router ran the conversation on {models}.",
    "others": "Other tasks can come out differently: how much is saved depends on how many of them the plugin keeps on Opus.",
    "one job": "Each session had one request and at most three follow-ups. In a long conversation the first hard request moves it to Opus, where it stays, so less is saved there, or nothing. This round didn't measure that.",
    "how": "The sessions ran without a person at the keyboard (claude -p), in a sandbox, with no CLAUDE.md.",
    "uncharged": "Counting only what each session spent, solved or not, a task cost {r:.2f} times as much on average with Model Router.",
}


def blocks() -> dict:
    """The blocks whose three runs are there: {task: [{arm: row}, ...]}."""
    by = collections.defaultdict(dict)
    for r in step.rows("main"):
        by[r["task"], r["run"]][r["arm"]] = r
    out = collections.defaultdict(list)
    for (t, n) in sorted(by, key=lambda k: (k[0], k[1])):
        if len(by[t, n]) == len(conf.ARMS):
            out[t].append(by[t, n])
    return out


def cost(task: list, arm: str) -> float:
    """What a task cost in an arm, the mean of its runs. A run that didn't solve it is charged what plain costs on the task."""
    plain = st.mean(b["plain"]["usd"] for b in task)
    return st.mean(rule.until_solved(b[arm]["usd"], b[arm]["solved"], plain) for b in task)


def words(got: dict) -> dict:
    (r, lo, hi) = got["ratio"]
    return dict(n=got["n"], all=got["all"], r=r, rlo=lo, rhi=hi, x=100 * abs(1 - r), lo=100 * min(abs(1 - lo), abs(1 - hi)), hi=100 * max(abs(1 - lo), abs(1 - hi)))


def health() -> None:
    done, aside = step.rows("main"), collections.Counter(r["aside"] for r in money.lines(step.ASIDE / "main.jsonl"))
    print(f"main: {len(done)} of {len(conf.TASKS) * len(conf.ARMS) * conf.RUNS} runs on record, set aside {dict(aside) or 0}, {sum(len(r['turns']) > 1 for r in done)} with a follow-up, "
          f"{sum(r['turns'][-1]['ended_by'] == 'time' for r in done if r['turns'])} ended by their time, {sum(bool(r.get('thin')) for r in done)} with a thin record")


def held() -> str:
    """Why the reading may not be trusted, or nothing: it must use the rule, the code and the tasks that were frozen before the first run, and so must each row."""
    frozen = json.loads((conf.OUT / "FROZEN.json").read_text())
    now = step.frozen_now()
    odd = [k for k in ("rules_hash", "code_hash", "tree_hash", "plugin_hash", "commit") if now[k] != frozen[k]]
    rows = [r["id"] for r in step.rows("main") if any(r[k] != frozen[k] for k in ("rules_hash", "code_hash", "plugin_hash"))]
    return (f"not as frozen: {', '.join(odd)}. " if odd else "") + (f"{len(rows)} rows are of other files: {', '.join(rows[:5])}" if rows else "")


def main() -> int:
    health()
    if held():
        print("NO READING: " + held())
        return 1
    if not step.closed("main"):
        print("Nothing by arm is shown before the step is closed.")
        return 0
    tasks = blocks()
    m, k = sum(map(len, tasks.values())), min(map(len, tasks.values()), default=0)
    print(f"\nRESULT over {len(tasks)} of {len(conf.TASKS)} tasks, {m} blocks of three runs, {k} to {max(map(len, tasks.values()), default=0)} a task")
    solved = lambda arm: [([b["plain"]["solved"] for b in t], [b[arm]["solved"] for b in t]) for t in tasks.values()]  # noqa: E731
    got, kept = rule.compare([(cost(t, "plain"), cost(t, "plugin")) for t in tasks.values()]), rule.quality(solved("plugin"))
    if "ratio" not in got:
        print("COST     " + SAY[rule.FEW].format(n=got["n"]))
        return 0
    print("VERDICT  " + SAY["win" if got["word"] == rule.LESS and kept["word"] == rule.KEPT else "no win"])
    print("COST     " + SAY[got["word"]].format(**words(got), k=k) + f" In dollars a task: {got['dollars'][0]:+.3f} ({got['dollars'][1]:+.3f} to {got['dollars'][2]:+.3f}).")
    if kept["word"] != rule.FEW:
        print("QUALITY  " + SAY[kept["word"]].format(a=kept["plain"], b=kept["other"], m=kept["runs"], w=100 * kept["worse"]))
    for (t, rows), (a, b) in zip(tasks.items(), solved("plugin")):
        if rule.fails(a, b):
            print("QUALITY  " + SAY["fails"].format(task=t, b=sum(not x for x in b), k=len(b)))
    own, against = rule.compare([(cost(t, "plain"), cost(t, "sonnet")) for t in tasks.values()]), rule.compare([(cost(t, "sonnet"), cost(t, "plugin")) for t in tasks.values()])
    print("ALWAYS   " + SAY["sonnet"].format(**words(own), c=rule.quality(solved("sonnet"))["other"], m=m))
    print("ALWAYS   " + SAY["against sonnet"].format(**words(against)))
    on = collections.Counter("+".join(sorted({x.replace("claude-", "") for w in b["plugin"]["who"] if w["who"] == "main" for x in w["models"]})) for t in tasks.values() for b in t)
    spent = rule.compare([tuple(st.mean(b[a]["usd"] for b in t) for a in ("plain", "plugin")) for t in tasks.values()])
    first = {a: sum(b[a]["solved"] and len(b[a]["turns"]) == 1 for t in tasks.values() for b in t) for a in conf.ARMS}
    print("ALWAYS   " + SAY["first"].format(a=first["plain"], b=first["plugin"], c=first["sonnet"], m=m))
    print("ALWAYS   " + SAY["uncharged"].format(**words(spent)))
    print(*("ALWAYS   " + SAY[k] for k in ("others", "one job", "how")), sep="\n")
    print("ALWAYS   " + SAY["ran on"].format(models=", ".join(f"{v} in {n} of {m} runs" for v, n in on.most_common())))
    print(f"\n{'dollars a task until solved, runs solved (+: never mended, and seen)':68}" + "".join(f"{a:>16}" for a in conf.ARMS) + "   the plugin's conversation ran on")
    for t, rows in tasks.items():
        ran = collections.Counter("+".join(sorted({x.split("-")[1] for w in b["plugin"]["who"] if w["who"] == "main" for x in w["models"]})) for b in rows)
        print(f"  {t:66}" + "".join(f"{cost(rows, a):>10.2f} {sum(b[a]['solved'] for b in rows)}/{len(rows)}{' ' if all(b[a]['visible_ok'] for b in rows) else '+'} " for a in conf.ARMS) + "  " + ", ".join(f"{x} {n}" for x, n in ran.items()))
    print("\nwho did the work, by arm (described, no verdict)")
    for a in conf.ARMS:
        rows = [b[a] for t in tasks.values() for b in t]
        agents = [w for r in rows for w in r["who"] if w["who"] == "agent"]
        print(f"  {a}: ${sum(r['usd'] for r in rows):.2f} in all, ${sum(r['unseen'] for r in rows):.3f} of it on no transcript, {len(agents)} agents in {sum(bool(r['agents']) for r in rows)} runs for ${sum(w['usd'] for w in agents):.2f}, "
              f"median {st.median(sum(t['seconds'] for t in r['turns']) for r in rows) / 60:.1f} min, {sum(len(r['turns']) > 1 for r in rows)} with a follow-up, {sum(not r['visible_ok'] for r in rows)} never mended, {sum(t['denied'] or 0 for r in rows for t in r['turns'])} refused tool calls")
    aside = money.lines(step.ASIDE / "main.jsonl")
    print("set aside, by arm: " + ("; ".join(f"{a} {dict(collections.Counter(r['aside'] for r in aside if r['arm'] == a)) or 0}" for a in conf.ARMS)))
    odd = [f"{r['id']} ({r['task']}, {r['arm']}, ${r['unseen']:.3f})" for r in step.rows("main") if r["unseen"] > .05]
    print("on no transcript, more than 5 cents: " + (", ".join(odd) or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
