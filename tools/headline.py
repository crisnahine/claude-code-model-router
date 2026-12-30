#!/usr/bin/env python3
"""Renews every figure that the pages quote from the newest benchmark round, from the two on work with agents and from the one on settings: counts their records, draws the charts and fills the pages.

Run: python3 tools/headline.py            write bench/headline.json, the charts and the pages, then docs/BENCHMARKS.md and the site's questions, which take figures from them
     python3 tools/headline.py --check    change nothing, and fail if a file is out of date, a figure is typed by hand or a sentence no longer holds

For a new round, bench/README.md has the steps ("Renewing the figures"). Its records, rule and scripts stand in a folder like bench/everyday.
A page has a figure as <!--f saved-->22% less<!--/f-->, and a table, a picture or its links between <!--block sides--> and <!--/block-->.
No paid call, and Python's standard library alone."""
from __future__ import annotations

import contextlib
import csv
import importlib.util
import io
import json
import math
import re
import subprocess
import sys
import textwrap
from pathlib import Path
from statistics import mean

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from docs_assets import DARK, LIGHT, SANS, attr, esc  # noqa: E402

BOOK = "bench/headline.json"
SIDES = {"plain": "opus", "plugin": "router", "sonnet": "sonnet"}  # a side's name in the records, and here
ALSO = {"opus-medium": "opus", "router": "router", "sonnet-medium": "sonnet"}  # as a later round's records have them
DOUBTS = "\n## Before you quote this\n"  # what stands under it on a round's page tells of that round in detail, by hand
# The first pages may have no measured figure typed by hand. The others hold figures of other things too, so there only those of this round are looked for.
LOUD = ("saved", "saved_range", "saved_all", "sonnet_saved", "sonnet_range", "sonnet_all", "over_sonnet", "over_sonnet_all", "solved", "bill_opus", "bill_router", "bill_sonnet",
        "fable_medium", "fable_medium_range", "fable_xhigh", "fable_xhigh_range")
STRICT, LOOSE = ("README.md", "plugins/model-router/README.md"), ("CHANGELOG.md", "bench/README.md", "docs/FAQ.md", "docs/GUIDE.md", "site/index.html", "site/llms.txt", "docs/STRATEGY.md")


# ---------------------------------------------------------------- count

def count(hand: dict) -> dict:
    """The round's figures by its own rule, from its records."""
    about, folder = hand["round"], (ROOT / hand["round"]["records"]).parent
    sys.path.insert(0, str(folder))
    import recount
    if hasattr(recount, "compare"):  # a later round's rule has other names, and its recount.py gives these
        rule = recount
    else:
        import rule
    with open(ROOT / about["records"], newline="", encoding="utf-8") as f:
        rows = [{**r, "side": {**SIDES, **ALSO}[r["side"]], "usd": float(r["usd"]), "solved": r["solved"] == "1"} for r in csv.DictReader(f)]
    by: dict = {}
    for r in rows:
        if not r["aside"]:
            by.setdefault(r["task"], {s: {} for s in SIDES.values()})[r["side"]][int(r["run"])] = r
    whole = {t: set.intersection(*map(set, by[t].values())) for t in by}  # the rule leaves out a block that lacks a run
    by = {t: {s: {n: r for n, r in by[t][s].items() if n in whole[t]} for s in by[t]} for t in by if whole[t]}
    named = [t for k in hand["kinds"] for t in k["tasks"]]
    if sorted(named) != sorted(by):
        raise SystemExit(f"{BOOK}: `kinds` and the records don't have the same tasks: {', '.join(sorted(set(named) ^ set(by)))}")

    until = {(t, s, n): rule.until_solved(r["usd"], r["solved"], mean(x["usd"] for x in by[t]["opus"].values())) for t in by for s in by[t] for n, r in by[t][s].items()}
    usd = {t: {s: mean(until[t, s, n] for n in by[t][s]) for s in SIDES.values()} for t in by}
    won = {t: {s: sum(r["solved"] for r in by[t][s].values()) for s in SIDES.values()} for t in by}
    size = {t: len(by[t]["router"]) for t in by}
    left = {t: sum(about["opus_id"] not in r["ran_on"].split() for r in by[t]["router"].values()) for t in by}  # the runs that never were on Opus
    blocks = [(t, n) for t in by for n in by[t]["router"]]
    gone = [b for b in blocks if about["opus_id"] not in by[b[0]]["router"][b[1]]["ran_on"].split()]
    stayed = [b for b in blocks if b not in gone]

    def against(ours: str, base: str) -> dict:
        got = rule.compare([(usd[t][base], usd[t][ours]) for t in by])
        return {"ratio": got["ratio"][0], "low": got["ratio"][1], "high": got["ratio"][2], "all": got["all"], "dollars": got["dollars"], "word": got["word"]}

    def slower(side: str) -> list:
        return list(rule.compare([tuple(mean(float(r["seconds"]) for r in by[t][s].values()) for s in ("opus", side)) for t in by])["ratio"])

    def quality(side: str) -> dict:
        return rule.quality([tuple([r["solved"] for r in by[t][s].values()] for s in ("opus", side)) for t in by])

    def part(tasks: list) -> dict:
        saved = math.fsum(usd[t]["opus"] - usd[t]["router"] for t in by)
        return {"tasks": len(tasks), "ratio": math.exp(mean(math.log(usd[t]["router"] / usd[t]["opus"]) for t in tasks)) if tasks else 1,
                "of_saved": math.fsum(usd[t]["opus"] - usd[t]["router"] for t in tasks) / saved if saved else 0}

    def runs(some: list) -> dict:
        """What these runs of Model Router cost and solved, and what the other sides did on the same tasks in the same rounds."""
        return {"runs": len(some), **{s: {"usd": math.fsum(until[t, s, n] / size[t] for t, n in some), "solved": sum(by[t][s][n]["solved"] for t, n in some)} for s in SIDES.values()}}

    kinds = [{"name": k["name"], "tasks": len(k["tasks"]), "runs": sum(size[t] for t in k["tasks"]), "left": sum(left[t] for t in k["tasks"]),
              **{s: {"usd": mean(usd[t][s] for t in k["tasks"]), "solved": sum(won[t][s] for t in k["tasks"])} for s in SIDES.values()}} for k in hand["kinds"]]
    lost = [t for t, n in blocks if by[t]["opus"][n]["solved"] and not by[t]["router"][n]["solved"]]
    shares = lambda ours, base: [tuple([r["solved"] for r in by[t][s].values()] for s in (base, ours)) for t in by]  # noqa: E731
    apart = {"router": ("router", "opus"), "sonnet": ("sonnet", "opus"), "router_to_sonnet": ("router", "sonnet")} if hasattr(rule, "difference") else {}
    prices = json.loads((ROOT / "bench/prices.json").read_text(encoding="utf-8"))
    router, kept = against("router", "opus"), quality("router")
    alone = [rule._word([(usd[t]["opus"], usd[t]["router"]) for t in by if t != out]) for out in by]
    out = {
        "tasks": len(by), "runs": len(blocks), "each": min(size.values()), "all_runs": len(blocks) * len(SIDES), "aside": sum(bool(r["aside"]) for r in rows), "spent": math.fsum(r["usd"] for r in rows),
        "sum_usd": {s: math.fsum(usd[t][s] for t in by) for s in SIDES.values()}, "solved": {s: sum(won[t][s] for t in by) for s in SIDES.values()},
        "solved_range": {s: [1 - rule.most(len(blocks) - n, len(blocks)), rule.most(n, len(blocks))] for s in SIDES.values() for n in [sum(won[t][s] for t in by)]},
        "router": router, "sonnet": against("sonnet", "opus"), "router_to_sonnet": against("router", "sonnet"),
        "quality": {"router": kept["worse"], "sonnet": quality("sonnet")["worse"], "allowed": rule.WORST, "word": kept["word"], "sonnet_word": quality("sonnet")["word"],
                    "high": kept.get("high", rule.limits([won[t]["router"] / size[t] - won[t]["opus"] / size[t] for t in by])[2])},
        "difference": {name: list(rule.difference(shares(*pair))) for name, pair in apart.items()},
        "without_one": {"less": alone.count(rule.LESS), **({"more": alone.count(rule.MORE)} if hasattr(rule, "MORE") else {})}, "least_tasks": rule.LEAST,
        "slower": {"router": slower("router"), "sonnet": slower("sonnet")},
        "sort_usd": math.fsum(float(r["usd_unseen"]) for t in by for r in by[t]["router"].values()) / sum(int(r["answers"]) for t in by for r in by[t]["router"].values()),  # each prompt typed is sorted once
        "price": sorted({prices[about["opus_id"]][k] / prices[about["sonnet_id"]][k] for k in ("input", "output", "cache_read", "cache_write", "cache_write_1h")}),
        "all_solved": sum(all(won[t][s] == len(by[t][s]) for s in SIDES.values()) for t in by), "only_opus": len(lost), "only_router": sum(by[t]["router"][n]["solved"] and not by[t]["opus"][n]["solved"] for t, n in blocks),
        "gone": runs(gone), "stayed": runs(stayed), "gone_to": sorted({m for t, n in gone for m in by[t]["router"][n]["ran_on"].split()}),
        "always": part([t for t in by if left[t] == size[t]]), "never": part([t for t in by if not left[t]]), "some": part([t for t in by if 0 < left[t] < size[t]]),
        "worst": {"task": max(sorted(by), key=lambda t: won[t]["opus"] - won[t]["router"]), "only_opus": max((lost.count(t) for t in lost), default=0)},
        "kinds": kinds,
        "by_task": {t: {**{s: [usd[t][s], won[t][s]] for s in SIDES.values()}, "runs": size[t], "ran_on": ran(by[t]["router"]),
                        **({} if any(won[t].values()) else {"a_run": [mean(r["usd"] for r in by[t][s].values()) for s in SIDES.values()]})} for t in named},
        "fable": count_fable(hand["fable"]),
        "agents": count_agents(hand["agents"]),
        "settings": count_settings(hand["settings"]),
        "rule_says": re.findall(r"^(?:VERDICT|COST|QUALITY|ALWAYS) +(.+)$", recount.reading(), re.M),
    }
    return json.loads(json.dumps(out), parse_float=lambda x: round(float(x), 6))


