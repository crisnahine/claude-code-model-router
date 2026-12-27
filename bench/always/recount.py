"""recount.py prints the reading of this round again, from runs.csv, with the round's own rule (rule.py) and reading (read.py). Below it it prints what the lower part of
docs/BENCHMARK_OPUS_5.6.md works out from the same runs, in the page's words. No paid call, and Python's standard library alone.
tools/headline.py takes the rule from here, under the names that the rule of bench/everyday has."""
import collections, contextlib, csv, io, math, os, statistics, sys, types
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPUS, ROUTER, SONNET = SIDES = ("opus-medium", "router", "sonnet-medium")


def lines() -> list:
    with open(HERE / "runs.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def counted(text: str) -> dict:
    """`claude-sonnet-5-6 at medium 8; claude-opus-5-6 at medium 2` as numbers by name."""
    return {name: int(n) for name, n in (one.rsplit(" ", 1) for one in text.split("; ") if one)}


def run(r: dict) -> dict:
    """One line of runs.csv in the shape that read.py takes. What a run said and wrote isn't in the file, and nothing here needs it."""
    late, turns = int(r["timed_out"] or 0), int(r["answers"] or 0)
    asked = [[who, *name.split(" at "), 0, 0] for who, cell in (("main", r["requests"]), ("agent", r["agent_requests"])) for name, n in counted(cell).items() for _ in range(n)]
    own = {}
    for one in filter(None, r["own"].split(" | ")):  # `sorting: 4 sent, 4 answered, words sonnet 4, models claude-sonnet-5-6 4`
        sort, rest = one.split(": ")
        sent, answered, words, models = rest.split(", ")
        own[sort] = {"n": int(sent.split()[0]), "answered": int(answered.split()[0]), "words": counted(words[len("words "):].replace(" + ", "; ")), "models": counted(models[len("models "):].replace(" + ", "; "))}
    load = {k: [float(x) for x in r[k].split("/")] if r[k] else None for k in ("load_start", "load_end")}
    return {"id": f"{r['task']}~{r['side']}~{r['run']}", "task": r["task"], "class": r["kind"], "side": r["side"], "run": int(r["run"] or 0), "aside": r["aside"] or None, "usd": float(r["usd"]), "unseen": float(r["usd_unseen"] or 0),
            "share": int(r["solved"] or 0), "solved": r["solved"] == "1", "seconds": int(r["seconds"] or 0), "agents": int(r["agents"] or 0), "thin": r["thin"] == "1", "own": own, **load,
            "turns": [{"ended_by": "time" if i < late else None, "requests": asked if not i else []} for i in range(turns)],
            "prompts": [{"n": 1, "solved": r["solved"] == "1", "failure": r["failure"] or None, "usd": float(r["usd_prompt"] or 0), "answers": turns, "pause": 0, "cached_at_start": int(r["cached"] or 0)}]}


def files():
    """conf.py, rule.py and read.py of this folder. Other rounds have files of these names, and conf.py clears the environment for its runs, so both are put back as they were."""
    names, env, runs = ("conf", "rule", "read", "step", "money"), dict(os.environ), [run(r) for r in lines()]
    done, kept = [r for r in runs if not r["aside"]], {name: sys.modules.pop(name) for name in names if name in sys.modules}

    def blocks(step, rounds):
        out = {t["name"]: [{} for _ in range(rounds)] for t in conf.TASKS}
        for r in done:
            out[r["task"]][r["run"]][r["side"]] = r
        return out
    # read.py takes the runs from the round's folder, through two files that hold the money and the steps. Here they come from runs.csv.
    sys.modules["step"] = types.SimpleNamespace(rows=lambda step: done, closed=lambda step: True, blocks=blocks, ASIDE=HERE, overloaded=lambda got: got[0] > conf.OVER * got[1],
                                                groups=lambda: range(len(conf.TASKS) * len(conf.SIDES) * conf.NUMBERS["rounds"]))
    sys.modules["money"] = types.SimpleNamespace(lines=lambda path: [r for r in runs if r["aside"]])
    sys.path.insert(0, str(HERE))
    lacking = not hasattr(os, "getuid")
    if lacking:  # Windows: conf.py names a folder for the runs by the user's number, and nothing here uses it
        os.getuid = lambda: 0
    try:
        import conf
        import read
        import rule
    finally:
        if lacking:
            del os.getuid
        sys.path.remove(str(HERE))
        for name in names:
            sys.modules.pop(name, None)
        sys.modules.update(kept)
        os.environ.clear()
        os.environ.update(env)
    read.held = lambda: ""  # it compares files of the machine that the round ran on
    return conf, rule, read


conf, rule, read = files()
LESS, NONE, KEPT, FEWER, OPEN = "costs less", "no proven difference", "kept", "solves fewer", "not shown"
LEAST, WORST, most, limits = conf.NUMBERS["least_tasks"], conf.NUMBERS["margin"] / 100, rule.most, rule.limits


def until_solved(usd: float, solved: bool, plain: float) -> float:
    return usd + (0 if solved else plain)


def paid(pairs: list) -> dict:
    return {"until": rule.ratio(pairs), "dollars": rule.limits([b - a for a, b in pairs])}


def _word(pairs: list) -> str:
    return LESS if rule.cheaper(paid(pairs)) else NONE


def compare(pairs: list) -> dict:
    """`pairs` has (one side, another) for each task, each the mean of its runs: the ratio, the difference and the word of the rule, which has to hold with each single task left out."""
    holds = len(pairs) >= LEAST and all(_word(some) == LESS for some in (pairs, *(pairs[:i] + pairs[i + 1:] for i in range(len(pairs)))))
    got = paid(pairs)
    return {"n": len(pairs), "ratio": got["until"], "dollars": got["dollars"], "all": sum(b for _, b in pairs) / sum(a for a, _ in pairs), "word": LESS if holds else NONE}


def difference(tasks: list) -> tuple:
    return rule.difference([([int(x) for x in a], [int(x) for x in b]) for a, b in tasks])


def quality(tasks: list) -> dict:
    """`tasks` has (one side, another) for each task, each a list of solved or not. `worse` is the most that the second may solve less often."""
    mean, low, high = difference(tasks)
    return {"mean": mean, "worse": -low, "high": high, "word": OPEN if len(tasks) < LEAST else FEWER if high < 0 else KEPT if low >= -WORST else OPEN}


def reading() -> str:
    with contextlib.redirect_stdout(io.StringIO()) as out:
        read.main()
    return out.getvalue()


def joined(some: list) -> str:
    return some[0] if len(some) == 1 else f"{', '.join(some[:-1])} and {some[-1]}" if some else "none"


def beside() -> list:
    """What the lower part of the page says beside the rule's own words. All of it was worked out after the result was known, so it proves nothing by itself."""
    mean, by, rows = statistics.mean, {}, [{**r, "usd": float(r["usd"]), "seconds": float(r["seconds"] or 0), "solved": r["solved"] == "1"} for r in lines()]
    done, aside = [r for r in rows if not r["aside"]], [r for r in rows if r["aside"]]
    for r in done:
        by.setdefault(r["task"], {}).setdefault(r["run"], {})[r["side"]] = r
    by = {t: blocks for t in by if (blocks := [b for b in by[t].values() if len(b) == len(SIDES)])}  # the rule leaves out a block that lacks a run
    usd = {t: {s: mean(until_solved(b[s]["usd"], b[s]["solved"], mean(x[OPUS]["usd"] for x in by[t])) for b in by[t]) for s in SIDES} for t in by}
    every, name = [b for t in by for b in by[t]], {OPUS: "on Opus 5.6 alone", ROUTER: "with Model Router", SONNET: "on plain Sonnet 5.6"}
    less, times = lambda ratio: f"{abs(100 * (1 - ratio)):.0f}% {'less' if ratio < 1 else 'more'}", lambda v: "{:.2f} times as {{}} (95% range {:.2f} to {:.2f})".format(*v)
    dollars, n = lambda x: f"{'-' if x < 0 else ''}${abs(x):.3f}", len(every)
    ratio, spent = {t: usd[t][ROUTER] / usd[t][OPUS] for t in by}, rule.ratio([tuple(mean(b[s]["usd"] for b in by[t]) for s in (OPUS, ROUTER)) for t in by])
    left = {t: sum("opus" not in b[ROUTER]["ran_on"] for b in by[t]) for t in by}
    parts = (("that left Opus every time", [t for t in by if left[t] == len(by[t])]), ("that stayed on Opus every time", [t for t in by if not left[t]]), ("that did both", [t for t in by if 0 < left[t] < len(by[t])]))
    seconds = {s: rule.ratio([tuple(mean(b[x]["seconds"] for b in by[t]) for x in (OPUS, s)) for t in by]) for s in (ROUTER, SONNET)}
    tally = lambda of: joined([f"{sum(of(b[s]) for b in every)} {name[s]}" for s in SIDES]) if any(of(r) for b in every for r in b.values()) else "none"  # noqa: E731
    missed = {t: {s: sum(not b[s]["solved"] for b in by[t]) for s in SIDES} for t in by}
    hard, never = sorted((t for t in by if sum(missed[t].values())), key=lambda t: (-sum(missed[t].values()), t)), [t for t in by if not left[t]]
    ends = {s: rule.span([int(b[s]["solved"]) for b in every]) for s in SIDES}
    apart = {s: compare([(usd[t][OPUS], usd[t][s]) for t in by])["dollars"] for s in (ROUTER, SONNET)}
    crowded = sum(any(r[k] and float(r[k].split("/")[0]) > conf.OVER * float(r[k].split("/")[1]) for k in ("load_start", "load_end")) for r in done)
    sent = [b for b in every if b[ROUTER]["own"]]
    silent = [b for b in sent if " 0 answered" in b[ROUTER]["own"]]
    broke = [r for r in aside if r["aside"] == "broken_check" and r["task"] == "uplink-seconds-overdrawn"]
    lost = [r for r in aside if r["reserved"]]
    held = f"${sum(r['usd'] for r in lost):,.2f}"
    why, planned = collections.Counter("the reset of the Mac" if r["reserved"] else WHY.get(r["aside"], r["aside"]) for r in aside), len(conf.TASKS) * len(SIDES) * conf.NUMBERS["rounds"]
    return [
        f"The {len(rows)} runs cost ${sum(r['usd'] for r in rows):,.2f} at list price",
        f"{len(aside)} of them {'was' if len(aside) == 1 else 'were'} set aside and ran again, for ${sum(r['usd'] for r in aside):,.2f}: " + joined([f"{k} for {w}" for w, k in sorted(why.items(), key=lambda x: (-x[1], x[0]))]) if aside else "None of them was set aside",
        *(["The runs set aside: " + joined([f"{sum(r['side'] == s for r in aside)} {name[s]}" for s in SIDES])] if aside else []),
        *([f"Both sums hold the {held} that was reserved for the runs cut off by the reset, which is an upper bound", f"{len(lost)} runs were cut off then, and {held} had been reserved for them"] if lost else []),
        *(["Runs of `uplink-seconds-overdrawn` whose check broke: " + joined([f"{k} {name[s]}" for s in SIDES if (k := sum(r["side"] == s for r in broke))])] if broke else []),
        *([f"The ceiling held only {len(done)} of the {planned} runs that were planned"] if len(done) < planned else []),
        "A task's mean difference in dollars until solved is {} with Model Router (95% range {} to {}), and {} on plain Sonnet ({} to {})".format(*map(dollars, (*apart[ROUTER], *apart[SONNET]))),
        "Without that charge a task cost " + times(spent).format("much") + " with Model Router",
        f"the ordinary mean gives {less(mean(ratio.values()))}, and the middle task cost {less(statistics.median(ratio.values()))}",
        *(f"The {len(some)} tasks {words} cost {math.exp(mean(math.log(ratio[t]) for t in some)):.2f} times as much on average" for words, some in parts if some),
        "The exact 95% ranges over the runs are " + joined([f"{100 * ends[s][1]:.1f}% to {100 * ends[s][2]:.1f}% {name[s]}" for s in SIDES]),
        f"In {sum(b[OPUS]['solved'] and not b[ROUTER]['solved'] for b in every)} of the {n} pairs of runs Opus alone solved the task and Model Router didn't, and in {sum(b[ROUTER]['solved'] and not b[OPUS]['solved'] for b in every)} it was the other way round",
        *([f"On the {len(never)} tasks that always stayed on Opus, Model Router solved {sum(b[ROUTER]['solved'] for t in never for b in by[t])} of {sum(len(by[t]) for t in never)} runs, Opus alone {sum(b[OPUS]['solved'] for t in never for b in by[t])} and plain Sonnet {sum(b[SONNET]['solved'] for t in never for b in by[t])}"] if never else []),
        "Unsolved runs: " + tally(lambda r: not r["solved"]),
        "Of these a person would have seen: " + tally(lambda r: r["failure"] in ("seen", "not reached")),
        "Runs with a follow-up: " + tally(lambda r: int(r["answers"]) > 1),
        "Runs with a session that ended by its time: " + tally(lambda r: int(r["timed_out"] or 0) > 0),
        "Runs ended for their price: " + tally(lambda r: r["ended"] == "dear"),
        "Runs that started agents: " + tally(lambda r: int(r["agents"] or 0) > 0),
        "Tool calls that Claude Code refused: " + tally(lambda r: int(r["refused"] or 0)),
        "A task took " + times(seconds[ROUTER]).format("long") + " with Model Router as on Opus alone",
        "On plain Sonnet it took " + times(seconds[SONNET]).format("long"),
        f"{crowded} runs began or ended while the machine was overloaded",
        f"The plugin sent the prompt to be sorted in {len(sent)} of {n} runs, and {len(sent) - len(silent)} got an answer",
        *([f"In the other {'one' if len(silent) == 1 else len(silent)} Opus did the work"] if silent and all(b[ROUTER]["ran_on"] == "claude-opus-5-6" for b in silent) else []),
        f"The plugin's own requests cost ${mean(float(b[ROUTER]['usd_unseen']) for b in every):.4f} a run on average",
        *(f"| `{t}` | " + " | ".join(f"{missed[t][s]} of {len(by[t])}" for s in SIDES) + " |" for t in hard),
    ]


WHY = {"limit": "a limit of the plan", "agent_limit": "a limit that an agent met", "network": "a network error", "killed": "a kill", "stopped": "a stop", "ceiling": "the ceiling", "broken_check": "a check that broke",
       "wrong_effort": "another effort", "wrong_model": "another model", "crashed": "an error of the harness", "plugin_changed": "a plugin that was changed"}


if __name__ == "__main__":
    print(reading())
    print("beside the rule's words, worked out after the result was known:", *beside(), sep="\n  ")
