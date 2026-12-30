#!/usr/bin/env python3
"""Step 1 of README.md: has Sonnet name the effort of prompts whose results are known, by the question that the plugin asks, and prints what it named.

    python3 bench/effort/ask.py --out answers.jsonl      asks each prompt three times. Takes the login from CLAUDE_CODE_OAUTH_TOKEN and costs about a dollar
    python3 bench/effort/ask.py --read answers.jsonl     prints the tables again, for nothing
    python3 bench/effort/ask.py --stand-in --out x.jsonl the real Claude Code against an endpoint on this machine, whose answers mean nothing

11 of the tasks and Claude's answers in the conversations aren't in this repository. `--records` names the folder that has them: without it those prompts are left out.
The same command goes on where it stopped."""
from __future__ import annotations

import argparse
import collections
import contextlib
import csv
import hashlib
import json
import math
import os
import re
import statistics
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from headless import run_limited, throwaway  # noqa: E402
from local_session import LocalEndpoint, events, says, serving  # noqa: E402

RUNS, AT_ONCE, EACH = 3, 2, 6  # times each prompt is asked, sessions side by side, and lists of prompts that one session asks at the same time
LEVELS = ("medium", "high", "xhigh")
FRAME = "This one is in the folder {folder}/, which is a repository of its own: every path and command below starts there, and the repository root is {folder}/.\n\n{brief}"
RECORDS = Path.home() / ".config/model-router-bench/results"
TOKEN = "CLAUDE_CODE_OAUTH_TOKEN"