def script(folder: Path, name: str):
    """A script of another round, under a name of its own, since each round has a rule.py."""
    spec = importlib.util.spec_from_file_location(f"{folder.name}_{name}", folder / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def count_fable(about: dict) -> dict:
    """What work with agents cost in a Fable session, by that round's own rule."""
    folder = (ROOT / about["records"]).parent
    rule, tasks = script(folder, "rule"), [t["name"] for t in script(folder, "conf").TASKS]  # the hard task isn't among them, and never counts for the cost
    with open(ROOT / about["records"], newline="", encoding="utf-8") as f:
        runs = {(r["task"], r["side"]): r for r in csv.DictReader(f) if r["step"] == "main" and not r["aside"]}
    sides = sorted({side for _, side in runs})
    usd = {s: [rule.until_solved(float(runs[t, s]["usd"]), runs[t, s]["visible_ok"] == "1", float(runs[t, f"plain-{s.split('-')[1]}"]["usd"])) for t in tasks] for s in sides}

    def against(ours: str, base: str) -> dict:
        got = rule.compare(list(zip(usd[base], usd[ours])))
        return {"ratio": got["ratio"][0], "low": got["ratio"][1], "high": got["ratio"][2], "dollars": got["dollars"], "word": got["word"]}
    return {"tasks": len(tasks), "all_tasks": len({t for t, _ in runs}), "sum_usd": {s: math.fsum(usd[s]) for s in sides}, "opus_usd": about["opus_usd"]["value"],
            "solved": {s: sum(r["solved"] == "1" for (_, side), r in runs.items() if side == s) for s in sides},
            "medium": against("plugin-medium", "plain-medium"), "xhigh": against("plugin-xhigh", "plain-xhigh"), "xhigh_to_medium": against("plugin-xhigh", "plain-medium")}


def count_agents(about: dict) -> dict:
    """What work with agents cost in two kinds of session. The round's own recount.py says it, in a process of its own, since the round's conf.py empties the environment."""
    told = subprocess.run([sys.executable, "-B", str((ROOT / about["records"]).with_name("recount.py")), "json"], capture_output=True, text=True, encoding="utf-8", check=True).stdout
    f = json.loads(told)
    return {"tasks": f["base"], "of": f["of"], "least": f["least"], "all_tasks": f["whole"], "why": f["why"], "verdict": f["said"]["VERDICT"][0], "solved": f["solved"], "usd": {side: round(usd, 6) for side, usd in f["until"].items()}, "opus_usd": f["costs"]["opus"]["dollars"],
            **{s: {"word": f["costs"][s]["word"], **dict(zip(("ratio", "low", "high"), f["costs"][s]["ratio"] or (1, 1, 1)))} for s in ("fable", "opus", "cross")}}


def ran(runs: dict) -> str:
    """`opus 4, sonnet 2`, in the order in which they first came."""
    names = ["+".join(sorted(m.split("-")[1] for m in runs[n]["ran_on"].split())) for n in sorted(runs)]
    return ", ".join(f"{name} {names.count(name)}" for name in dict.fromkeys(names))


# ---------------------------------------------------------------- say

def count_settings(about: dict) -> dict:
    """What the settings cost in a session at xhigh, mostly against that session as installed, by the round's own recount.py."""
    return json.loads(subprocess.run([sys.executable, "-B", str((ROOT / about["records"]).with_name("recount.py")), "json"], capture_output=True, text=True, encoding="utf-8", check=True).stdout)


def less(ratio: float) -> str:
    points = round(100 * (1 - ratio))
    return f"{points}% less" if points > 0 else f"{-points}% more" if points else "as much"


def span(low: float, high: float, words: tuple, unit: str = "", whole: bool = True) -> str:
    """A range whose ends may lie on both sides of nothing: `14% to 29%`, or `3% more to 12% less`. `words` are for what is under zero, and over it."""
    say = lambda v: f"{abs(v):.{0 if whole and round(v) else 1}f}{unit}"  # noqa: E731
    return f"{say(low)} {words[0]} to {say(high)} {words[1]}" if low < 0 < high else " to ".join(say(v) for v in sorted((low, high), key=abs))


def spread(a: dict) -> str:
    return span(100 * (1 - a["high"]), 100 * (1 - a["low"]), ("more", "less"), "%")


def apart(share: float) -> str:
    """A difference in solved runs, as `2.1 runs in 100 fewer`."""
    points = round(100 * share, 1)
    return f"{abs(points)} runs in 100 {'more' if points > 0 else 'fewer'}" if points else "as many runs"


def apart_range(low: float, high: float) -> str:
    return span(100 * low, 100 * high, ("fewer", "more"), " in 100", whole=False) + ("" if low < 0 < high else " more" if high > 0 else " fewer")


def runs_each(c: dict) -> str:
    """The runs of a task on each side. Where the ceiling held no more, some tasks have fewer."""
    some = sorted({one["runs"] for one in c["by_task"].values()})
    return str(some[0]) if len(some) == 1 else f"{some[0]} {'to' if len(some) > 2 else 'or'} {some[-1]}"


def went(c: dict) -> str:
    """What the runs that left Opus did, as short as a chart needs it."""
    return "went to Sonnet" if all("sonnet" in name for name in c["gone_to"]) else "left Opus"


def joined(names: list) -> str:
    """With a comma before the last `and`, since a name can have an `or` in it."""
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])}{',' * (len(names) > 2)} and {names[-1]}"


def change(kind: dict, side: str = "router") -> float:
    return kind[side]["usd"] / kind["opus"]["usd"]


def groups(c: dict) -> list:
    """The kinds of work by where their runs went, those that saved most first."""
    ranked, share = sorted(c["kinds"], key=change), lambda k: k["left"] / k["runs"]
    found = [(f"Mostly {went(c)}", "sonnet", [k for k in ranked if share(k) > .5]), ("Mostly stayed on Opus", "opus", [k for k in ranked if 0 < share(k) <= .5]),
             ("Stayed on Opus", "opus", [k for k in ranked if not share(k)])]
    return [g for g in found if g[2]]


def requests(hand: dict, c: dict) -> list:
    """Of each kind the task that comes first by name, so that nobody picks them, in the order of the first chart."""
    first = {k["name"]: min(k["tasks"]) for k in hand["kinds"]}
    unnamed = [t for t in first.values() if t not in hand["requests"]]
    if unnamed:
        raise SystemExit(f"{BOOK}: `requests` has no words for {', '.join(unnamed)}")
    return [(first[k["name"]], hand["requests"][first[k["name"]]]) for _, _, kinds in groups(c) for k in kinds]


