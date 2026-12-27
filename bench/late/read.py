"""The reading of RULES.md. Nothing by model is shown until all runs of `main` are in: then once, by the rule in rule.py."""
import collections, json, statistics as st, sys

import bases, conf, money, rule, step

LIMIT = "The sorting needs a size limit: above it, a conversation goes to Opus."
SAY = {
    rule.PASS: "PASS: late in a conversation of about {k} tokens, Sonnet 5.6 solved {n} of {n} ordinary prompts at the first answer. That rules out a failure rate above {w:.1f}% (95%, one-sided).",
    rule.ONE: "ONE MISS: Sonnet 5.6 solved {s} of {n}. The rule asks for {n} more Sonnet runs, and none of them may fail: run.sh more",
    rule.AFTER: "PASS AFTER ONE MISS: Sonnet 5.6 solved {s} of {n}, and then all {n} of {n} more. {t} of {m} in all rules out a failure rate above {w:.1f}% (95%, one-sided).",
    rule.FAIL: "FAIL: Sonnet 5.6 missed {x} of {n} prompts that Opus 5.6 solved on the same base. " + LIMIT,
    rule.FAILMORE: "FAIL: Sonnet 5.6 missed one of {n} prompts, and then {a} of {n} more. " + LIMIT,
    rule.NONE: "NO RESULT: Opus 5.6 missed every pair, so nothing is left to compare.",
    "out": "OUT: {task} on base {base}. Opus 5.6 missed it, so it counts on neither side.",
    "always": "Solved means the task's own check passes; it doesn't measure how good the code reads.",
}


def held() -> str:
    """Why the reading may not be trusted, or nothing: the rule, the code and the tasks must be the frozen ones, in each row too, and every copy must have had the same base."""
    frozen, now = json.loads((conf.OUT / "FROZEN.json").read_text()), step.frozen_now()
    odd = [k for k in ("rules_hash", "code_hash", "tree_hash", "commit") if now[k] != frozen[k]]
    all_ = step.rows("main") + step.rows("more")
    other = [r["id"] for r in all_ if any(r[k] != frozen[k] for k in ("rules_hash", "code_hash", "tree_hash"))]
    mixed = [b for b in conf.BASES if {r["base_hash"] for r in all_ if r["base"] == b} - {bases.state(b)["hash"]}]
    return ((f"not as frozen: {', '.join(odd)}. " if odd else "") + (f"{len(other)} rows are of other files: {', '.join(other[:5])}. " if other else "")
            + (f"not every copy had the same base {' or '.join(mixed)}." if mixed else ""))


def table(rows: list) -> None:
    for r in sorted(rows, key=lambda r: (r["task"], r["base"], r["model"])):
        said = "" if r["solved"] else f"  {r['grade']['reason']}" + ("" if r["ended_well"] else f" (the session was ended: {r['ended_by'] or r['subtype']})")
        away = f"  changed outside its folder: {', '.join(r['outside'][:3])}" if r["outside"] else ""
        cost = " + ".join(f"${v:.2f} {k.replace('claude-', '')}" for k, v in r["by_model"].items())
        print(f"  {r['task']:31} {r['base']}  {r['model']:6}  {'solved' if r['solved'] else 'MISSED'}  {r['tokens_at_start']:>7,} tokens at the start, {r['cached_at_start']:>7,} from the cache"
              f"  {cost}  {r['seconds']:>5} s{'  compacted' if r['compacted'] else ''}{said}{away}")


def main() -> int:
    rows, of = step.rows("main"), len(conf.LATE) * len(conf.MODELS) * len(conf.BASES)
    aside = collections.Counter(r["aside"] for s in conf.CEILING for r in money.lines(step.ASIDE / f"{s}.jsonl"))
    for b in conf.BASES:
        had = bases.state(b)["prompts"]
        print(f"base {b}: " + (", ".join(f"{p['task']} ({p['size']:,} tokens after it)" for p in had) or "not made yet"))
    print(f"main: {len(rows)} of {of} runs on record; set aside {dict(aside) or 0}")
    if (conf.OUT / "FROZEN.json").is_file() and held():
        print("NO READING: " + held())
        return 1
    if len(rows) < of or not step.whole("main"):
        print(f"Nothing by model is shown before all {of} are in.")
        return 0
    more = step.rows("more")
    asked = step.verdict()["word"] == rule.ONE
    done = asked and step.whole("more")
    got = step.verdict(done)
    n, s, x, a = got["n"], got["solved"], len(got["missed"]), len(got["again"])
    m, missed = (2 * n, 1 + a) if done else (n, x)
    size = round(st.mean(r["tokens_at_start"] for r in rows) / 1000)
    print("\n" + SAY[got["word"]].format(k=f"{size}K", n=n, s=s, x=x, a=a, m=m, t=m - missed, w=100 * rule.most(missed, m) if m else 0))
    if asked and more and not done:
        print(f"more: {len(more)} of {n} runs are in. Nothing about them is shown before all are.")
    for t, b in got["missed"]:
        print(f"MISSED: {t} on base {b}")
    for t in sorted({t for t, _ in got["missed"] if sum(t == u for u, _ in got["missed"]) > 1}):
        print(f"MISSED ON BOTH BASES: {t}")
    for t, b in got["again"]:
        print(f"MISSED IN MORE: {t} on base {b}")
    for t, b in got["out"]:
        print(SAY["out"].format(task=t, base=b))
    print(SAY["always"])
    print("\nevery run")
    table(rows + (more if done else []))
    print("\nby model (described, no verdict)")
    for model in conf.MODELS:
        mine = [r for r in rows if r["model"] == model]
        print(f"  {model}: {sum(r['solved'] for r in mine)} of {len(mine)} solved, ${sum(r['usd'] for r in mine):.2f}, median {st.median(r['seconds'] for r in mine)} s, "
              f"{sum(r['compacted'] for r in mine)} compacted, {sum(bool(r['outside']) for r in mine)} changed something outside the folder")
    print(f"  the bases: ${sum(r['usd'] for r in step.rows('bases')):.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