def table(name: str) -> list:
    with open(ROOT / "bench/settings" / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def briefs(records: Path) -> dict:
    """What each task asks for."""
    places = [*ROOT.glob("bench/*/tasks/*/task.json"), *ROOT.glob("bench/tasks/*/task.json"), *records.glob("2026-12-30-*/tree/bench/tasks/*/task.json")]
    return {path.parent.name: json.loads(path.read_text(encoding="utf-8"))["brief"] for path in places}


def lists_of(records: Path) -> list:
    """The prompts to ask, in lists of those that follow one another: a task alone, or a conversation with the answers that Opus gave at `xhigh`."""
    said, out, lacks = briefs(records), [], set()
    parts = {(row["part"], row["task"]) for row in table("runs.csv") if row["part"] in ("tasks", "quality")}
    for task in sorted({task for _, task in parts}):
        if task in said:
            out.append([{"id": task, "prompt": said[task], "before": ""}])
        else:
            lacks.add(task)
    rows = records / "2026-12-30-days/rows/main.jsonl"
    for row in map(json.loads, rows.read_text(encoding="utf-8").splitlines() if rows.is_file() else []):
        if row["arm"] == "today" and not row["aside"]:
            befores = ["", *(prompt["reply"] for prompt in row["prompts"])]
            out.append([{"id": f"{row['task']}/{at + 1}/{prompt['task']}", "prompt": FRAME.format(folder=f"project-{at + 1}", brief=said[prompt["task"]]), "before": befores[at]}
                        for at, prompt in enumerate(row["prompts"])])
    if lacks or not rows.is_file():
        print(f"left out, since {records} doesn't have them: {', '.join(sorted(lacks)) or 'no task'}{'' if rows.is_file() else ', and the conversations'}")
    return [[{**one, "run": run} for one in prompts] for run in range(RUNS) for prompts in out]


class StandIn(LocalEndpoint):
    """Names a level by chance, the same at each start, and now and then none."""

    def do_POST(self) -> None:
        with contextlib.suppress(OSError):  # a request of Claude Code's own that it gave up as it ended
            self.answers()

    def answers(self) -> None:
        body = self.body()
        number = self.noted("any", body)
        by = int(hashlib.sha256(json.dumps(body["messages"]).encode()).hexdigest(), 16) + (number % 9 == 0)
        block = says(("medium", "Medium.", "high", "medium", "xhigh", "medium or high", "medium", "high")[by % 8])
        if body.get("stream"):
            return self.send(events(body["model"], block, number))
        self.send(json.dumps({"id": "msg_1", "type": "message", "role": "assistant", "model": body["model"], "content": [block], "stop_reason": "end_turn", "stop_sequence": None,
                              "usage": {"input_tokens": 2000, "output_tokens": 4}}).encode(), "application/json")


def session(claude: str, lists: list, given: dict) -> list:
    """The answers for these prompts, by one session of Claude Code that sends nothing else."""
    mod = subprocess.run(["node", "--experimental-strip-types", "--no-warnings", str(HERE / "question.ts")], input=json.dumps(lists), capture_output=True, text=True, encoding="utf-8")
    if mod.returncode:
        raise SystemExit(mod.stderr[-2000:])
    with throwaway(given) as (home, work, env):
        plugin = Path(home, "asks")
        for name, text in ((".claude-plugin/plugin.json", '{"name": "asks"}'), ("hooks/hooks.json", '{"modules": ["./mod.js"]}'), ("hooks/mod.js", mod.stdout)):
            path = plugin / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
        done, late = run_limited([claude, "-p", "ask", "--model", "opus", "--output-format", "json", "--plugin-dir", str(plugin)], 300, cwd=work, env=env)
    try:
        told = json.loads(done.stdout)
        answers = json.loads(told["result"])
    except (ValueError, KeyError, TypeError):
        # The login must not show, whatever the program printed.
        why = (done.stdout + done.stderr).replace(given.get(TOKEN) or "\0", "[the login]")
        raise SystemExit(f"a session {'ran past its time' if late else 'gave no answers'}: {why[-600:]}")
    share = (told.get("total_cost_usd") or 0) / len(answers)
    return [{**one, "usd": share} for one in answers]


def ask(args: argparse.Namespace, given: dict) -> None:
    out = Path(args.out)
    rows = [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()] if out.is_file() else []
    has = {(row["id"], row["run"]) for row in rows if row["why"] != "api-error"}  # such as a usage limit, which says nothing of the question
    left = [one for one in lists_of(Path(args.records)) if any((job["id"], job["run"]) not in has for job in one)]
    again = {(job["id"], job["run"]) for one in left for job in one}
    out.write_text("".join(json.dumps(row) + "\n" for row in rows if (row["id"], row["run"]) not in again), encoding="utf-8")
    print(f"{sum(map(len, left))} questions to ask", flush=True)
    packs = [left[at:at + EACH] for at in range(0, len(left), EACH)]
    with ThreadPoolExecutor(AT_ONCE) as pool, open(out, "a", encoding="utf-8") as f:
        for answers in pool.map(lambda pack: session(args.claude, pack, given), packs):
            f.write("".join(json.dumps(one) + "\n" for one in answers))
            f.flush()


def share(some: int, of: int) -> str:
    return f"{some} of {of} ({100 * some / of:.0f}%)" if of else "none"


def mean_ratio(pairs: list) -> float:
    return math.exp(statistics.mean(math.log(a / b) for a, b in pairs))


def read(rows: list) -> str:
    """The tables, and whether the bars of README.md hold."""
    runs, by = table("runs.csv"), collections.defaultdict(list)
    for row in rows:
        by[row["id"]].append(row["level"])
    ran = lambda part: {row["task"] for row in runs if row["part"] == part}  # noqa: E731
    parts = {"48 mixed tasks": [one for one in by if one in ran("tasks")], "14 tasks on quality": [one for one in by if one in ran("quality")], "Conversations": [one for one in by if "/" in one]}
    out = ["| Prompts | medium | high | xhigh | no level | the same each time |", "| :- | -: | -: | -: | -: | -: |"]
    for name, ids in parts.items():
        named = [level for one in ids for level in by[one]]
        out.append(f"| {name}: {len(ids)} | " + " | ".join(share(named.count(level), len(named)) for level in (*LEVELS, None)) + f" | {share(sum(len({*by[one]}) == 1 for one in ids), len(ids))} |")
    took = sorted(row["ms"] for row in rows)
    out += ["", f"An answer took {statistics.median(took) / 1000:.1f} s in the middle, and {took[int(.95 * (len(took) - 1))] / 1000:.1f} s for 95 in 100. All {len(rows)} cost ${sum(row['usd'] for row in rows):.2f}."]
    out += [f"No level: {dict(collections.Counter(row['why'] or repr(row['text']) for row in rows if row['level'] is None)) or 'never'}", "", "**Prompts that got two levels or more**", ""]
    out += [f"- `{one}`: {', '.join(map(str, levels))}" for one, levels in sorted(by.items()) if len({*levels}) > 1] or ["- none"]
    out += ["", "**Where a run at one level failed** by the task's check, and in brackets by either fair reading of its page", "", "| Task | Opus at medium | Opus at xhigh | Named now |", "| :- | -: | -: | :- |"]
    results = collections.defaultdict(list)
    for row in runs:
        if row["part"] in ("tasks", "quality") and not row["aside"] and row["ran_on"] in ("opus-medium", "opus-xhigh"):
            results[row["task"], row["ran_on"]].append((row["solved"] == "1", row["solved_either"] == "1"))
    for one in sorted(by):
        at = [results.get((one, on), []) for on in ("opus-medium", "opus-xhigh")]
        if any(not check for some in at for check, _ in some):
            out.append(f"| `{one}` | " + " | ".join(f"{sum(check for check, _ in some)} of {len(some)} ({sum(either for _, either in some)})" if some else "-" for some in at) + f" | {', '.join(map(str, by[one]))} |")
    # What the 48 tasks would cost, by the runs on record. Nothing ran at high, so it counts once as medium and once as xhigh.
    usd = {(row["task"], row["arm"]): float(row["usd"]) for row in runs if row["part"] == "tasks" and not row["aside"]}
    costs = []
    for high in ("plain-medium", "today"):
        price = {"medium": "plain-medium", "high": high, "xhigh": "today", None: "today"}
        costs.append([(statistics.mean(usd[one, price[level]] for level in by[one]) + .0025, one) for one in parts["48 mixed tasks"]])
    if costs[0]:
        out += ["", "**What a task of the 48 would cost,** from the lowest a prompt at `high` can cost to the highest:", ""]
        for name, arm in (("a session at `xhigh`", "today"), ("a session at `medium`", "plain-medium"), ("two levels", "effort")):
            low, top = (mean_ratio([(cost, usd[one, arm]) for cost, one in some]) for some in costs)
            out.append(f"- against {name}: {low:.2f} to {top:.2f} times")
    named = [level for one in parts["48 mixed tasks"] for level in by[one]]
    every = [level for levels in by.values() for level in levels]
    apart = [one for one, levels in by.items() if {"medium", "xhigh"} <= {*levels}]
    bars = {"at least 98 in 100 answers name a level": every.count(None) <= .02 * len(every), "at least 65 in 100 of the 48 tasks get medium": named.count("medium") >= .65 * len(named),
            "at most 15 in 100 of them get xhigh": named.count("xhigh") <= .15 * len(named), "at least 85 in 100 prompts get the same level each time": sum(len({*levels}) == 1 for levels in by.values()) >= .85 * len(by),
            "no prompt gets both medium and xhigh": not apart, "the 48 tasks cost no more than with two levels, even if high costs what xhigh does": bool(costs[1]) and top <= 1}
    out += ["", "**The bars**", "", *(f"- {'holds' if holds else 'DOES NOT HOLD'}: {bar}" for bar, holds in bars.items())]
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", help="the file that takes each answer as a line")
    parser.add_argument("--read", metavar="FILE", help="only print the tables of these answers")
    parser.add_argument("--records", default=str(RECORDS), help="the folder with the records of the last round")
    parser.add_argument("--claude", default="claude", help="the Claude Code to run")
    parser.add_argument("--stand-in", action="store_true", help="ask an endpoint on this machine in place of Sonnet")
    args = parser.parse_args()
    if args.read:
        print(read([json.loads(line) for line in Path(args.read).read_text(encoding="utf-8").splitlines()]))
        return 0
    if not args.out:
        parser.error("name a file with --out")
    if args.stand_in:
        with serving(StandIn) as given:
            ask(args, given)
    elif os.environ.get(TOKEN):
        ask(args, {TOKEN: os.environ[TOKEN]})
    else:
        parser.error(f"{TOKEN} isn't set")
    print(read([json.loads(line) for line in Path(args.out).read_text(encoding="utf-8").splitlines()]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