def month(date: str) -> str:
    """The month and the year of a day, or of the last of two."""
    return " ".join(date.split()[-2:])


def unsolved(hand: dict, c: dict) -> str:
    """Of the requests on the first page those that no side solved, with what a run cost there, since their price until solved holds a charge."""
    return " ".join("No side solved {}. A run of it cost ${:.2f} on Opus alone, ${:.2f} with Model Router and ${:.2f} on plain Sonnet.".format(hand["in_short"].get(task, f'"{words}"'), *c["by_task"][task]["a_run"]) for task, words in requests(hand, c) if "a_run" in c["by_task"][task])


def of_a_cent(usd: float) -> str:
    """A small price in words, as `a quarter of a cent`."""
    parts = {"a tenth of a cent": .1, "a fifth of a cent": .2, "a quarter of a cent": .25, "a third of a cent": 1 / 3, "half a cent": .5}
    return min(parts, key=lambda words: abs(parts[words] - 100 * usd)) if .08 < 100 * usd < .6 else f"${usd:.4f}"


def said(hand: dict, c: dict) -> dict:
    """Each figure as a page says it."""
    fewer = c["solved"]["opus"] - c["solved"]["router"]
    about, router, sonnet, over, worst = hand["round"], c["router"], c["sonnet"], c["router_to_sonnet"], c["by_task"][c["worst"]["task"]]
    kept = [k for _, _, kinds in groups(c) for k in kinds if not k["left"]]
    more = sorted({round(100 * (change(k) - 1)) for k in kept})
    ten = [c["by_task"][t] for t, _ in requests(hand, c)]
    out = {
        "date": about["date"], "month": month(about["date"]), "ran": about["ran"], "setting": f"`{about['setting']}`", "opus": about["opus"], "sonnet": about["sonnet"], "claude_code": about["claude_code"], "effort": about["effort"],
        "tasks": c["tasks"], "each": runs_each(c), "runs": c["runs"], "all_runs": c["all_runs"], "spent": f"${c['spent']:,.0f}",
        "saved": less(router["ratio"]), "saved_range": spread(router), "saved_all": less(router["all"]),
        "sonnet_saved": less(sonnet["ratio"]), "sonnet_range": spread(sonnet), "sonnet_all": less(sonnet["all"]),
        "over_sonnet": less(over["ratio"]), "over_sonnet_all": less(over["all"]),
        "bill_opus": f"${c['sum_usd']['opus']:.2f}", "bill_router": f"${c['sum_usd']['router']:.2f}", "bill_sonnet": f"${c['sum_usd']['sonnet']:.2f}",
        "solved": f"{c['solved']['router']} of {c['runs']}", "solved_opus": c["solved"]["opus"], "fewer": f"{fewer} run{'s' * (fewer != 1)}", "solved_sonnet": c["solved"]["sonnet"],
        "allowed": f"{round(100 * c['quality']['allowed'])} in 100", "worse": f"{100 * c['quality']['router']:.1f} in 100", "sonnet_worse": f"{100 * c['quality']['sonnet']:.1f} in 100",
        "all_solved": f"{c['all_solved']} of the {c['tasks']}", "not_all_solved": c["tasks"] - c["all_solved"],
        "gone_runs": c["gone"]["runs"], "gone_solved": c["gone"]["router"]["solved"], "gone_opus": c["gone"]["opus"]["solved"],
        "stayed_runs": c["stayed"]["runs"], "stayed_solved": c["stayed"]["router"]["solved"], "stayed_sonnet": c["stayed"]["sonnet"]["solved"],
        "gone_from": f"${c['gone']['opus']['usd']:.2f}", "gone_to": f"${c['gone']['router']['usd']:.2f}",
        "always": c["always"]["tasks"], "always_less": less(c["always"]["ratio"]), "always_of": f"{round(100 * c['always']['of_saved'])}%",
        "never": c["never"]["tasks"], "never_more": less(c["never"]["ratio"]), "some": c["some"]["tasks"], "some_less": less(c["some"]["ratio"]),
        "kept_kinds": joined([k["name"].lower() for k in kept]) if kept else "", "kept_more": f"{more[0]}%{f' to {more[-1]}%' * (len(more) > 1)} more" if kept else "",
        "only_opus": f"{c['only_opus']} of {c['runs']}", "only_router": c["only_router"], "only_opus_worst": c["worst"]["only_opus"],
        "worst": f"`{c['worst']['task']}`", "worst_router": f"{worst['router'][1]} of {worst['runs']}", "worst_opus": f"{worst['opus'][1]} of {worst['runs']}", "worst_sonnet": f"{worst['sonnet'][1]} of {worst['runs']}",
        "time": f"{c['slower']['router'][0]:.2f} times", "time_range": "{1:.2f} to {2:.2f}".format(*c["slower"]["router"]), "time_sonnet": f"{c['slower']['sonnet'][0]:.2f} times",
        "sort_usd": of_a_cent(c["sort_usd"]), "rule_stood": "[stood on GitHub]({url}) since {since}".format(**about["rule_public"]),
        "reviews_stayed": "".join(f"{k['runs'] - k['left']} of {k['runs']}" for k in c["kinds"] if k["name"] == "Reviews"),
        "requests": len(ten), "requests_unsolved": unsolved(hand, c), "requests_saved": less(sum(t["router"][0] for t in ten) / sum(t["opus"][0] for t in ten)),
        **{f"range_{s}": f"{100 * low:.1f}% to {100 * high:.1f}%" for s, (low, high) in c["solved_range"].items()},
        **{name: one["value"] for name, one in hand["elsewhere"].items()},
        **{f"{name}_{what}": say for name, (mean_, low, high) in c["difference"].items() for what, say in (("apart", apart(mean_)), ("apart_range", apart_range(low, high)))},
        **said_fable(hand["fable"], c["fable"]),
        **said_agents(hand["agents"], c["agents"]),
        "settings_month": month(hand["settings"]["date"]),
        **{f"settings_{name}{what}": say for name, a in c["settings"].items() for what, say in (("", less(a["ratio"])), ("_range", spread(a)), ("_times", f"{a['ratio']:.2f} times"), ("_span", f"{a['low']:.2f} to {a['high']:.2f}"))},
    }
    return {name: str(value) for name, value in out.items()}


def said_fable(about: dict, c: dict) -> dict:
    out = {"fable": about["model"], "fable_month": month(about["date"]), "fable_tasks": c["tasks"], "fable_cross": f"{c['xhigh_to_medium']['ratio']:.2f} times", "fable_cross_range": "{low:.2f} to {high:.2f}".format(**c["xhigh_to_medium"])}
    for effort in ("medium", "xhigh"):
        out.update({f"fable_{effort}": less(c[effort]["ratio"]), f"fable_{effort}_range": spread(c[effort]), f"fable_{effort}_times": f"{c[effort]['ratio']:.2f} times",
                    f"fable_{effort}_bill": f"${c['sum_usd'][f'plugin-{effort}']:.2f}", f"fable_{effort}_opus_bill": f"${c['opus_usd'][effort]:.2f}",
                    f"fable_{effort}_solved": f"{c['solved'][f'plugin-{effort}']} of {c['all_tasks']}", f"fable_{effort}_plain_solved": c["solved"][f"plain-{effort}"]})
    return out


def said_agents(about: dict, c: dict) -> dict:
    times, ends = lambda a: f"{a['ratio']:.2f} times", lambda a: f"{a['low']:.2f} to {a['high']:.2f}"  # noqa: E731
    out = {"agents_month": month(about["date"]), "agents_tasks": c["tasks"], "agents_of": c["of"], "agents_least": c["least"], "agents_every": c["all_tasks"], "agents_why": c["verdict"].partition(": ")[2].rstrip(".") if c["why"] else "",
           "agents_cross": times(c["cross"]), "agents_cross_range": ends(c["cross"]), "agents_opus_usd_range": "{} to {}".format(*(f"${abs(v):.2f} {'less' if v < 0 else 'more'}" for v in c["opus_usd"][1:]))}
    out.update({"agents_" + ("plain_" if side.startswith("plain") else "") + side.split("-")[1] + "_bill": f"${usd:,.2f}" for side, usd in c["usd"].items()})
    for s in ("fable", "opus"):
        out.update({f"agents_{s}": less(c[s]["ratio"]), f"agents_{s}_range": spread(c[s]), f"agents_{s}_times": times(c[s]), f"agents_{s}_span": ends(c[s]),
                    f"agents_{s}_solved": c["solved"][f"plugin-{s}"], f"agents_{s}_plain_solved": c["solved"][f"plain-{s}"]})
    return out


