"""The result of the late-prompt test from the published rows, by the rule in rule.py. No paid call.
recount.py                 counts runs.jsonl and prints the result, each task and the costs
recount.py --grade [TASK]  also rebuilds what each run left from replies.jsonl and runs the task's own check on it again, for all ten tasks or those named"""
import collections, hashlib, json, shutil, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import rule  # noqa: E402


def lines(name: str) -> list:
    return [json.loads(x) for x in (HERE / name).read_text(encoding="utf-8").split("\n") if x]


def count(rows: list) -> bool:
    frozen, late, made = json.loads((HERE / "FROZEN.json").read_text()), [r for r in rows if r["model"] != "base"], [r for r in rows if r["model"] == "base"]
    same = hashlib.sha256(b"RULES.md\0" + (HERE / "RULES.md").read_bytes() + b"\0").hexdigest()[:16] == frozen["rules_hash"]
    odd = [r for r in rows if r["aside"] or any(r[k] != frozen[k] for k in ("rules_hash", "code_hash", "tree_hash"))]
    main = collections.defaultdict(dict)
    for r in late:
        main[r["task"], r["base"]][r["model"]] = r["solved"]
    whole = len(late) == 40 and len(main) == 20 and all(len(v) == 2 for v in main.values())
    print(f"{len(late)} late runs, {len(main)} pairs, {len(made)} prompts that made the two conversations; {len(odd)} set aside or of other files; RULES.md is {'the frozen one' if same else 'NOT the frozen one'}")
    if not (same and whole and not odd):
        return False
    got = rule.judge(main)
    print(f"{got['word'].upper()}: Sonnet 5.6 solved {got['solved']} of {got['n']}, {len(got['out'])} pairs out. That rules out a failure rate above {100 * rule.most(len(got['missed']), got['n']):.1f}% (95%, one-sided)")
    for task in sorted({t for t, _ in main}):
        said = [f"{m} {sum(r['solved'] for r in mine)} of {len(mine)}, ${sum(r['usd'] for r in mine):.2f}" for m in ("sonnet", "opus") for mine in [[r for r in late if (r["task"], r["model"]) == (task, m)]]]
        print(f"  {task:31} " + "   ".join(said))
    for m in ("sonnet", "opus"):
        mine = [r for r in late if r["model"] == m]
        cold = [r for r in mine if r["cached_at_start"] < r["base_tokens"] / 2]
        print(f"{m}: {sum(r['solved'] for r in mine)} of {len(mine)} solved, ${sum(r['usd'] for r in mine):.2f}, answered by {', '.join(sorted({k for r in mine for k in r['by_model']}))}; "
              f"{len(cold)} of these runs found no saved cache and wrote the conversation to it" + (f", ${sum(r['usd'] for r in cold):.2f} for both the writing and the work" if cold else ""))
    for b in "ab":
        size = [r["tokens_at_start"] for r in late if r["base"] == b]
        print(f"conversation {b}: {min(size):,} to {max(size):,} tokens at the start of the late prompt")
    print(f"all: {sum(r['tokens_at_start'] for r in late) / len(late):,.0f} tokens at the start on average, ${sum(r['usd'] for r in rows):.2f} spent, ${sum(r['usd'] for r in made):.2f} of it on making the conversations")
    return True


def grade(rows: list, only: list) -> bool:
    """bench/run.py runs each check in the system's sandbox, as it did in the test."""
    import run
    run.RUNS, good = Path(tempfile.mkdtemp(prefix="late-", dir="/tmp")).resolve(), True
    was = {(r["task"], r["base"], r["model"]): r["grade"] for r in rows}
    try:
        for left in sorted(lines("replies.jsonl"), key=lambda x: (x["task"], x["base"], x["model"])):
            if only and left["task"] not in only:
                continue
            task = next(p for p in (HERE / "tasks" / left["task"], HERE.parent / "tasks" / left["task"]) if p.is_dir())
            work, answer = run.RUNS / "work", run.RUNS / "answer.txt"
            shutil.rmtree(work, ignore_errors=True)
            shutil.copytree(task / "repo", work)
            answer.write_text(left["reply"], encoding="utf-8")
            for gone in left["removed"]:
                (work / gone).unlink()
            for name, text in left["files"].items():
                (work / name).parent.mkdir(parents=True, exist_ok=True)
                (work / name).write_bytes(text.encode())
            now, then = run.grade(task / "check.py", work, answer, 900), was[left["task"], left["base"], left["model"]]
            good = good and now.verdict == then["verdict"]
            print(f"  {left['task']:31} {left['base']}  {left['model']:6}  {now.verdict}, as recorded" if now.verdict == then["verdict"] else f"  {left['task']} {left['base']} {left['model']}: {now.verdict} ({now.reason}), RECORDED {then['verdict']}",
                  "" if now.check_hash == then["check_hash"] else "(the check has changed since)", flush=True)
    finally:
        shutil.rmtree(run.RUNS, ignore_errors=True)
    return good


if __name__ == "__main__":
    all_ = lines("runs.jsonl")
    ok = count(all_)
    if "--grade" in sys.argv:
        ok = grade(all_, [a for a in sys.argv[1:] if a != "--grade"]) and ok
    sys.exit(not ok)