def facts_agents(c: dict) -> dict:
    return {"agents won": not c["why"], "agents too few": "too few" in c["why"], **{f"agents {word.split()[1]} on {s}": c[s]["word"] == word for s in ("fable", "opus") for word in ("costs less", "costs more")},
            **{f"agents fewer on {s}": f"fewer in {s}" in c["why"] for s in ("fable", "opus")}, "agents more than plain Opus": c["cross"]["word"] == "costs more",
            "agents solved all": set(c["solved"].values()) == {c["all_tasks"]}, "agents dollars open": c["opus_usd"][1] < 0 < c["opus_usd"][2] and c["opus"]["high"] < 1}


def facts(hand: dict, c: dict) -> dict:
    """What the sentences on the pages rest on, each by a short name. `claims` in the hand-written part of bench/headline.json says which sentence needs which."""
    share, fable, d = [(k["left"] / k["runs"], change(k)) for k in c["kinds"]], c["fable"], c["difference"]
    worst, half = c["by_task"][c["worst"]["task"]], c["stayed"]["sonnet"]["usd"] / c["stayed"]["router"]["usd"] if c["stayed"]["runs"] else 0
    router, sonnet, over, quality = c["router"], c["sonnet"], c["router_to_sonnet"], c["quality"]
    out = {
        "costs less": router["word"] == "costs less", "kept": quality["word"] == "kept", "solves fewer": quality["word"] == "solves fewer",
        "a lower mean": router["ratio"] < 1, "mean range below 1": router["high"] < 1, "mean range above 1": router["low"] > 1, "fewer dollars": router["all"] < 1,
        "a smaller share of the dollars": router["ratio"] < router["all"] < 1, "fewer runs": c["solved"]["router"] < c["solved"]["opus"], "more runs": c["solved"]["router"] > c["solved"]["opus"],
        "sonnet costs less": sonnet["word"] == "costs less", "sonnet kept": quality["sonnet_word"] == "kept", "sonnet solves fewer": quality["sonnet_word"] == "solves fewer", "sonnet is cheaper": over["ratio"] > 1,
        "sonnet is cheapest": min(c["sum_usd"], key=c["sum_usd"].get) == "sonnet", "sonnet range above 1": over["low"] > 1, "sonnet range below 1": over["high"] < 1,
        "fewer runs than sonnet": c["solved"]["router"] < c["solved"]["sonnet"], "more runs than sonnet": c["solved"]["router"] > c["solved"]["sonnet"],
        "what left cost less": all(r < 1 for s, r in share if s > .5), "a kind stayed": any(not s for s, _ in share), "what stayed cost more": all(r >= 1 for s, r in share if not s),
        "the more left, the less it cost": all(a[1] <= b[1] for a in share for b in share if a[0] > b[0]), "reviews stayed on Opus": any(k["name"] == "Reviews" and not k["left"] for k in c["kinds"]),
        "none set aside": not c["aside"], "it went to Sonnet alone": bool(c["gone_to"]) and all("sonnet" in name for name in c["gone_to"]), "some left": bool(c["gone"]["runs"]), "some stayed": bool(c["stayed"]["runs"]),
        "some always left": bool(c["always"]["tasks"]), "some always stayed": bool(c["never"]["tasks"]), "some were mixed": bool(c["some"]["tasks"]), "what always left cost less": c["always"]["ratio"] < 1, "what always stayed cost more": c["never"]["ratio"] >= 1,
        "most right on either": 2 * c["all_solved"] > c["tasks"], "Sonnet costs half per token": c["price"] == [2],
        "sonnet at half the cost": .45 < half < .55, "one task to name": worst["opus"][1] - worst["router"][1] > 1, "one build that Sonnet missed": worst["ran_on"].split()[0] == "sonnet" and "," not in worst["ran_on"] and worst["router"][1] < worst["opus"][1],
        "fable costs less": fable["medium"]["word"] == fable["xhigh"]["word"] == "costs less", "fable not proven across": fable["xhigh_to_medium"]["word"] == "no proven difference",
        "opus is cheaper than fable": all(fable["opus_usd"][effort] < fable["sum_usd"][f"plugin-{effort}"] for effort in ("medium", "xhigh")),
        **({"solves more": d["router"][1] > 0, "solves more than sonnet": d["router_to_sonnet"][1] > 0, "solves fewer than sonnet": d["router_to_sonnet"][2] < 0} if d else {}),
    }
    return {**out, **facts_agents(c["agents"]), "won": out["costs less"] and out["kept"], "sonnet won": out["sonnet costs less"] and out["sonnet kept"]}


def met(needs: list, known: dict) -> bool:
    """Whether all of these hold. `not kept` holds where `kept` doesn't."""
    return all(known[name[4:]] is False if name.startswith("not ") else known[name] for name in needs)


def untrue(hand: dict, c: dict) -> list:
    """The sentences that the figures no longer bear out."""
    known, setting = facts(hand, c), hand["round"]["setting"]
    rule = (ROOT / hand["round"]["records"]).with_name("RULES.md").read_text(encoding="utf-8").replace("`", "")
    named = f'"session_routing": "{setting}"' in rule if '"session_routing": "' in rule else f"session_routing at {setting}" in rule  # a rule may speak of another round's setting too
    return ["The setting that ran is the one that the round's rule names"] * (not named) + [words for words, *needs in hand["claims"] if not met(needs, known)]


# ---------------------------------------------------------------- tables

def table(head: list, rows: list, right: str = "") -> str:
    """A Markdown table. `right` has an `r` for each column that holds figures to compare."""
    sides = " | ".join("-:" if mark == "r" else ":-" for mark in right.ljust(len(head)))
    return "\n".join([f"| {' | '.join(head)} |", f"| {sides} |", *(f"| {' | '.join(map(str, row))} |" for row in rows)])


def html_table(markdown: str) -> str:
    """The same table for the site."""
    head, _, *rows = [[cell.strip() for cell in line.strip("|").split("|")] for line in markdown.splitlines()]
    plain = lambda cell: re.sub(r"`(.+?)`", r"<code>\1</code>", re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", cell))  # noqa: E731
    return "\n".join(["<table>", "<tr>" + "".join(f'<th scope="col">{plain(cell)}</th>' for cell in head) + "</tr>",
                      *("<tr>" + f'<th scope="row">{plain(row[0])}</th>' + "".join(f"<td>{plain(cell)}</td>" for cell in row[1:]) + "</tr>" for row in rows), "</table>"])


def requests_table(hand: dict, c: dict) -> str:
    def where(task: str) -> str:
        counts = dict(re.findall(r"(\S+) (\d+)", c["by_task"][task]["ran_on"]))
        name = max(counts, key=lambda model: (int(counts[model]), model))  # of two with as many runs Sonnet, and not Opus
        most, all_ = 2 * int(counts[name]), sum(map(int, counts.values()))
        return f"{'' if len(counts) == 1 else 'mostly ' if most > all_ else 'half ' if most == all_ else 'partly '}on {name.capitalize()}"
    rows = []
    for task, words in requests(hand, c):
        opus, router, sonnet = (f"${c['by_task'][task][s][0]:.2f}" for s in SIDES.values())
        cheaper = c["by_task"][task]["router"][0] < c["by_task"][task]["opus"][0] and "sonnet" in c["by_task"][task]["ran_on"]  # on Opus a lower price is chance
        rows.append([words, opus, f"{f'**{router}**' if cheaper else router} {where(task)}", sonnet])
    return table(["You ask Claude to", "Opus alone", "With Model Router", "Plain Sonnet"], rows, " r r")


def sides_table(hand: dict, c: dict) -> str:
    s, about = said(hand, c), hand["round"]
    return table([f"{c['tasks']} tasks, {runs_each(c)} runs each", f"{about['opus']} alone", "With Model Router", f"Plain {about['sonnet']}"], [
        ["Cost of a task, on average", "-", f"**{s['saved']}**", s["sonnet_saved"]],
        [f"Cost of all {c['tasks']} tasks", s["bill_opus"], f"{s['bill_router']}, {s['saved_all']}", f"{s['bill_sonnet']}, {s['sonnet_all']}"],
        [f"Runs solved, of {c['runs']}", s["solved_opus"], c["solved"]["router"], s["solved_sonnet"]],
        ["Time a task took, on average", "-", f"{s['time']} as long", f"{s['time_sonnet']} as long"]])


def results_table(hand: dict, c: dict) -> str:
    s, about = said(hand, c), hand["round"]
    return table(["Session", "Cost of a task, on average (95% range)", f"Cost of all {c['tasks']} tasks", "Solved"], [
        [f"{about['opus']} alone", "-", s["bill_opus"], f"{s['solved_opus']} of {c['runs']}"],
        ["**With Model Router**", f"**{s['saved']}** ({s['saved_range']})", f"{s['bill_router']}, {s['saved_all']}", s["solved"]],
        [f"Plain {about['sonnet']}", f"{s['sonnet_saved']} ({s['sonnet_range']})", f"{s['bill_sonnet']}, {s['sonnet_all']}", f"{s['solved_sonnet']} of {c['runs']}"]])


def kinds_table(hand: dict, c: dict) -> str:
    cell = lambda k, s: f"${k[s]['usd']:.2f}, {k[s]['solved']} of {k['runs']}"  # noqa: E731
    return table(["Kind of work", "Tasks", hand["round"]["opus"], "With Model Router", "Against Opus", hand["round"]["sonnet"], "Against Opus"],
                 [[k["name"], k["tasks"], cell(k, "opus"), cell(k, "router"), less(change(k)), cell(k, "sonnet"), less(change(k, "sonnet"))] for _, _, kinds in groups(c) for k in kinds], " r")


def tasks_table(hand: dict, c: dict) -> str:
    kind = {t: k["name"] for k in hand["kinds"] for t in k["tasks"]}
    order = [t for _, _, kinds in groups(c) for k in kinds for t in sorted(kind) if kind[t] == k["name"]]
    return table(["Task", "Kind of work", hand["round"]["opus"], "With Model Router", hand["round"]["sonnet"], "It ran on"],
                 [[f"`{t}`", kind[t], *(f"${c['by_task'][t][s][0]:.2f}, {c['by_task'][t][s][1]}/{c['by_task'][t]['runs']}" for s in SIDES.values()), c["by_task"][t]["ran_on"]] for t in order])


def rule_table(c: dict) -> str:
    r, q, n, one = c["router"], c["quality"], c["tasks"], c["without_one"]
    yes = lambda met: "Yes" if met else "No"  # noqa: E731
    usd = lambda v: f"{'-' if v < 0 else ''}${abs(v):.3f}"  # noqa: E731
    more = [["Costs more: lower limit of the mean ratio", "Above 1", f"{r['low']:.3f}", yes(r["low"] > 1)],
            ["Costs more: lower limit of the mean difference in dollars a task", "Above $0", usd(r["dollars"][1]), yes(r["dollars"][1] > 0)],
            ["Costs more: both also with any one task left out", f"{n} of {n} times", f"{one['more']} of {n} times", yes(one["more"] == n)]] if "more" in one else []  # not every rule has that word
    cheaper, kept = r["word"] == "costs less", q["word"] == "kept"
    return table(["What the rule asks", "It needs", "It came out at", "Met"], [
        ["Enough tasks", f"At least {c['least_tasks']}", n, yes(n >= c["least_tasks"])],
        ["Costs less: upper limit of the mean ratio", "Below 1", f"{r['high']:.3f}", yes(r["high"] < 1)],
        ["Costs less: upper limit of the mean difference in dollars a task", "Below $0", usd(r["dollars"][2]), yes(r["dollars"][2] < 0)],
        ["Costs less: both also with any one task left out", f"{n} of {n} times", f"{one['less']} of {n} times", yes(one["less"] == n)],
        *more,
        ["Solves fewer: upper limit of the difference in solved runs", "Below 0 in 100", f"{100 * q['high']:+.1f} in 100", yes(q["high"] < 0)],
        ["Quality kept: the most that it may solve less often, the larger of the rule's two limits", f"{round(100 * q['allowed'])} in 100 or less", f"{100 * q['router']:.1f} in 100", yes(kept)],
        ["**A win:** costs less, and quality kept", "Both", f"{r['word'].capitalize()}, and quality {q['word']}", f"**{yes(cheaper and kept)}**"]])


def command(hand: dict) -> str:
    """What counts the round again, for a page that says so."""
    return f"python3 {Path(hand['round']['records']).with_name('recount.py').as_posix()}"


def links(hand: dict, page: str) -> str:
    """The links that a page gives to the round, so that a new one moves them all."""
    up = "../" * page.count("/")
    told, folder = f"{up}{hand['round']['page']}", f"{up}{Path(hand['round']['records']).parent.as_posix()}"
    return "\n".join([f"[bench]: {told}", f"[every task]: {told}#every-task", f"[doubts]: {told}#before-you-quote-this", f"[rule]: {folder}/RULES.md", f"[round]: {folder}"])


# ---------------------------------------------------------------- draw

W, PAD = 500, 20
# Gray is work done on Opus and blue is work done on Sonnet, on every chart. The two pass the checks for contrast and for color blindness on both surfaces.
INKS = {"light": {**LIGHT, "sonnet": "#0A78B8", "opus": "#8C959F", "onsonnet": "#FFFFFF", "onopus": "#0C1524"},
        "dark": {**DARK, "sonnet": "#3D9BE0", "opus": "#6E7681", "onsonnet": "#0C1524", "onopus": "#FFFFFF"}}


class Chart:
    """One picture. No type is under 15 of its 500 units, so it can still be read where a phone shows it 358 pixels wide."""

    def __init__(self, title: str):
        self.title, self.parts, self.height = title, [], 0

    def text(self, x: float, y: float, words, look: str = "ink", size: float = 16, end: str = "") -> None:
        anchor = f' text-anchor="{end}"' if end else ""
        self.parts.append(f'<text x="{x:g}" y="{y:g}" class="{look}" font-size="{size:g}"{anchor}>{esc(words)}</text>')

    def rect(self, x: float, y: float, w: float, h: float, look: str, r: float = 0) -> None:
        self.parts.append(f'<rect x="{x:.1f}" y="{y:g}" width="{w:.1f}" height="{h:g}" rx="{r:g}" class="{look}"/>')

    def bar(self, x: float, y: float, w: float, h: float, look: str) -> None:
        """Square where it starts and round where it ends, which is to the left for a width below 0."""
        r, way, turn = min(4, abs(w) / 2), 1 if w > 0 else -1, 1 if w > 0 else 0
        run = way * (abs(w) - r)
        self.parts.append(f'<path d="M{x:.1f} {y:g}h{run:.1f}a{r:.1f} {r:.1f} 0 0 {turn} {way * r:.1f} {r:.1f}v{h - 2 * r:.1f}a{r:.1f} {r:.1f} 0 0 {turn} {-way * r:.1f} {r:.1f}h{-run:.1f}z" class="{look}"/>')

    def line(self, x1: float, y1: float, x2: float, y2: float, look: str = "ln", w: float = 1, dash: str = "") -> None:
        self.parts.append(f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" class="{look}" stroke-width="{w:g}" fill="none"' + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")

    def key(self, x: float, y: float, words: str, look: str) -> None:
        self.rect(x, y - 11.5, 12, 12, look, 2)
        self.text(x + 18, y, words, "mut", 15)

    def svg(self, theme: str, alt: str) -> str:
        p = INKS[theme]
        css = (f"text{{font-family:{SANS}}}.b{{font-weight:600}}.ink{{fill:{p['ink']}}}.mut{{fill:{p['muted']}}}.sonnet{{fill:{p['sonnet']}}}.opus{{fill:{p['opus']}}}.moved{{fill:{p['sonnet']};fill-opacity:.16}}"
               f".onsonnet{{fill:{p['onsonnet']}}}.onopus{{fill:{p['onopus']}}}.ln{{stroke:{p['line']}}}.lnm{{stroke:{p['muted']}}}.card{{fill:{p['card']};stroke:{p['line']}}}.bare{{fill:{p['card']}}}")
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {self.height:g}" width="{W}" height="{self.height:g}" role="img" aria-label="{attr(alt)}">\n'
                f"<title>{esc(self.title)}</title>\n<style>{css}</style>\n<rect x=\"0.5\" y=\"0.5\" width=\"{W - 1}\" height=\"{self.height - 1:g}\" rx=\"12\" class=\"card\"/>\n"
                + "\n".join(self.parts) + "\n</svg>\n")


def draw_saving(hand: dict, c: dict) -> tuple:
    """The saving in one figure, and by kind of work."""
    s, about = said(hand, c), hand["round"]
    chart, right = Chart("What Model Router saved, by kind of work" if c["router"]["ratio"] < 1 else "What a task cost with Model Router, by kind of work"), W - PAD
    chart.text(PAD, 36, f"Model Router with session_routing at {about['setting']}", "ink b", 19)  # the setting, for whoever sees the picture alone
    chart.text(PAD, 98, s["saved"], "ink b", 46)
    x = PAD + 46 * (.545 if s["saved"].endswith("less") else .6) * len(s["saved"]) + 12
    chart.text(x, 68, "cost per task, on average,", "ink b")
    chart.text(x, 89, f"{'as' if s['saved'] == 'as much' else 'than'} on {about['opus']} alone", "ink b")
    chart.text(x, 111, f"95% range: {s['saved_range']}", "mut", 15)
    y, each = 118, [100 * (1 - v) for v in (*map(change, c["kinds"]), c["router"]["all"])]
    most, least = max(*each, 0), min(*each, 0)
    room = 78 if least > -.2 * most else 10 + 9.6 * max(len(less(1 - v / 100)) for v in each)
    zero = 214 if least > -.2 * most else 176 + (right - room - 176) * -least / (most - least)  # the bars of what cost more go to the left, and need room there
    scale = (right - room - zero) / most if least > -.2 * most else (right - room - 176) / (most - least)
    for at, (name, look, kinds) in enumerate(groups(c)):
        chart.key(PAD, y + 24, name, look)
        if not at:
            chart.text(right, y + 24, "in dollars, at list price", "mut", 15, "end")
        y += 32
        chart.line(zero, y, zero, y + 24 * len(kinds), "lnm")
        for k in kinds:
            points = 100 * (1 - change(k))
            chart.text(PAD, y + 17, k["name"])
            chart.bar(zero, y + 5, points * scale, 14, look)
            chart.text(zero + max(points, 0) * scale + 8, y + 17, less(change(k)), "ink b" if points > 0 else "ink")
            y += 24
    y += 9
    chart.line(PAD, y, right, y)
    points = 100 * (1 - c["router"]["all"])
    chart.text(PAD, y + 24, f"All {c['tasks']} tasks", "ink b")
    chart.bar(zero, y + 12, points * scale, 14, "ink")
    chart.text(zero + max(points, 0) * scale + 8, y + 24, s["saved_all"], "ink b")
    y += 38
    chart.line(PAD, y, right, y)
    chart.text(PAD, y + 25, f"Solved, of {c['runs']} runs: Opus {s['solved_opus']}, Model Router {c['solved']['router']}.", "ink", 15)
    chart.text(PAD, y + 47, f"Plain {about['sonnet']}: {s['sonnet_saved']} per task, {s['solved_sonnet']} solved.", "ink", 15)
    chart.text(PAD, y + 71, f"{c['tasks']} tasks, {runs_each(c)} runs each, Claude Code {about['claude_code']}, {about['effort']} effort", "mut", 15)
    chart.height = y + 88
    told = " ".join(f"{name}: " + ", ".join(f"{k['name'].lower()} {less(change(k))}" for k in kinds) + "." for name, _, kinds in groups(c))
    return chart, (f"With Model Router and session_routing at {about['setting']}, a task cost {s['saved']} on average {'as' if s['saved'] == 'as much' else 'than'} on {about['opus']} alone (95% range {s['saved_range']}). By kind of work, in dollars at list price. {told} All {c['tasks']} tasks together: {s['saved_all']}. "
                   f"Solved, of {c['runs']} runs: Opus alone {s['solved_opus']}, Model Router {c['solved']['router']}. Plain {about['sonnet']} cost {s['sonnet_saved']} per task and solved {s['solved_sonnet']}. "
                   f"{c['tasks']} tasks, {runs_each(c)} runs each, Claude Code {about['claude_code']}, {about['effort']} effort.")


def parts_of(c: dict) -> dict:
    """The four parts of the cost in whole cents, so that each two add up to the sum as it is printed."""
    out = {}
    for side in ("opus", "router"):
        total, gone = round(100 * c["sum_usd"][side]), round(100 * c["gone"][side]["usd"])
        out[side] = ((total - gone) / 100, gone / 100)
    return out


def draw_bill(hand: dict, c: dict) -> tuple:
    """What all the tasks cost in the three kinds of session, and which model did the work."""
    s, about, part = said(hand, c), hand["round"], parts_of(c)
    chart, right = Chart(f"What all {c['tasks']} tasks cost, in three kinds of session"), W - PAD
    chart.text(PAD, 36, f"What all {c['tasks']} tasks cost until solved", "ink b", 19)
    chart.key(PAD, 62, "stayed on Opus", "opus")
    chart.key(PAD + 138, 62, went(c), "sonnet")
    chart.text(right, 62, "at list price", "mut", 15, "end")
    scale = (right - PAD) / max(c["sum_usd"].values())
    rows = [(f"{about['opus']} alone", "opus", f"{s['solved_opus']} of {c['runs']} runs solved"),
            ("With Model Router", "router", f"{s['saved_all']}. Per task {s['saved']}. {c['solved']['router']} runs solved"),
            (f"Plain {about['sonnet']}", "sonnet", f"{s['sonnet_all']}. Per task {s['sonnet_saved']}. {s['solved_sonnet']} runs solved")]
    top, step, tall = 80, 82, 24
    ends = {side: (PAD + part[side][0] * scale, PAD + c["sum_usd"][side] * scale) for side in part}
    (a1, a2), (b1, b2), low, high = ends["opus"], ends["router"], top + 26 + tall, top + step + 26
    chart.parts.append(f'<path d="M{a1 + 1:.1f} {low}L{a2:.1f} {low}L{b2:.1f} {high}L{b1 + 1:.1f} {high}z" class="moved"/>')
    for at, (name, side, words) in enumerate(rows):
        y = top + at * step
        chart.text(PAD, y + 18, f"{name}: ${c['sum_usd'][side]:.2f}", "ink b")
        if side in part:
            stay, gone = part[side]
            look = "opus" if side == "opus" else "sonnet"
            if stay:
                chart.rect(PAD, y + 26, stay * scale - 1, tall, "opus")
            if gone:
                chart.bar(PAD + stay * scale + 1, y + 26, gone * scale - 1, tall, look)
            for x, part_usd, ink in ((PAD, stay, "onopus"), (PAD + stay * scale + 1, gone, f"on{look}")):
                if part_usd * scale > 70:  # a narrower one has no room for its figure, and the text below the chart says it
                    chart.text(x + 9, y + 43.5, f"${part_usd:.2f}", ink, 15)
        else:
            chart.bar(PAD, y + 26, c["sum_usd"][side] * scale, tall, "sonnet")
        chart.text(PAD, y + 67, words, "mut", 15)
    chart.height = top + 3 * step + 4
    return chart, (f"What all {c['tasks']} tasks cost until solved, at list price. {about['opus']} alone: {s['bill_opus']}, {s['solved_opus']} of {c['runs']} runs solved. With Model Router: {s['bill_router']}, {s['saved_all']}, {c['solved']['router']} solved. "
                   f"The part that {'it sent to Sonnet' if went(c) == 'went to Sonnet' else 'left Opus'} {'fell' if part['router'][1] < part['opus'][1] else 'went'} from ${part['opus'][1]:.2f} to ${part['router'][1]:.2f}, and the part that stayed on Opus went from ${part['opus'][0]:.2f} to ${part['router'][0]:.2f}. "
                   f"Plain {about['sonnet']}: {s['bill_sonnet']}, {s['sonnet_all']}, {s['solved_sonnet']} solved. Per task, on average, Model Router cost {s['saved']} and plain Sonnet {s['sonnet_saved']}.")


def draw_why(hand: dict, c: dict) -> tuple:
    """How much of each kind of work went to Sonnet, and what that kind saved."""
    kinds, sonnet, more = sorted(c["kinds"], key=change), went(c) == "went to Sonnet", facts(hand, c)["the more left, the less it cost"] and c["router"]["ratio"] < 1
    chart = Chart(f"How much of each kind of work {went(c)}, and what it {'saved' if more else 'cost'}")
    left, wide, runs, right = 186, 126, 392, W - PAD
    chart.text(PAD, 36, f"The more {went(c)}, the more it saved" if more else f"What {went(c)}, and what each kind cost", "ink b", 19)
    chart.key(PAD, 64, "Sonnet" if sonnet else "Sonnet, Haiku", "sonnet")
    chart.key(PAD + (80 if sonnet else 134), 64, "Opus", "opus")
    chart.text(runs, 64, "runs on Sonnet" if sonnet else "runs that left", "mut", 15, "end")
    chart.text(right, 64, "vs Opus", "mut", 15, "end")
    y = 76
    for k in kinds:
        part = k["left"] / k["runs"] * wide
        chart.text(PAD, y + 17, k["name"])
        if part:
            chart.rect(left, y + 5, part - (part < wide), 14, "sonnet", 2)
        if part < wide:
            chart.rect(left + part + (part > 0), y + 5, wide - part - (part > 0), 14, "opus", 2)
        chart.text(runs, y + 17, f"{k['left']} of {k['runs']}", "mut", 15, "end")
        chart.text(right, y + 17, less(change(k)), "ink b" if change(k) < 1 else "ink", 16, "end")
        y += 26
    chart.height = y + 14
    return chart, (("The more of a kind of work " + went(c) + ", the more it saved. " if more else "") + f"Runs {'on Sonnet' if sonnet else 'that left Opus'}, and cost against {hand['round']['opus']} alone: "
                   + "; ".join(f"{k['name'].lower()} {k['left']} of {k['runs']}, {less(change(k))}" for k in kinds) + ".")


def draw_tasks(hand: dict, c: dict) -> tuple:
    """Each task as a dot, by what it cost against Opus alone."""
    tasks = [{"name": t, "at": 100 * (one["router"][0] / one["opus"][0] - 1), "look": "opus" if one["ran_on"] == f"opus {one['runs']}" else "sonnet" if "opus" not in one["ran_on"] else "both"} for t, one in c["by_task"].items()]
    worst, one = c["worst"]["task"], c["by_task"][c["worst"]["task"]]
    reach = [min(0, *(t["at"] for t in tasks)), max(0, *(t["at"] for t in tasks))]
    ends = lambda step: (step * math.floor(reach[0] / step), step * max(1 + math.floor(reach[0] / step), math.ceil(reach[1] / step)))  # noqa: E731
    step = next(s for s in (20, 50, 100, 200, 500, 1000, 10000) if ends(s)[1] - ends(s)[0] <= 5 * s)  # with more than six marks their names meet
    low, high = ends(step)
    chart, r, base, x0, x1 = Chart(f"What each of the {c['tasks']} tasks cost with Model Router, against Opus alone"), 7, 278, 52, W - 52
    px = lambda v: x0 + (x1 - x0) * (v - low) / (high - low)  # noqa: E731

    def dot(x: float, y: float, look: str, r: float = r) -> None:
        if look == "both":  # its left half is Sonnet's and its right one Opus's
            chart.parts.append(f'<path d="M{x:.1f} {y - r:.1f}a{r} {r} 0 0 0 0 {2 * r}z" class="sonnet"/><path d="M{x:.1f} {y - r:.1f}a{r} {r} 0 0 1 0 {2 * r}z" class="opus"/>')
        else:
            chart.parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" class="{look}"/>')

    chart.text(PAD, 36, "Each task with Model Router, against Opus alone", "ink b", 19)
    x = PAD + r
    for look, words in (("sonnet", f"{c['always']['tasks']} {went(c)}"), ("opus", f"{c['never']['tasks']} stayed on Opus"), ("both", f"{c['some']['tasks']} ran on both")):
        dot(x, 59, look)
        chart.text(x + 13, 64, words, "mut", 15)
        x += 32 + 7.6 * len(words)
    for v in range(low, high + 1, step):
        chart.line(px(v), 112, px(v), base, "lnm" if not v else "ln", 1.5 if not v else 1, "6 4" if not v else "")
        chart.text(px(v), base + 21, "Opus alone" if not v else less(1 + v / 100), "ink b" if not v else "mut", 15, "middle")
    chart.line(x0 - 12, base, x1 + 12, base, "lnm")
    worst = worst if one["opus"][1] - one["router"][1] > 1 else ""  # one run less is chance, so then no task is named
    tasks.sort(key=lambda t: (t["name"] == worst, t["at"]))  # the one with a name last, so that it lies on top
    for r in (7, 6, 5, 4, 3, 2.5, 2):  # smaller dots where the pile would reach the label
        put, gap = [], 2 * r + 1.5
        for t in tasks:
            x = px(t["at"])
            near = [(a, b) for a, b in put if abs(a - x) < gap]
            spots = sorted([base - r - 3.0, *(b - math.sqrt(gap ** 2 - (a - x) ** 2) for a, b in near)], reverse=True)
            put.append((x, min(spots) if t["name"] == worst else next(v for v in spots if all((a - x) ** 2 + (b - v) ** 2 >= gap ** 2 - 1e-6 for a, b in near))))
        if min(y for _, y in put) - r >= 122:
            break
    for t, (x, y) in zip(tasks, put):
        dot(x, y, t["look"], r)
    x, y = put[-1]
    words = [f"{worst}: solved {one['router'][1]} of {one['runs']},", f"Opus alone {one['opus'][1]}, plain Sonnet {one['sonnet'][1]}"] if worst else []
    if worst:
        chart.line(x, y - r - 2, x, 132, "lnm")
    for at, line in enumerate(words):
        chart.rect(W - PAD - 8.1 * max(map(len, words)), 96 + 20 * at - 15, 8.1 * max(map(len, words)), 21, "bare")
        chart.text(W - PAD, 96 + 20 * at, line, "ink", 15, "end")
    chart.height = base + 40
    groups_ = [f"the {c[name]['tasks']} that {words}" + " cost" * (not at) + f" {less(c[name]['ratio'])}" + " on average" * (not at)
               for at, (name, words) in enumerate((name, words) for name, words in (("always", f"{went(c)} every time"), ("never", "stayed on Opus"), ("some", "did both")) if c[name]["tasks"])]
    alone = f" {worst} {'went to Sonnet and ' * (one['ran_on'] == 'sonnet ' + str(one['runs']))}was solved in {one['router'][1]} of {one['runs']} runs, on Opus alone in {one['opus'][1]} and on plain Sonnet in {one['sonnet'][1]}." if worst else ""
    return chart, f"Dot chart of all {c['tasks']} tasks by their cost with Model Router, against Opus alone. T{joined(groups_)[1:]}.{alone}"


CHARTS = {"saving": draw_saving, "bill": draw_bill, "why": draw_why, "tasks": draw_tasks}


def picture(file: str, chart: Chart, alt: str, page: str) -> str:
    folder = "docs/assets" if page == "README.md" else "assets"
    of = f'<source media="(prefers-color-scheme: dark)" srcset="{folder}/{file}-dark.svg">'
    if page.endswith(".html"):
        return f'<picture>{of}<img src="{folder}/{file}-light.svg" width="{W}" height="{chart.height:g}" alt="{attr(alt)}"></picture>'
    return f'<p align="center">\n  <picture>\n    {of}\n    <img src="{folder}/{file}-light.svg" width="560" alt="{attr(alt)}">\n  </picture>\n</p>'


# ---------------------------------------------------------------- fill

MARK, BLOCK = re.compile(r"(<!--f ([\w-]+)-->)(.*?)(<!--/f-->)"), re.compile(r"(<!--block ([\w-]+)-->\n).*?(<!--/block-->)", re.S)


def own_part(page: str, text: str, version: str) -> tuple:
    """What stands before the part of a page that tells of this round, that part, and what stands after it. An older release in the changelog keeps its figures."""
    if page != "CHANGELOG.md":
        return "", text, ""
    before, found, rest = text.partition(f"\n## {version} - ")
    end = rest.find("\n## ")
    return (before + found, rest[:end], rest[end:]) if found and end > 0 else (text, "", "")


def fill(page: str, text: str, figures: dict, blocks: dict) -> str:
    def known(name: str, among: dict) -> str:
        if name not in among:
            raise SystemExit(f"{page}: no figure is named {name}")
        return among[name]
    start = re.search(r"^[ \t]*(?:[-*>] |\d+\. )?<!--f .*$", text, re.M)
    if start and page.endswith(".md"):
        raise SystemExit(f"{page}: a line starts with a mark, and GitHub then shows its Markdown as it is typed. Put a word before it: {start[0][:80]}")
    if page.endswith(".html"):
        figures = {name: re.sub(r"`([^`]+)`", r"<code>\1</code>", value) for name, value in figures.items()}
    text = MARK.sub(lambda m: m[1] + known(m[2], figures) + m[4], text)
    return BLOCK.sub(lambda m: f"{m[1]}\n{known(m[2], blocks)}\n\n{m[3]}", text)


def without_questions(text: str) -> str:
    """The site without its questions, which docs_assets.py writes from docs/FAQ.md."""
    return re.sub(r"<!-- FAQ, written by .*?<!-- End of FAQ\. -->", " ", text, flags=re.S)


def by_hand(page: str, text: str, figures: dict) -> list:
    """The figures of the round that stand in a page outside the marks, which a new round would leave as they are."""
    text = re.sub(r"<!--.*?-->|\]\([^)]*\)", " ", MARK.sub(" ", BLOCK.sub(" ", without_questions(text))), flags=re.S)
    if page in STRICT or page.startswith("docs/BENCHMARK_"):
        return re.findall(r"\$\d[\d.]*|\b(?!95% )\d+%(?: \w+)?|\b\d+ of (?:the )?\d+|\b\d\.\d\d times", text.split(DOUBTS)[0])
    return [figures[name] for name in LOUD if re.search(rf"(?<!\d){re.escape(figures[name])}(?!\d)", text)]


def old_links(text: str, newest: str) -> list:
    """The pages of rounds before the newest that a line links to beside the newest round's figures. This tool once filled such a page, so it has the block with the rule's words."""
    before = [path.name for path in sorted((ROOT / "docs").glob("BENCHMARK_*.md")) if path.name != Path(newest).name and "<!--block rule-words-->" in path.read_text(encoding="utf-8")]
    lines = [line for line in without_questions(text).splitlines() if any(not mark[1].startswith("fable") for mark in MARK.findall(line))]
    return [name for name in before if any(name in line for line in lines)]


def llms_line(hand: dict, s: dict) -> str:
    """The line on the benchmark in site/llms.txt, which has no comments to put marks in. Its words are in bench/headline.json."""
    line = hand["round"]["words"]["llms"].format(**s) + f" Every task, the rule and what to know before quoting it: https://raw.githubusercontent.com/crisnahine/claude-code-model-router/main/{hand['round']['page']}"
    return line.replace("`", "")  # as that page writes every name


def llms_fable_line(s: dict, page: str) -> str:
    """The line below it, on the round in a Fable session."""
    return (f"- Benchmark in a Fable session: on {s['fable_tasks']} tasks that a command starting agents set off, in a {s['fable']} session, the work cost {s['fable_medium']} per task with Model Router at medium effort (95% range {s['fable_medium_range']}) and {s['fable_xhigh']} at xhigh ({s['fable_xhigh_range']}), as installed and with no option changed. "
            f"Without the plugin the agents ran on Fable too, and with it on Opus and Sonnet. With Model Router at xhigh the work cost {s['fable_cross']} as much as without it at medium (95% range {s['fable_cross_range']}). A plain {s['opus']} session solved the same tasks for less than a Fable session with Model Router, so the round doesn't show that they need Fable. That was in {s['fable_month']}, with an earlier version of the plugin. "
            f"What to know before quoting it: https://raw.githubusercontent.com/crisnahine/claude-code-model-router/main/{page}")


def llms_agents_line(hand: dict, s: dict) -> str:
    """The line on the newest round of work with agents. Its words are in bench/headline.json."""
    return hand["agents"]["words"]["llms"].format(**s) + f" What to know before quoting it: https://raw.githubusercontent.com/crisnahine/claude-code-model-router/main/{hand['agents']['page']}"


# ---------------------------------------------------------------- write

def dump(value, pad: str = "") -> str:
    """JSON with each part on one line where it fits there."""
    line = json.dumps(value, ensure_ascii=False)
    if len(pad) + len(line) <= 160 or not value or not isinstance(value, (dict, list)):
        return line
    rows = [f"{json.dumps(k, ensure_ascii=False)}: {dump(v, pad + '  ')}" for k, v in value.items()] if isinstance(value, dict) else [dump(v, pad + "  ") for v in value]
    first, last = "{}" if isinstance(value, dict) else "[]"
    return f"{first}\n" + ",\n".join(f"{pad}  {row}" for row in rows) + f"\n{pad}{last}"


def build() -> tuple:
    """The files to write, by path, and what is wrong."""
    read = lambda path: (ROOT / path).read_text(encoding="utf-8")  # noqa: E731
    book = json.loads(read(BOOK))
    hand, version = book["hand"], book["hand"]["round"]["version"]
    charts = f"bench-{Path(hand['round']['page']).stem.split('_', 1)[1]}"  # by the page and not by the version, so that a second round of one version leaves the first one's charts alone
    c = count(hand)
    s = said(hand, c)
    drawn = {name: draw(hand, c) for name, draw in CHARTS.items()}
    want = {BOOK: dump({"about": book["about"], "hand": hand, "said": s, "counted": c}) + "\n",
            **{f"docs/assets/{charts}-{name}-{theme}.svg": chart.svg(theme, alt) for name, (chart, alt) in drawn.items() for theme in INKS}}
    tables = {"requests": requests_table(hand, c), "sides": sides_table(hand, c), "results": results_table(hand, c), "by-kind": kinds_table(hand, c), "every-task": tasks_table(hand, c), "conditions": rule_table(c)}
    wrong = [f"no longer true, so rewrite it on the pages and in {BOOK}: {words}" for words in untrue(hand, c)]
    for page in (*STRICT, *LOOSE, hand["round"]["page"]):
        blocks = {**{f"chart-{name}": picture(f"{charts}-{name}", chart, alt, page) for name, (chart, alt) in drawn.items()}, **tables, "links": links(hand, page), "recount": f"```bash\n{command(hand)}\n```",
                  "rule-words": "```text\n" + "\n".join("\n".join(textwrap.wrap(line, 92)) for line in c["rule_says"]) + "\n```", "site-requests": html_table(tables["requests"]), "site-sides": html_table(tables["sides"])}
        before, part, after = own_part(page, read(page), version)
        if page == "site/llms.txt":
            for start, line in (("- Benchmark: ", llms_line(hand, s)), ("- Benchmark in a Fable session: ", llms_fable_line(s, hand["fable"]["page"])), ("- Benchmark of work with agents: ", llms_agents_line(hand, s))):
                part, found = re.subn(rf"(?m)^{start}.*$", lambda m: line, part)
                wrong += [] if found == 1 else [f"{page}: it needs one line that starts with `{start}`"]
        else:
            wrong += [f"{page}: typed by hand, so put it between marks: {figure}" for figure in by_hand(page, part, s)]
            if page == "README.md" and command(hand) not in part:  # it stands there among other commands, where no mark can
                wrong.append(f"{page}: its command counts a round before the newest, so write {command(hand)}")
            if page != hand["round"]["page"]:
                wrong += [f"{page}: a line has the newest round's figures and a link to {name}, the page of a round before it" for name in old_links(part, hand["round"]["page"])]
        want[page] = before + fill(page, part, s, blocks) + after
    return want, wrong


def main(argv: list) -> int:
    if argv not in ([], ["--check"]):
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        want, wrong = build()
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        print(f"can't read the pages or the records of a round: {exc}", file=sys.stderr)
        return 1
    for path, text in want.items():
        target = ROOT / path
        if not target.is_file() or target.read_text(encoding="utf-8") != text:
            if argv:
                wrong.append(f"{path}: out of date, run python3 tools/headline.py")
            else:
                target.write_bytes(text.encode("utf-8"))
                print(f"wrote {path}")
    # These two write pages of their own, with figures from the files above.
    sys.path.insert(0, str(ROOT / "bench"))
    import analyze
    import docs_assets
    with contextlib.redirect_stderr(io.StringIO()) as err:
        rows = [str(ROOT / "bench/results" / name) for name in ("*.jsonl", "limited/*.jsonl")]
        failed = [analyze.main([*rows, "--out", str(ROOT / "docs/BENCHMARKS.md"), *argv]), docs_assets.main(argv)]
    wrong += err.getvalue().splitlines() if any(failed) else []
    print("\n".join(wrong) or "every figure and every sentence on them holds", file=sys.stderr if wrong else sys.stdout)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
