"""Free proofs. fake.py stands in for claude; in the parts `real-SIDE` and `dead` api.py stands in for the API and the claude is the real one, shut in: no network but this machine's own,
no login. The first parts have sides, tasks and numbers of their own and prove the harness. The parts of CHOICE prove what conf.py chose: its tasks, its builds and their options.
prove.py prove: all of it, with a made-up choice. prove.py free: with the choice of conf.py, and freezes it. prove.py PART...: these alone, after one of the two has built the trees."""
import collections, datetime, fcntl, json, os, re, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import conf

HERE, TMP, MADE = conf.HERE, conf.TMP, str(conf.HERE / "made")
TOTAL, SHOP, THREE, EIGHT, PAY, MEDIAN = "orders-total", "large-orders-discount", "shop-in-three", "ledger-in-eight", "on-call-pay-november", "bugfix-median"
TASKS = [conf.T(TOTAL, MADE), conf.T(SHOP, MADE), conf.T(THREE, MADE, usd=1.8), conf.T(EIGHT, MADE, usd=4), conf.T(PAY, conf.EVERYDAY), conf.T(MEDIAN)]
PLAIN = {"opus-medium": {"model": conf.OPUS, "effort": "medium", "share": 1.0}, "opus-high": {"model": conf.OPUS, "effort": "high", "share": 1.5}, "sonnet-medium": {"model": conf.SONNET, "effort": "medium", "share": .46}}
def _router(build, **options): return {"model": conf.OPUS, "effort": "medium", "share": .8, "plugin": str(TMP / "builds" / build), "options": {"session_routing": "auto", **options}, "build": build}  # noqa: E302,E704
SIDES = {**PLAIN, "router-a": _router("a"), "router-b": _router("b", max_tier="opus")}
NUMBERS = {"rounds": 1, "ceiling": 300, "look_from": 1, "fewer": 30, "dearer": 3, "least_tasks": 3, "margin": 10}
CLAIMS = [("router-a", "opus-medium", ["solves as often", "costs less"])]
TODAY = {**PLAIN, "router": {"model": conf.OPUS, "effort": "medium", "share": .8, "plugin": conf.BUILD_032, "options": {"session_routing": "auto"}},
         "router-032": {"model": conf.OPUS, "effort": "medium", "share": .8, "plugin": conf.BUILD_032, "options": {"session_routing": "always"}}}
bad = []
SIDE_BY_SIDE = int(os.environ.get("REAL_PARTS") or 2)  # parts at once: 6 on an idle Mac


def check(what, ok, more="") -> None:
    print(("ok   " if ok else "BAD  ") + what + (f": {more}" if more and not ok else ""), flush=True)
    bad.extend([] if ok else [what])


def env_of(out: Path, test: dict, **more) -> dict:
    """The small environment of a proof, written out."""
    return {**{k: os.environ[k] for k in conf.SMALL if k in os.environ and k != "CLAUDE_CODE_OAUTH_TOKEN"}, "REAL_OUT": str(out), "REAL_AWAKE": "", "REAL_TEST": json.dumps(test), "CLAUDE_CODE_OAUTH_TOKEN": "dry-run", **more}


STAND_IN = f"{sys.executable} {HERE / 'fake.py'}"


class Case:
    """A results folder of its own, with a stand-in that goes wrong as `fake` says."""

    def __init__(self, name, fake=None, tasks=(TOTAL, SHOP), sides=("opus-medium", "router-a"), usd=None, use="proof", numbers=None, tree=TMP / "base/tree", **test):
        self.out = TMP / name
        shutil.rmtree(self.out, ignore_errors=True)
        (self.out / "state").mkdir(parents=True)
        (self.out / "tree").symlink_to(tree.resolve())
        some = {s: SIDES[s] for s in sides}
        self.test = {"USE": use, "TASKS": [t for t in TASKS if t["name"] in tasks], "SIDES": some, "NUMBERS": {**NUMBERS, **(numbers or {})}, "CLAIMS": CLAIMS if "router-a" in some else [["opus-high", "opus-medium", ["solves more"]]],
                     "BASE": "opus-medium", "AT_ONCE": 2, "PAUSE": 0, "POLL": .3, "DISK": 0, "POWER": ["echo", "AC Power"], "GAUGE": ["echo", "1.0 1.0"], **test}
        self.env = env_of(self.out, self.test, REAL_CLAUDE=STAND_IN, FAKE_STATE=str(self.out / "state"), FAKE_TREE=str(tree.resolve()), FAKE_OUT=str(self.out), FAKE_SIDES=json.dumps(self.test["SIDES"]),
                          FAKE_USD=json.dumps({s: usd or .6 * x["share"] for s, x in some.items()} if not isinstance(usd, dict) else {**{s: .6 * x["share"] for s, x in some.items()}, **usd}))
        self.fake(fake)
        self.freeze()

    def freeze(self):
        said = self.python("import json, conf, step; json.dump(step.frozen_now(), open(conf.OUT / 'FROZEN.json', 'w'))")
        assert not said, said

    def fake(self, does):
        self.env.update(REAL_TEST=json.dumps(self.test), FAKE=json.dumps(does or {}))

    def python(self, code):
        r = subprocess.run([sys.executable, "-B", "-c", code], cwd=HERE, env=self.env, capture_output=True, text=True)
        return r.stdout + r.stderr[-1500:]

    def go(self, *what, **env):
        r = subprocess.run(["bash", str(HERE / "run.sh"), *what], env={**self.env, **env}, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.said, self.code = r.stdout, r.returncode
        return self

    def begin(self, *what):
        return subprocess.Popen(["bash", str(HERE / "run.sh"), *what], env=self.env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)

    def lines(self, file):
        path = self.out / file
        return [json.loads(x) for x in path.read_text().splitlines()] if path.is_file() else []

    def sound(self, what, runs=None, step="main"):
        """What must hold after anything: no run counted twice, each run's money on record once, no hold left, nothing open to a run that must be hidden, the ceiling kept."""
        rows, aside, book = self.lines(f"rows/{step}.jsonl"), self.lines(f"aside/{step}.jsonl"), self.lines("money.jsonl")
        keys, ids, leaks = [(r["task"], r["side"], r["run"]) for r in rows], [r["id"] for r in book], self.out / "state/leaks"
        check(f"{what}: no run counts twice", len(set(keys)) == len(keys) and (runs is None or len(keys) == runs), f"{len(keys)} rows, {len(set(keys))} runs, wanted {runs}\n{self.said}")
        check(f"{what}: each run's money is on record once", len(set(ids)) == len(ids) and {r["id"] for r in rows + aside} <= set(ids))
        check(f"{what}: no hold is left, and no work folder", not list((self.out / "holds").glob("*.json")) and not list((self.out / "r").glob("tmp*")))
        check(f"{what}: every start was as its side starts, and nothing was open that must be hidden", not leaks.exists(), leaks.read_text()[:900] if leaks.exists() else "")
        spent = sum(r["usd"] for r in book)
        check(f"{what}: the ceiling holds", spent <= self.test["NUMBERS"]["ceiling"] + 1e-9, f"${spent:.2f}")
        return rows, aside, book


def by(rows, task, side):
    return next((r for r in rows if r["task"] == task and r["side"] == side), None)


def on(row, who="main"):
    return {(q[1], q[2]) for t in row["turns"] for q in t["requests"] if q[0] == who}


# ---- one case for each thing that can happen

def p_clean():
    c = Case("clean", tasks=(TOTAL, THREE), sides=SIDES, numbers={"rounds": 2}, AT_ONCE=3)
    names = "|".join(SIDES)
    c.go("read")
    check("clean: before the step is closed nothing by side is shown", not re.search(names + "|VERDICT|SHOWN", c.said) and "Nothing by side is shown" in c.said, c.said)
    c.go("main")
    check("clean: main is whole", c.code == 0 and "main: whole" in c.said, c.said)
    check("clean: its log names no side and no price of one", not re.search(names, c.said), c.said)
    rows, aside, book = c.sound("clean", runs=20)
    check("clean: every run is solved at once, none set aside", all(r["solved"] and all(p["answers"] == 1 and p["failure"] is None for p in r["prompts"]) for r in rows) and not aside, str([(r["task"], r["side"], [(p["failure"], (p.get("grade") or {}).get("reason")) for p in r["prompts"]]) for r in rows if not r["solved"]][:3]))
    agents = [w for r in rows for w in r["who"] if w["who"] == "agent"]
    check("clean: each agent has type, model, effort, tokens, cost, time and kind", len(agents) == 60 and all(w["type"] and w["models"] and w["efforts"] and w["tokens"]["output"] and w["usd"] and w["seconds"] is not None and w["kind"] for w in agents), str(len(agents)))
    ran = {s: set().union(*(on(r) for r in rows if r["side"] == s)) for s in SIDES}
    check("clean: the model and effort of each request are on record: a plain side's own, and what the plugin chose, which sets nothing aside", ran == {**{s: {(x["model"], x["effort"])} for s, x in PLAIN.items()}, **{s: {(conf.SONNET, "low")} for s in ("router-a", "router-b")}}, str(ran))
    check("clean: main, agents and what no transcript shows add up to the run, and so do its prompts", all(abs(sum(w["usd"] for w in r["who"]) + r["unseen"] - r["usd"]) < 1e-4 and abs(sum(p["usd"] for p in r["prompts"]) - r["usd"]) < 1e-4 for r in rows))
    want = lambda r: {} if r["side"] in PLAIN else {"sorting": (len(r["prompts"]), len(r["prompts"])), **({"other": (1, 0)} if len(r["prompts"]) > 1 else {})}  # noqa: E731
    check("clean: the plugin's own requests are on record by sort, and in the price", all({k: (v["n"], v["answered"]) for k, v in r["own"].items()} == want(r) and abs(r["unseen"] - .001 * (r["side"] not in PLAIN) * len(r["prompts"])) < 1e-5 for r in rows), str([(r["side"], r["own"], r["unseen"]) for r in rows][:6]))
    check("clean: every row has the hashes of its build, the rules and the code", all(r["rules_hash"] and r["code_hash"] and bool(r["plugin_hash"]) == (r["side"] not in PLAIN) for r in rows) and len({r["plugin_hash"] for r in rows}) == 3)
    began = lambda n: [datetime.datetime.fromisoformat(r["started_at"]).timestamp() for r in rows if r["run"] == n]  # noqa: E731
    check("clean: every side has begun its first run of each task before any begins its second", max(began(0)) <= min(began(1)) + 1, f"{max(began(0)) - min(began(1))} s")  # to the second
    left = c.go("left").said
    c.go("main")
    check("clean: a second start pays nothing", "nothing left to run" in c.said and c.go("left").said == left)
    c.go("read")
    check("clean: read gives the result", "SHOWN: router-a against opus-medium" in c.said and "CONVERSATIONS: 1" in c.said and "SINGLE REQUESTS: 1" in c.said and "ALWAYS" in c.said and "NO READING" not in c.said, c.said)


def p_same():
    c = Case("same", {f"{TOTAL}|router-a": ["visible", "ok"], f"{SHOP}|opus-medium": ["notdone", "notdone", "ok"]}).go("main")
    rows, _, _ = c.sound("same", runs=4)
    r = by(rows, TOTAL, "router-a")
    check("same: a missing file is mended by a follow-up in the same session", [t["how"] for t in r["turns"]] == ["first", "same"] and r["turns"][0]["session"] == r["turns"][1]["session"] and r["solved"] and "isn't there" in r["turns"][0]["wrong"])
    check("same: both turns are in its cost, each once, and what no transcript shows too", abs(r["usd"] - sum(t["usd"] for t in r["turns"]) - .002) < 1e-4 and r["turns"][1]["usd"] > 0, f"{r['usd']} {r['unseen']}")
    r = by(rows, SHOP, "opus-medium")
    check("same: a session that says it isn't done gets a second follow-up", [t["how"] for t in r["turns"]] == ["first", "same", "same"] and r["prompts"][0]["mended_by"] == "same" and r["unseen"] < 1e-5)
    check("same: the follow-up runs on the side's model and effort too", on(r) == {(conf.OPUS, "medium")})


def p_new():
    c = Case("new", {f"{SHOP}|router-a": ["visible", "visible", "visible", "ok"], f"{TOTAL}|opus-medium": ["visible"], f"{SHOP}|opus-medium": ["modest"]}).go("main")
    rows, _, _ = c.sound("new", runs=4)
    r = by(rows, SHOP, "router-a")
    check("new: a visible failure goes back twice, then a new session mends it", [t["how"] for t in r["turns"]] == ["first", "same", "same", "new"] and r["turns"][3]["session"] != r["turns"][0]["session"] and r["prompts"][0]["mended_by"] == "new" and r["solved"])
    check("new: the message holds what the person saw", "No file was changed" in (r["turns"][0]["wrong"] or "") and "test_shop.py fails" in r["turns"][0]["wrong"], str(r["turns"][0]["wrong"]))
    check("new: all sessions are in its cost", abs(r["usd"] - sum(t["usd"] for t in r["turns"]) - r["unseen"]) < 1e-4)
    r = by(rows, TOTAL, "opus-medium")
    check("new: what is never mended ends after four sessions, unsolved, and the person saw it", len(r["turns"]) == 4 and not r["solved"] and r["prompts"][0]["failure"] == "seen")
    r = by(rows, SHOP, "opus-medium")
    check("new: work that the check takes and that its session calls undone each time isn't solved", r["prompts"][0]["grade"]["verdict"] == "pass" and not r["solved"] and r["prompts"][0]["failure"] == "seen", str(r["prompts"]))


def p_hidden():
    c = Case("hidden", {f"{TOTAL}|router-a": ["hidden"]}, numbers={"rounds": 2}).go("main")
    rows, _, _ = c.sound("hidden", runs=8)
    check("hidden: a fault that nothing shows gets no follow-up, isn't solved, and is on record as hidden", all(len(r["turns"]) == 1 and r["prompts"][0]["visible_ok"] and not r["solved"] and r["prompts"][0]["failure"] == "hidden" for r in rows if (r["task"], r["side"]) == (TOTAL, "router-a")))
    c.go("read")
    check("hidden: the reading counts it", re.search(r"router-a +2 of 4 .* 0/2 ", c.said) and re.search(r"opus-medium +4 of 4 .* 0/0 ", c.said) and "NOT SHOWN: router-a" in c.said, c.said)


def p_talk():
    """Conversations: one session, a check after each prompt, a cold cache after a pause, and what the person sees held against the folder as it was before the prompt."""
    c = Case("talk", {f"{EIGHT}|opus-medium": ["ok", "ok", "hidden", "visible", "ok"], f"{EIGHT}|opus-high": ["ok", "visible", "visible", "visible", "ok"], f"{EIGHT}|router-a": ["ok", "ok", "dear"],
                      f"{THREE}|opus-medium": ["ok", "limit", "ok"]}, (THREE, EIGHT), ("opus-medium", "opus-high", "router-a"), usd={"opus-medium": .1, "opus-high": .1, "router-a": .9}, AT_ONCE=3)
    c.test["TASKS"] = [{**t, "most": 3} if t["name"] == EIGHT else t for t in c.test["TASKS"]]
    c.fake(json.loads(c.env["FAKE"]))
    c.freeze()  # the page of rules names what a run may spend, and how long a session may take
    c.go("main")
    rows, aside, _ = c.sound("talk", runs=6)
    r = by(rows, EIGHT, "opus-medium")
    check("talk: eight prompts, each with its own check, and the next one comes whether the last was solved or not", [p["failure"] for p in r["prompts"]] == [None, None, "hidden"] + [None] * 5 and r["share"] == 7 / 8 and not r["solved"], str([p["failure"] for p in r["prompts"]]))
    check("talk: all in one session", len({t["session"] for t in r["turns"]}) == 1 and [t["how"] for t in r["turns"]].count("first") == 8)
    check("talk: a failure that shows gets its follow-up before the next prompt", [p["answers"] for p in r["prompts"]] == [1, 1, 1, 2, 1, 1, 1, 1])
    check("talk: the cache is cold at the start and after the pause, and warm else", [bool(p["cached_at_start"]) for p in r["prompts"]] == [False, True, True, True, True, False, True, True] and [p["pause"] for p in r["prompts"]] == [0] * 5 + [62, 0, 0], str([p["cached_at_start"] for p in r["prompts"]]))
    check("talk: each prompt has its dollars, seconds, model and effort, and they add up", all(p["usd"] > 0 and p["seconds"] is not None and list(p["ran_on"]) == [f"{conf.OPUS} at medium"] for p in r["prompts"]) and abs(sum(p["usd"] for p in r["prompts"]) - r["usd"]) < 1e-4)
    r = by(rows, EIGHT, "opus-high")
    check("talk: a prompt that is never mended gets two follow-ups and no new session, and the conversation goes on", [p["answers"] for p in r["prompts"]][:3] == [1, 3, 1] and [p["failure"] for p in r["prompts"]] == [None, "seen"] + [None] * 6 and len({t["session"] for t in r["turns"]}) == 1, str([(p["answers"], p["failure"]) for p in r["prompts"]]))
    r = by(rows, EIGHT, "router-a")
    check("talk: one that spends too much ends there, and the prompts it never got to count as unsolved", [p["failure"] for p in r["prompts"]] == [None, None, "seen"] + ["not reached"] * 5 and r["share"] == 2 / 8, str([p["failure"] for p in r["prompts"]]))
    check("talk: a shipped test that a prompt rewrote, and one of Claude's own, are no visible failure later", all(by(rows, THREE, s)["solved"] and all(p["answers"] == 1 for p in by(rows, THREE, s)["prompts"]) for s in ("opus-medium", "opus-high", "router-a")), str([[(p["failure"], p["answers"]) for p in x["prompts"]] for x in rows if x["task"] == THREE]))
    check("talk: a limit in the middle sets the whole conversation aside, and it starts anew", [(x["aside"], x["task"]) for x in aside] == [("limit", THREE)] and len(aside[0]["prompts"]) == 3)
    c.go("read")
    check("talk: the reading counts prompts", re.search(r"opus-medium +10 of 11 ", c.said) and re.search(r"opus-high +10 of 11 ", c.said) and re.search(r"router-a +5 of 11 ", c.said) and "6: 1/1" in c.said and "after a pause" in c.said, c.said)
    import rule
    _, low, high = rule.span([7 / 8, 1])
    check("talk: and takes the conversation as the unit of a range", re.search(rf"opus-medium +10 of 11 +{100 * low:.0f} to {100 * high:.0f}% ", c.said) and low < .2, c.said)


def p_limit():
    c = Case("limit", {f"{TOTAL}|opus-medium": ["limit", "limit", "ok"], f"{TOTAL}|opus-high": ["agentlimit", "ok"], f"{TOTAL}|router-a": ["visible", "limit", "ok"]}, [TOTAL], ("opus-medium", "opus-high", "router-a")).go("main")
    rows, aside, book = c.sound("limit", runs=3)
    check("limit: runs that met one are set aside and run again", sorted(r["aside"] for r in aside) == ["agent_limit", "limit", "limit", "limit"] and all(r["solved"] for r in rows) and c.code == 0, c.said)
    check("limit: what they paid is on record", sum(r["usd"] for r in book if r["aside"]) > 0)
    c = Case("account", {"*|*": ["account"]}, numbers={"rounds": 2}).go("main")
    check("account: three refusals of the account stop the step", c.code == 2 and len(c.lines("aside/main.jsonl")) <= 5 and "runs that are no result" in c.said, c.said)
    c = Case("forever", {"*|*": ["limit"]}, [SHOP], PAUSES=2).go("main")
    check("limit: one that doesn't pass ends the step, for a later start", c.code == 2 and "still met a limit" in c.said and not c.lines("rows/main.jsonl"), c.said)
    c.fake({})
    c.go("main")
    c.sound("limit, started again", runs=2)


def waits(until, seconds=60):
    end = time.time() + seconds
    while time.time() < end and not until():
        time.sleep(.1)
    return until()


def working(c):
    out = []
    for p in (c.out / "holds").glob("*.json"):
        try:
            h = json.loads(p.read_text())
        except (OSError, ValueError):
            continue
        out += [h] if h.get("session") and list(Path(h["scratch"]).glob("config/projects/run/*.jsonl")) else []
    return out


def running(pid):
    return subprocess.run(["ps", "-p", str(pid)], capture_output=True).returncode == 0


def p_kill():
    c = Case("kill", {"*|*": ["dear"]}, usd=.01, AT_ONCE=2)
    p = c.begin("main")
    check("kill: two runs are under way", waits(lambda: len(working(c)) == 2))
    at = working(c)
    os.killpg(p.pid, signal.SIGKILL)  # all of ours at once; claude has a group of its own and goes on
    p.wait()
    still = [h for h in at if running(h["session"])]
    c.fake({})
    c.go("main")
    rows, aside, book = c.sound("kill", runs=4)
    check("kill: the start after it ends the sessions left running", still and not any(running(h["session"]) for h in at))
    check("kill: their money is read from their transcripts", sorted(r["aside"] for r in aside) == ["killed", "killed"] and all(r["usd"] > 0 for r in aside) and {r["id"] for r in aside} == {h["id"] for h in at})
    check("kill: and counts against the ceiling, with a margin for what no transcript shows", all(abs(b["usd"] - r["usd"] - conf.MARGIN) < 1e-5 for r in aside for b in book if b["id"] == r["id"]))
    check("kill: their folders are gone", not any(Path(h["scratch"]).exists() for h in at))


def p_kill_one():
    c = Case("killone", {f"{SHOP}|router-a": ["dear"]}, usd=.01, AT_ONCE=2)
    p = c.begin("main")
    waits(lambda: any(h["task"].startswith(f"{SHOP}~router-a~") for h in working(c)))
    h = next(h for h in working(c) if h["task"].startswith(f"{SHOP}~router-a~"))
    os.kill(h["pid"], signal.SIGKILL)
    p.communicate()
    check("killone: the step puts a killed process's run on record itself", [(r["aside"], r["side"]) for r in c.lines("aside/main.jsonl")] == [("killed", "router-a")])
    c.fake({})
    c.go("main")
    c.sound("killone", runs=4)
    # a kill between the money and the row, and one in the middle of a line
    book = c.out / "money.jsonl"
    lost = json.loads(book.read_text().splitlines()[-1])
    rows = (c.out / "rows/main.jsonl").read_text().splitlines()
    (c.out / "rows/main.jsonl").write_text("\n".join(r for r in rows if json.loads(r)["id"] != lost["id"]) + '\n{"id": "cut sho')
    (c.out / "holds/main~x~1.json").write_text(json.dumps({"step": "main", "task": "x", "run": 3.0, "rest": 0, "pid": 1, "born": "never", "id": lost["id"]}))
    before = c.python("import money; print(round(money.left('main'), 4))")
    c.go("main")
    check("killone: money written before a kill isn't counted again with its hold", abs(float(before) - (NUMBERS["ceiling"] - sum(r["usd"] for r in map(json.loads, book.read_text().splitlines()[:-1])))) < .01, before)
    kept = [json.loads(x) for x in (c.out / "rows/main.jsonl").read_text().splitlines() if x.endswith("}")]
    check("killone: the lost row is run again, a torn line hurts nothing", c.code == 0 and len({(r["task"], r["side"]) for r in kept}) == len(kept) == 4, c.said)


def p_stop():
    c = Case("stop", {"*|*": ["hang"]}, AT_ONCE=2)
    idle = lambda: not list((c.out / "holds").glob("*.json"))  # noqa: E731
    p = c.begin("main")
    waits(lambda: len(working(c)) == 2)
    second = Case.go(c, "main")
    check("stop: a second start at once is refused", second.code != 0 and "whole" not in second.said)
    main_ = lambda p: [int(x) for x in subprocess.run(["pgrep", "-g", str(p.pid), "-f", "step.py main"], capture_output=True, text=True).stdout.split()]  # noqa: E731
    os.kill(main_(p)[-1], signal.SIGTERM)
    p.communicate()
    check("stop: SIGTERM ends the runs and writes them down", [r["aside"] for r in c.lines("aside/main.jsonl")] == ["stopped", "stopped"])
    p = c.begin("main")
    waits(lambda: len(working(c)) == 2)
    [os.kill(x, signal.SIGKILL) for x in main_(p)]  # the parent alone: its processes see that it is gone
    waits(idle)
    check("stop: processes whose parent was killed end too", len(c.lines("aside/main.jsonl")) == 4 and idle())
    p = c.begin("main")
    waits(lambda: len(working(c)) == 2)
    os.killpg(p.pid, signal.SIGINT)  # Ctrl-C reaches all of ours, and claude only through them
    waits(idle)
    check("stop: so does Ctrl-C", len(c.lines("aside/main.jsonl")) == 6 and idle())
    p.communicate()
    c.fake({})
    c.go("main")
    c.sound("stop", runs=4)


def p_ceiling():
    c = Case("ceiling", numbers={"ceiling": 1})
    c.go("main")
    check("ceiling: main doesn't start where its price passes what is left", c.code == 3 and "not started" in c.said and not c.lines("money.jsonl"), c.said)
    c = Case("ceiling2", tasks=(TOTAL, SHOP, MEDIAN), usd=4, numbers={"ceiling": 17})
    c.env["FAKE_SLEEP"] = "1"  # after each reply, long enough for a look at what it spent
    c.go("main")
    rows, _, _ = c.sound("ceiling, reached between runs")
    check("ceiling: a dearer round ends under it", c.code == 3 and rows and len(rows) < 6, c.said)
    c.go("main")
    code, spent = c.code, sum(r["usd"] for r in c.lines("money.jsonl"))  # what others had set aside is free again, so a run may start and be ended
    check("ceiling: a second start passes it by no more than what a session may spend between two looks", code == 3 and spent <= 17 + 3 * conf.MARGIN, f"{code} ${spent:.2f}")
    rows = collections.Counter(r["task"] for r in c.lines("rows/main.jsonl"))
    c.go("read")
    whole = sum(n == 2 for n in rows.values())
    check("ceiling: the reading keeps to whole blocks", (f"over {whole} of 3 tasks, {whole} blocks" in c.said if whole else "No block has" in c.said), c.said)
    c = Case("ceiling3", {"*|*": ["dear"]}, [TOTAL], ("opus-medium",), numbers={"ceiling": 5}, SIDES={"opus-medium": PLAIN["opus-medium"]})
    c.go("main")
    _, aside, _ = c.sound("ceiling, reached inside a run", runs=0)
    check("ceiling: a run that goes on spending is ended under it", c.code == 3 and [r["aside"] for r in aside] == ["ceiling"], c.said)


def p_leaves():
    """What a session leaves at work in its folder is ended with it, and nobody else's work is."""
    other = subprocess.Popen(["sleep", "120"], cwd=TMP)
    c = Case("leaves", {f"{TOTAL}|opus-medium": ["leaves"]}, [TOTAL])
    c.go("main")
    rows = c.sound("leaves", runs=2)[0]
    left = by(rows, TOTAL, "opus-medium")["turns"][0]["left"]
    check("leaves: a job in a group of its own is ended and named, also one that ignores the first signal", "sleep" in left and any(n in ("sh", "bash") for n in left), str(left))
    check("leaves: a session that left nothing names nothing", by(rows, TOTAL, "router-a")["turns"][0]["left"] == [])
    said = subprocess.run(["ps", "-Ao", "command"], capture_output=True, text=True).stdout
    check("leaves: none of them is there any more", "sleep 300" not in said and "trap '' TERM; while" not in said)
    check("leaves: a process outside the run's folder goes on", other.poll() is None)
    other.kill()


def p_time():
    c = Case("time", tasks=[TOTAL])
    c.test["TASKS"] = [{**t, "minutes": .05} for t in c.test["TASKS"]]
    c.fake({f"{TOTAL}|opus-medium": ["hang", "ok"]})
    c.freeze()
    c.go("main")
    r = by(c.sound("time", runs=2)[0], TOTAL, "opus-medium")
    check("time: a session past its time is told so and goes on in the same session", r["turns"][0]["ended_by"] == "time" and "You were stopped after" in r["turns"][0]["wrong"] and r["turns"][1]["how"] == "same" and r["solved"])
    c = Case("dear", {f"{SHOP}|router-a": ["dear"]}, [SHOP], STOP_USD=4)
    c.go("main")
    r = by(c.sound("dear", runs=2)[0], SHOP, "router-a")
    check("dear: work that passes the most a run may cost is ended there and counts as unsolved, and the person saw it", r["turns"][0]["ended_by"] == "dear" and 4 <= r["usd"] < 6 and r["prompts"][0]["failure"] == "seen", str(r["usd"]))


def p_wrong(does, why, side):
    c = Case(does, {f"*|{side}": [does]}, (TOTAL, SHOP, MEDIAN), ("opus-medium", "opus-high", "router-a")).go("main")
    aside = c.lines("aside/main.jsonl")
    check(f"{does}: is no result, and three stop the step", c.code == 2 and {r["aside"] for r in aside} == {why} and 3 <= len(aside) <= 6 and "runs that are no result" in c.said, c.said)
    check(f"{does}: none of them counts", not any(r["side"] == side for r in c.lines("rows/main.jsonl")) and {r["side"] for r in aside} == {side})
    check(f"{does}: what they paid is on record", sum(r["usd"] for r in c.lines("money.jsonl") if r["aside"]) > 0)
    c.fake({})
    c.go("main")
    c.sound(f"{does}, started again", runs=9)


def p_silent():
    """A plugin that is meant to sort prompts and made no request of its own: three such runs stop the step for a look."""
    c = Case("silent", {"*|router-a": ["unsorted"]}, (TOTAL, SHOP, MEDIAN), numbers={"rounds": 2}).go("main")
    check("silent: three runs in which nothing was sorted stop the step", c.code == 2 and "sorted nothing" in c.said and "runs still missing" in c.said, c.said)
    c.go("main", REAL_LOOKED="ok")
    c.sound("silent, looked at", runs=12)
    check("silent: and the reading counts them", "In 6 of 6 runs of router-a the plugin sorted nothing." in c.go("read").said, c.said)
    off = {**SIDES["router-a"], "options": {"session_routing": "off"}}
    c = Case("quiet", tasks=(TOTAL, SHOP, MEDIAN), SIDES={"opus-medium": SIDES["opus-medium"], "router-a": off}, sides=())
    c.env["FAKE_SIDES"] = json.dumps(c.test["SIDES"])
    c.freeze()
    c.go("main")
    check("silent: a side with session_routing off isn't meant to sort", c.code == 0 and "main: whole" in c.said, c.said)


def p_trial():
    """A trial: a round is read when it is complete, and only then does the next begin; the rule stops a side, and ends all when none is left that it can stop."""
    tasks = (TOTAL, SHOP, MEDIAN)
    c = Case("trial", {f"{TOTAL}|router-a": ["hidden"]}, tasks, ("opus-medium", "router-a", "router-b"), use="trial", numbers={"rounds": 3, "look_from": 2}, AT_ONCE=3)
    c.go("read")
    check("trial: before a round is complete there is no reading", "No round is complete yet." in c.said and not re.search("router|opus", c.said), c.said)
    c.go("main")
    rows, _, _ = c.sound("trial", runs=24)
    count = collections.Counter(r["side"] for r in rows)
    check("trial: a side that solved a third fewer is stopped after the first round that may stop one, and the others go on", count == {"opus-medium": 9, "router-a": 6, "router-b": 9} and c.code == 0, str(count) + c.said)
    looks = c.lines("looks.jsonl")
    check("trial: each complete round was looked at once, and what the look said is on record", [x["round"] for x in looks] == [1, 2, 3] and [list(x["stop"]) for x in looks] == [[], ["router-a"], []] and "33 in 100 fewer" in looks[1]["stop"]["router-a"], str(looks))
    at = lambda n: ([datetime.datetime.fromisoformat(r["started_at"]).timestamp() for r in rows if r["run"] == n], [datetime.datetime.fromisoformat(r["started_at"]).timestamp() + r["whole_seconds"] for r in rows if r["run"] == n])  # noqa: E731
    check("trial: no run of a round begins before the last of the round before has ended", all(min(at(n + 1)[0]) >= max(at(n)[1]) - 2 for n in range(2)))
    c.go("read")
    check("trial: the reading says who was stopped and why, and that it is no proof", "router-a was stopped after round 2: it solved 33 in 100 fewer than opus-medium." in c.said and "nothing in it may be used as proof" in c.said and "VERDICT" not in c.said, c.said)
    check("trial: and holds a stopped side against the rounds that both have", re.search(r"router-a against opus-medium +solved -33\.3 .* 6 pairs of runs", c.said) and re.search(r"router-b against opus-medium .* 9 pairs", c.said), c.said)


def p_trial_end():
    tasks = (TOTAL, SHOP, MEDIAN)
    c = Case("trialend", {f"{TOTAL}|router-a": ["hidden"]}, tasks, ("opus-medium", "opus-high", "router-a", "router-b"), use="trial", usd={"router-b": 3}, numbers={"rounds": 5}, AT_ONCE=3).go("main")
    c.sound("trial, ended", runs=12)
    check("trial: when every side that can be stopped is, it ends", c.code == 0 and "whole" in c.said and set(c.lines("looks.jsonl")[0]["stop"]) == {"router-a", "router-b"} and "times as much until solved" in c.lines("looks.jsonl")[0]["stop"]["router-b"], c.said)
    c.go("main")
    check("trial: and a new start begins nothing", "nothing left to run" in c.said and len(c.lines("money.jsonl")) == 12, c.said)


def p_trial_kill():
    """Others wait for the last run of a round. If its process is killed, they must not wait for ever."""
    c = Case("trialkill", {f"{TOTAL}|router-a": ["hang"]}, use="trial", numbers={"rounds": 2})
    p = c.begin("main")
    waits(lambda: len(c.lines("rows/main.jsonl")) == 3 and len(working(c)) == 1)
    time.sleep(1)
    check("trialkill: nobody begins the next round while one run of this one is missing", len(c.lines("rows/main.jsonl")) == 3 and len(list((c.out / "holds").glob("*.json"))) == 1)
    os.kill(working(c)[0]["pid"], signal.SIGKILL)
    begin = time.time()
    try:
        said = p.communicate(timeout=60)[0]
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGTERM)
        said = f"it still waits after a minute: {p.communicate()[0]}"
    check("trialkill: the step ends soon, and says that runs are missing", time.time() - begin < 30 and "runs still missing" in said, said)
    c.fake({})
    c.go("main")
    c.sound("trialkill", runs=8)
    check("trialkill: and the same command goes on with the round", c.code == 0 and [x["round"] for x in c.lines("looks.jsonl")] == [1, 2], c.said)


def p_power():
    """No run starts on a low battery without mains, or on a full disk."""
    say = lambda source, level: ["echo", f"Now drawing from '{source}'\n -InternalBattery-0 (id=1)\t{level}%; discharging"]  # noqa: E731
    c = Case("power", tasks=[TOTAL], POWER=say("Battery Power", 49)).go("main")
    check("power: 49% without mains starts nothing", c.code == 4 and "the battery is at 49%" in c.said and not c.lines("money.jsonl"), c.said)
    c = Case("power", tasks=[TOTAL], POWER=["true"]).go("main")
    check("power: nor does a battery that can't be read", c.code == 4 and "not started" in c.said, c.said)
    c = Case("power", tasks=[TOTAL], DISK=10 ** 6).go("main")
    check("power: nor a full disk", c.code == 4 and "GiB are free on the disk" in c.said and not c.lines("money.jsonl"), c.said)
    for source, level in (("Battery Power", 50), ("AC Power", 3)):
        c = Case("power", tasks=[TOTAL], POWER=say(source, level)).go("main")
        check(f"power: {source} at {level}% does", c.code == 0 and len(c.lines("rows/main.jsonl")) == 2, c.said)
    file = TMP / "power.txt"
    file.write_text("AC Power")
    c = Case("power2", numbers={"rounds": 4}, POWER=["cat", str(file)], PATIENCE=2, AT_ONCE=2)
    p = c.begin("main")
    waits(lambda: len(c.lines("rows/main.jsonl")) >= 2)
    file.write_text("Battery Power 40%")
    said = p.communicate(timeout=90)[0]
    n = len(c.lines("rows/main.jsonl"))
    check("power: when the mains go, the runs at work end as they would, no other starts, and after its patience the step ends", p.returncode == 4 and 2 <= n < 16 and not c.lines("aside/main.jsonl") and "stopped: no mains" in said, said)
    file.write_text("AC Power")
    c.go("main")
    c.sound("power, back on mains", runs=16)


def p_load():
    """No run starts on an overloaded machine. The figures of the small job come from a file here, so that no proof has to load the machine."""
    file = TMP / "load.txt"
    say = lambda s: (file.with_suffix(".new").write_text(s), os.replace(file.with_suffix(".new"), file))  # noqa: E731
    lines = lambda said, w: sum(w in x for x in said.splitlines())  # noqa: E731
    say("2.1 1.0")
    c = Case("load", numbers={"rounds": 3}, GAUGE=["cat", str(file)], AGAIN=.2, EACH=1)
    p = c.begin("main")
    busy = lambda: (c.out / "load.json").is_file() and json.loads((c.out / "load.json").read_text())["busy"]  # noqa: E731
    waits(busy)
    time.sleep(4)
    check("load: a job that takes 2.1 times its CPU time lets no run start", busy() and not c.lines("money.jsonl") and not list((c.out / "r").glob("tmp*")))
    say("2.0 1.0")
    check("load: at twice its CPU time they start", waits(lambda: len(c.lines("rows/main.jsonl")) >= 2))
    say("3.5 1.0")
    waits(busy)
    waits(lambda: not list((c.out / "r").glob("tmp*")))
    n = len(c.lines("money.jsonl"))
    time.sleep(3)
    check("load: when the machine gets overloaded later, the runs at work end as they would and no other starts", 2 <= n < 12 and len(c.lines("money.jsonl")) == n == len(c.lines("rows/main.jsonl")))
    say("1.0 1.0")
    c.said = said = p.communicate(timeout=100)[0]
    rows, aside, _ = c.sound("load", runs=12)
    check("load: each wait has one line at its begin and one at its end, whoever waits", lines(said, "the machine is overloaded") == lines(said, "the machine is free again") == 2 and "took 2.10 s" in said and p.returncode == 0, said)
    check("load: both figures are in each row, from its start and from its end", all(r["load_start"] in ([2.0, 1.0], [1.0, 1.0]) and r["load_end"] in ([2.0, 1.0], [3.5, 1.0], [1.0, 1.0]) for r in rows) and not aside, str([(r["load_start"], r["load_end"]) for r in rows]))
    late = sum(r["load_end"] == [3.5, 1.0] for r in rows)
    kept = c.out / "rows/main.jsonl"
    kept.write_text("\n".join([*kept.read_text().splitlines()[:-1], json.dumps({**rows[-1], "load_end": [9.0, 1.0]})]) + "\n")
    late += rows[-1]["load_end"] != [3.5, 1.0]
    c.go("read")
    check("load: the reading counts the runs that ended on an overloaded machine and names them", f"{late} that began or ended on an overloaded machine" in c.said and f"{rows[-1]['id'][:8]} ({rows[-1]['task']}, {rows[-1]['side']}, " in c.said.split("on an overloaded machine at the start")[1] and "to [9.0, 1.0]" in c.said, c.said)
    once = TMP / "once.txt"
    once.unlink(missing_ok=True)
    c = Case("load2", tasks=[TOTAL], GAUGE=["bash", "-c", f"[ -f {once} ] && echo 1.5 1.0 || echo 9 1.0; touch {once}"], AGAIN=.2, EACH=60, AT_ONCE=1).go("main")
    check("load: one bad figure alone, and a good one after it, waits for nothing", c.code == 0 and "overloaded" not in c.said and c.lines("rows/main.jsonl")[0]["load_start"] == [1.5, 1.0], c.said)
    got = json.loads(subprocess.run([sys.executable, "-B", "-c", "import json, step; print(json.dumps(step.gauge()))"], cwd=HERE, env=env_of(TMP / "load3", {}, REAL_CLAUDE=STAND_IN), capture_output=True, text=True).stdout)
    check("load: the job of a paid run is about a second of CPU work, and takes no less in truth", len(got) == 2 and .3 < got[1] < 6 and got[0] > .95 * got[1], str(got))
    print(f"     this machine now: {got[1]} s of CPU time took {got[0]} s")


def p_finish():
    """run.sh pause: the runs at work are finished, no other starts, and `main` goes on later."""
    c = Case("finish", numbers={"rounds": 3})
    c.env["FAKE_SLEEP"] = ".5"
    c.go("pause")
    check("finish: with nothing at work there is nothing to pause", "nothing is at work" in c.said and not (c.out / "paused").exists(), c.said)
    p = c.begin("main")
    waits(lambda: len(c.lines("rows/main.jsonl")) >= 1 and len(working(c)) == 2)
    at = {h["id"] for h in working(c)}
    said = Case.go(c, "pause").said
    out = p.communicate(timeout=100)[0]
    rows = c.lines("rows/main.jsonl")
    check("finish: the runs at work are finished and count", len(at) == 2 and at <= {r["id"] for r in rows} and not c.lines("aside/main.jsonl") and "at work are finished" in said, said + out)
    check("finish: no other starts, and main says that it was paused", len(rows) < 12 and p.returncode == 5 and "paused: the runs that were at work are finished" in out and "runs still missing" in out and not list((c.out / "holds").glob("*.json")), out)
    c.env.pop("FAKE_SLEEP")
    c.go("main")
    c.sound("finish, gone on", runs=12)
    check("finish: and the next main isn't paused", c.code == 0 and "main: whole" in c.said and "paused" not in c.said, c.said)
    for name, more in (("on an overloaded machine", {"GAUGE": ["echo", "3 1"], "AGAIN": .2, "EACH": 60}), ("after a plan limit", {"PAUSE": 60})):
        c = Case("finish2", {"*|*": ["limit"]}, [TOTAL], **more)
        p = c.begin("main")
        waits(lambda: (c.out / "load.json").is_file() and (json.loads((c.out / "load.json").read_text())["busy"] or len(c.lines("aside/main.jsonl")) == 2))
        time.sleep(1)
        c.go("pause")
        begin = time.time()
        out = p.communicate(timeout=100)[0]
        check(f"finish: a step that waits {name} ends at once", time.time() - begin < 20 and p.returncode == 5 and "runs still missing" in out, out)


def p_pause():
    """The pause of a paid run: more than an hour by the clock on the wall, given up at a stop, and over only when there is a place among the runs at work."""
    os.environ.update({k: v for k, v in Case("pause").env.items() if k.startswith(("REAL_", "FAKE"))})
    for m in ("conf",):
        sys.modules.pop(m)
    import conf as mine, loop, money  # noqa: E401
    mine.PROOF, clock, places = False, [1e9], [0]
    real, seen = (time.time, time.sleep), []
    hold = type("H", (), {"h": {"step": "main"}, "set": lambda self, **k: seen.append(k)})()
    was, money.awake = money.awake, lambda step: places[0]
    def sleep(s):
        clock[0] += s
        if clock[0] > 1e9 + 4500:
            places[0] = 0
        if clock[0] > 1e9 + 9000:
            loop.told.append("SIGTERM")
    time.time, time.sleep = lambda: clock[0], sleep
    try:
        first = loop.pause(62, TMP, hold), clock[0] - 1e9
        clock[0], places[0] = 1e9, mine.AT_ONCE
        full = loop.pause(62, TMP, hold), clock[0] - 1e9
        places[0] = mine.AT_ONCE
        clock[0] = 1e9 + 8000
        ended = loop.pause(62, TMP, hold)
    finally:
        (time.time, time.sleep), money.awake = real, was
    check("pause: 62 minutes are 62 minutes, and the run is marked as asleep meanwhile", first[0] and 3720 <= first[1] < 3740 and seen[:2] == [{"asleep": True}, {"asleep": False}], str((first, seen[:3])))
    check("pause: it goes on until there is a place among the runs at work", full[0] and 4500 <= full[1] < 4520, str(full))
    check("pause: a stop ends it", ended is False)
    c = Case("asleep", tasks=(TOTAL, SHOP), AT_ONCE=3)
    said = c.python("import os, json, money, step\nborn = money.born(os.getpid())\nfor i in range(4):\n    money.write(money.HOLDS / f'main~t{i}~1.json', {'step': 'main', 'task': f't{i}', 'group': f't{i}', 'run': 0, 'rest': 0, 'pid': os.getpid(), 'born': born, 'asleep': i < 2})\n"
                    "print(money.awake('main'))\nfor _ in range(2):\n    got = step.claim('main')\n    print(got if got in (None, False, 'wait') else 'a run')")
    check("pause: runs that wait for a cold cache leave their places to others, and no more than AT_ONCE are at work", said.split("\n")[:3] == ["2", "a run", "wait"], said)


def p_changed():
    c = Case("changed")
    frozen = c.out / "FROZEN.json"
    for what in ("plugins", "rules_hash", "code_hash", "tree_hash", "use"):
        was = json.loads(frozen.read_text())
        frozen.write_text(json.dumps({**was, what: {"router-a": "0"} if what == "plugins" else "0"}))
        c.go("main")
        check(f"changed: another {what} is refused", c.code == 1 and "run the free step first" in c.said and not c.lines("money.jsonl"), c.said)
        frozen.write_text(json.dumps(was))
    c.test["NUMBERS"]["margin"] = 11
    c.fake({})
    c.go("main")
    check("changed: so is another number in a rule", c.code == 1 and "run the free step first" in c.said, c.said)
    for f in ("rows", "aside"):
        (c.out / f).mkdir(exist_ok=True)
        (c.out / f / "main.jsonl").write_text("")
        said = c.python("import prove; prove.build()")
        check(f"changed: nothing is built anew once main has {f}", "stay as they are" in said and frozen.is_file(), said)
        (c.out / f / "main.jsonl").unlink()


def p_blanks():
    """run.sh free names each blank and freezes nothing."""
    c = Case("blanks")
    (c.out / "FROZEN.json").unlink()
    none = {k: None for k in NUMBERS}
    c.test.update(USE=None, TASKS=None, CLAIMS=None, NUMBERS=none, SIDES={**PLAIN, "router": {**SIDES["router-a"], "plugin": None, "options": None}})
    c.fake({})
    c.go("free")
    want = ["USE", "SIDES, router: plugin", "SIDES, router: options", "TASKS", *(f"NUMBERS: {k}" for k in NUMBERS), "CLAIMS"]
    check("blanks: each one is named and nothing is frozen", c.code == 1 and all(w in c.said for w in want) and "NOT FROZEN" in c.said and not (c.out / "FROZEN.json").exists(), c.said)
    c.go("main")
    check("blanks: and main doesn't start", c.code != 0 and not c.lines("money.jsonl"), c.said)
    none_ = TMP / "blanks-none"
    shutil.rmtree(none_, ignore_errors=True)
    check("blanks: and no folder is made for a study that can't be frozen", all(c.go(w, REAL_OUT=str(none_)).code == 1 for w in ("free", "main")) and not none_.exists(), c.said)
    left = lambda **k: json.loads(c.python(f"import json, conf\nconf.__dict__.update(json.loads({json.dumps(json.dumps(k))}))\nprint(json.dumps(conf.blanks()))"))  # noqa: E731
    full = {"USE": "trial", "TASKS": TASKS, "SIDES": SIDES, "NUMBERS": {**NUMBERS, "least_tasks": None, "margin": None}}
    check("blanks: a trial needs no number of a proof", left(**full) == [], str(left(**full)))
    full = {"USE": "proof", "TASKS": TASKS, "SIDES": SIDES, "NUMBERS": {**NUMBERS, "look_from": None, "fewer": None, "dearer": None}, "CLAIMS": CLAIMS}
    check("blanks: nor a proof one of a trial", left(**full) == [], str(left(**full)))
    gone = {k: left(**{**full, "NUMBERS": {**full["NUMBERS"], k: None}}) for k in ("rounds", "ceiling", "least_tasks", "margin")}
    check("blanks: each number alone is missed, and 0 is a number", gone == {k: [f"NUMBERS: {k}"] for k in gone} and left(**{**full, "NUMBERS": {**full["NUMBERS"], "margin": 0}}) == [], str(gone))


def made_rows(c, sides, tasks, rounds, solved, usd, prompts=1, kinds=None):
    """Made-up rows with what the reading needs."""
    frozen = json.loads((c.out / "FROZEN.json").read_text())
    out = []
    for i, t in enumerate(tasks):
        for s in sides:
            for n in range(rounds):
                got = [solved(t, s, n, k) for k in range(prompts)]
                cost = usd(i, s, n)
                out.append({"id": f"{t}{s}{n}", "step": "main", "task": t, "side": s, "run": n, "class": (kinds or {}).get(t, "one"), **{k: frozen[k] for k in ("rules_hash", "code_hash")}, "plugin_hash": frozen["plugins"].get(s), "usd": cost, "unseen": 0, "agents": 0,
                            "seconds": 60 * (i + 1), "own": {"sorting": {"n": 1, "answered": 1, "models": {conf.SONNET: 1}, "words": {"sonnet": 1}}} if "router" in s else {}, "share": sum(got) / prompts, "solved": all(got), "who": [],
                            "prompts": [{"n": k + 1, "solved": x, "failure": None if x else "hidden", "usd": cost / prompts, "answers": 1, "pause": 0, "cached_at_start": 5} for k, x in enumerate(got)],
                            "turns": [{"ended_by": None, "requests": [["main", conf.OPUS, "medium", cost, 0]]}]})
    (c.out / "rows").mkdir(exist_ok=True)
    (c.out / "rows/main.jsonl").write_text("".join(json.dumps(r) + "\n" for r in out))


def p_reading():
    """The reading on made-up rows: each number, each kind and each word of a claim comes out where it should."""
    names = [f"task{i:02}" for i in range(12)]
    kinds = {t: "build" if i < 8 else "review" for i, t in enumerate(names)}
    sides = ("opus-medium", "opus-high", "router-a")
    claims = [["router-a", "opus-medium", ["solves more"]], ["router-a", "opus-high", ["solves as often", "costs less"]]]
    c = Case("reading", sides=sides, numbers={"rounds": 6, "least_tasks": 12}, CLAIMS=claims, TASKS=[{**TASKS[0], "name": t} for t in names])
    cost = {"opus-medium": 1.0, "opus-high": 1.5, "router-a": .9}
    usd = lambda i, s, n: cost[s] * (1 + i / 10) * (1 + n / 100)  # noqa: E731
    def read(solved, **k):
        made_rows(c, sides, names, 6, solved, usd, kinds=kinds, **k)
        return c.go("read").said
    line = lambda said, head: " ".join(next((x for x in said.splitlines() if x.startswith(f"  {head} ")), "").split())  # noqa: E731
    said = read(lambda t, s, n, k: s != "opus-medium" or n > 2)
    check("reading: solved, exact range, hidden failures, a run, a solved one, minutes", line(said, "opus-medium") == "opus-medium 36 of 72 38 to 62% 0/36 1.59 3.18 0.000 6.5", line(said, "opus-medium"))
    check("reading: all solved", line(said, "router-a").startswith("router-a 72 of 72 95 to 100% 0/0 1.43 1.43"), line(said, "router-a"))
    check("reading: two sides against each other", "router-a against opus-medium solved +50.0 in 100 (+45.0 to +62.0), cost x0.90 (0.90 to 0.90), until solved x0.60 (0.60 to 0.60), 72 pairs" in line(said, "router-a against opus-medium"), line(said, "router-a against opus-medium"))
    check("reading: any two, not only those against the base", "router-a against opus-high" in said and "opus-high against opus-medium" in said)
    check("reading: by kind of task too", "kind build: 8 tasks" in said and "kind review: 4 tasks" in said and "opus-medium 12 of 24" in " ".join(said.split("kind review")[1].split()), said)
    check("reading: claims that hold are shown", said.count("VERDICT  SHOWN") == 2 and "VERDICT  Model Router won this benchmark." in said and "SHOWN: router-a against opus-high: solves as often, costs less." in said, said)
    said = read(lambda t, s, n, k: not (s == "router-a" and t in names[:3]))
    check("reading: a claim of which one word fails isn't shown, and what holds of it is told", "NOT SHOWN: router-a against opus-high: solves as often, costs less. What holds of it alone: nothing." in said or "What holds of it alone: costs less." in said, said)
    check("reading: and solving more isn't shown where it isn't so", "NOT SHOWN: router-a against opus-medium: solves more. What holds of it alone: nothing." in said, said)
    rows = (c.out / "rows/main.jsonl").read_text().splitlines()
    (c.out / "rows/main.jsonl").write_text("\n".join(rows[:-1]) + "\n")
    said = c.go("read").said
    check("reading: with one run missing nothing by side is shown", "Nothing by side is shown" in said and not re.search("VERDICT|router|opus", said), said)
    (c.out / "rows/main.jsonl").write_text("\n".join([*rows[:-1], json.dumps({**json.loads(rows[-1]), "rules_hash": "0"})]) + "\n")
    said = c.go("read").said
    check("reading: rows of other rules aren't read", "NO READING" in said and "VERDICT" not in said, said)
    # two studies that an earlier form of the rule let through: a saving on small tasks alone, and a side that provably solves fewer
    many = [f"task{i:02}" for i in range(48)]
    c = Case("reading5", sides=sides, numbers={"rounds": 4, "least_tasks": 44, "margin": 10}, CLAIMS=claims[1:], TASKS=[{**TASKS[0], "name": t} for t in many])
    dear = lambda i, s, n: (3.0 if i > 37 else .3) * {"opus-medium": 1, "opus-high": 1, "router-a": 1.5 if i > 37 else .6}[s]  # noqa: E731
    made_rows(c, sides, many, 4, lambda t, s, n, k: True, dear)
    said = c.go("read").said
    check("reading: a side that saves on small tasks and makes the whole bill higher isn't shown to cost less", "NOT SHOWN: router-a against opus-high: solves as often, costs less. What holds of it alone: solves as often." in said
          and "VERDICT  Model Router didn't win this benchmark." in said and "router-a against opus-high: a task cost 0.73 times as much until it was solved (95% range 0.65 to 0.81), and all tasks together 1.25 times." in said, said)
    made_rows(c, sides, many, 4, lambda t, s, n, k: s != "router-a" or n > 0 or t not in many[:10], lambda i, s, n: .7 if s == "router-a" else 1.0)
    said = c.go("read").said
    check("reading: a side that provably solves fewer is told so first, and never that it solves as often", 0 < said.find("VERDICT  router-a solves fewer than opus-high.") < said.find("NOT SHOWN: router-a against opus-high: solves as often, costs less. What holds of it alone: costs less.")
          and "The difference in what was solved is -5.2 in 100 (95% range -9.4 to -2.2)." in said, said)
    check("reading: the side with the plugin is held against each without it, claimed or not", all(f"ALWAYS   router-a against {s}: a task cost" in said for s in ("opus-medium", "opus-high")), said)
    # a trial, two of whose rounds are complete
    c = Case("reading2", sides=sides, use="trial", numbers={"rounds": 6}, TASKS=[{**TASKS[0], "name": t} for t in names])
    made_rows(c, sides, names, 3, lambda t, s, n, k: n < 2, usd, kinds=kinds)
    (c.out / "looks.jsonl").write_text("".join(json.dumps({"round": n, "stop": {}}) + "\n" for n in (1, 2)))
    said = c.go("read").said
    check("reading: a trial shows its complete rounds alone", "after 2 of 6 rounds" in said and "opus-medium 24 of 24" in line(said, "opus-medium"), said)
    # conversations and single requests don't stand in one line
    c = Case("reading3", sides=sides, numbers={"rounds": 2}, TASKS=[{**TASKS[0], "name": t} for t in names])
    made_rows(c, sides, names[:4], 2, lambda t, s, n, k: k != 3, usd, prompts=8, kinds=kinds)
    talk = (c.out / "rows/main.jsonl").read_text()
    made_rows(c, sides, names[4:], 2, lambda t, s, n, k: True, usd, kinds=kinds)
    with open(c.out / "rows/main.jsonl", "a") as f:
        f.write(talk)
    said = " ".join(c.go("read").said.split())
    check("reading: conversations and single requests stand apart", "SINGLE REQUESTS: 8 tasks" in said and "CONVERSATIONS: 4 conversations" in said and "opus-medium 16 of 16" in said and "opus-medium 56 of 64 47 to 100%" in said and "both together, each task as one" in said, said)
    import read as reading
    text = " ".join((HERE / "RULES.md").read_text().split())
    words = {"side": "SIDE", "against": "AGAINST", "words": "WORDS", "some": "SOME", "why": "WHY"}
    lost = [k for k, s in reading.SAY.items() if re.sub(r"\{(\w+)[^}]*\}", lambda m: words.get(m[1], "N"), s) not in text]
    check("reading: every sentence it can say is in RULES.md, word for word", not lost, str(lost))


def p_rule():
    """The rules against bench/everyday/rule.py of the commit, whose numbers were checked before a paid round, and the words of a stop."""
    import importlib.util, math, random  # noqa: E401
    import rule
    old = TMP / "everyday_rule.py"
    old.write_text(subprocess.run(["git", "-C", str(conf.REPO), "show", f"{conf.COMMIT}:bench/everyday/rule.py"], capture_output=True, text=True, check=True).stdout)
    spec = importlib.util.spec_from_file_location("everyday_rule", old)
    was = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(was)
    rng, same, turned, ratios, charged, dollars, words = random.Random(1), True, True, True, True, True, set()
    conf.NUMBERS.update(NUMBERS, least_tasks=was.LEAST)
    for _ in range(60):
        tasks = [([int(rng.random() < .9) for _ in range(6)], [int(rng.random() < .8) for _ in range(6)]) for _ in range(20)]
        got, q = rule.difference(tasks), was.quality([([bool(x) for x in p], [bool(x) for x in o]) for p, o in tasks])
        same &= abs(got[0] - q["mean"]) < 1e-9 and abs(-got[1] - q["worse"]) < 1e-9
        back = rule.difference([(b, a) for a, b in tasks])
        turned &= all(abs(x + y) < 1e-9 for x, y in zip(got, (back[0], back[2], back[1])))
        pairs = [(rng.uniform(.2, 2), rng.uniform(.2, 2)) for _ in range(20)]
        ratios &= all(abs(x - y) < 1e-9 for x, y in zip(rule.ratio(pairs), was.compare(pairs)["ratio"]))
        cheap = rng.uniform(.6, 1)  # the word on cost, over pairs that lie near its edge, some of them with dear tasks that cost more
        pairs = [(x, x * cheap * rng.uniform(.6, 1.4) * (rng.choice((1, 1.6)) if x > 1.5 else 1)) for x in (rng.uniform(.2, 2) for _ in range(20))]
        ours, theirs = {t: [{s: {"usd": u, "share": 1, "prompts": [{"usd": u, "solved": True}]} for s, u in ((conf.BASE, x), ("x", y))}] for t, (x, y) in enumerate(pairs)}, was.compare(pairs)
        got = rule.pair(ours, conf.BASE, "x")
        dollars &= all(abs(x - y) < 1e-9 for x, y in zip((*got["dollars"], got["all"]), (*theirs["dollars"], theirs["all"])))
        words.add((rule.claim(ours, "x", conf.BASE, ["costs less"])["costs less"], theirs["word"] == was.LESS))
        some = [{s: {"usd": u, "prompts": [{"usd": u, "solved": ok}]} for s, u, ok in ((conf.BASE, rng.uniform(1, 2), rng.random() < .7), ("x", rng.uniform(1, 2), rng.random() < .7))} for _ in range(6)]
        base = sum(b[conf.BASE]["usd"] for b in some) / 6
        charged &= all(abs(rule.until_solved(some, s) - sum(was.until_solved(b[s]["usd"], b[s]["prompts"][0]["solved"], base) for b in some) / 6) < 1e-9 for s in (conf.BASE, "x"))
    check("rule: the difference and its worse limit are those of bench/everyday", same)
    check("rule: and the other limit is the same the other way round", turned)
    check("rule: so are the ratio and its range", ratios)
    check("rule: and the dollars with their limits, and all tasks together", dollars)
    check("rule: costs less is said where the everyday benchmark's rule says it, and nowhere else", words == {(True, True), (False, False)}, str(words))
    check("rule: and what an unsolved run is charged", charged)
    got = [tuple(round(100 * x, 1) for x in rule.span([1] * k + [0] * (8 - k))[1:]) for k in (0, 4, 5, 7, 8)]
    check("rule: a side's range is the exact one", got == [(0, 36.9), (15.7, 84.3), (24.5, 91.5), (47.3, 99.7), (63.1, 100)], str(got))
    a, b = rule.span([7 / 8] * 5), rule.span([1, 1, 1, 1, 0])
    check("rule: five conversations of eight prompts are five trials and not forty", a[1] <= b[1] + 1e-9 and a[2] == 1 and rule.span([1] * 35 + [0] * 5)[1] > a[1] + .3, f"{a} {b}")
    talk = [{conf.BASE: {"usd": 8.0, "prompts": [{"usd": 1.0, "solved": True}] * 8}, "x": {"usd": 4.0, "prompts": [{"usd": .5, "solved": k > 1} for k in range(8)]}}]
    check("rule: an unsolved prompt of a conversation is charged that prompt once more, not the conversation", rule.until_solved(talk, "x") == 6.0)
    conf.NUMBERS.update(NUMBERS, look_from=2, fewer=10, dearer=1.5)
    conf.SIDES.clear()
    conf.SIDES.update({s: SIDES[s] for s in ("opus-medium", "opus-high", "router-a")})
    def tasks(share, usd):
        return {t: [{s: {"usd": u, "share": q, "prompts": [{"usd": u, "solved": bool(q)}]} for s, u, q in (("opus-medium", 1, 1), ("opus-high", 9, 0), ("router-a", usd, share(t)))}] * 2 for t in range(10)}
    all_, one = lambda t: 1, lambda t: int(t > 0)
    check("rule: nothing is stopped before the first round that may stop", rule.stops(tasks(lambda t: 0, 5), 1) == {})
    check("rule: a tenth fewer stops it, and nothing under it does", list(rule.stops(tasks(one, 1), 2)) == ["router-a"] and "10 in 100 fewer" in rule.stops(tasks(one, 1), 2)["router-a"] and rule.stops(tasks(all_, 1.49), 2) == {})
    check("rule: half as much again stops it", "1.50 times as much" in rule.stops(tasks(all_, 1.5), 2).get("router-a", ""))
    check("rule: a side without a plugin is never stopped", "opus-high" not in rule.stops(tasks(all_, 1), 2) and conf.stoppable() == ["router-a"])
    conf.NUMBERS.update(least_tasks=11)
    check("rule: too few tasks show nothing", not any(rule.claim(tasks(all_, .5), "router-a", "opus-medium", ["solves as often", "costs less"]).values()))
    conf.NUMBERS.update(least_tasks=10, margin=20)
    check("rule: with enough they do", all(rule.claim({t: v * 10 for t, v in tasks(all_, .5).items()}, "router-a", "opus-medium", ["solves as often", "costs less"]).values()))
    logs = [-.25, -.05, -.1, .05, -.15, .02, -.12, .04, -.08, -.06]  # enough together, and not without the first
    wins = {t: [{s: {"usd": u, "share": 1, "prompts": [{"usd": u, "solved": True}]} for s, u in (("opus-medium", 1.0), ("router-a", math.exp(x)))}] for t, x in enumerate(logs)}
    check("rule: a saving that one task makes isn't shown, though its range lies under 1", rule.pair(wins, "opus-medium", "router-a")["until"][2] < 1 and rule.claim(wins, "router-a", "opus-medium", ["costs less"]) == {"costs less": False})


def p_static():
    """What needs no session: the command and the settings of each side, what is hidden from a paid run, the order, what makes a run no result."""
    c = Case("static", tasks=[t["name"] for t in TASKS], sides=SIDES, numbers={"rounds": 6})
    said = c.python('''
import json, sys, conf, loop, step
from pathlib import Path
opts = {"claude": ["claude"], "model": conf.OPUS, "budget": 1, "hidden": [], "frozen": {loop.side_key(s): (f"/build/{s}", "x") for s in conf.SIDES}}
out = {}
for s, x in conf.SIDES.items():
    at = conf.OUT / "x" / s
    for again in (None, "an-id"):
        cmd, env, config = loop.command("x", {"id": s, **x}, opts, at, again)
        flag = lambda f: cmd[cmd.index(f) + 1] if cmd.count(f) == 1 else None
        out[f"{s} {again}"] = [json.loads((at / "config/settings.json").read_text()), sorted(f for f in cmd if f.startswith("--")), flag("--plugin-dir"), json.loads(flag("--settings")).get("pluginConfigs"), flag("--setting-sources"), flag("--resume"), sorted(env), env["CLAUDE_CONFIG_DIR"] == str(at / "config")]
who = lambda models, efforts: [{"who": "main", "requests": 2, "models": dict.fromkeys(models, 1), "efforts": dict.fromkeys(efforts, 1), "ended_on_error": None}]
loop.run.set_aside = lambda row: None
odd = {s: [loop.not_a_result({}, who(m, e), {"id": s, **x}) for m, e in (([x["model"]], [x["effort"]]), ([x["model"]], [x["effort"], "low"]), ([x["model"]], ["None"]), ([x["model"], "claude-opus-4-8"], [x["effort"]]))] for s, x in conf.SIDES.items()}
print(json.dumps([out, odd, step.groups()]))
''')
    try:
        out, odd, groups = json.loads(said)
    except ValueError:
        return check("static: the commands can be made", False, said)
    for s, x in SIDES.items():
        for again in (None, "an-id"):
            file, flags, folder, options, sources, resume, env, own = out[f"{s} {again}"]
            check(f"static: {s} {'goes on' if again else 'starts'} on its model and effort from its own settings file, and not from the command", file == {"model": x["model"], "modelSettings": {x["model"]: {"effortLevel": x["effort"]}}} and own and sources == "user,project"
                  and not {"--model", "--effort", "--max-budget-usd", "--fallback-model"} & set(flags) and resume == again, str([file, flags]))
            check(f"static: {s}: its plugin and options, and no more" if x.get("plugin") else f"static: {s}: no plugin", (folder, options) == ((f"/build/{s}", {"model-router@inline": {"options": x["options"]}}) if x.get("plugin") else (None, None)), str([folder, options]))
            lost = {e for e in env if not e.startswith(("CLAUDE_CODE_", "FAKE"))} - set(conf.SMALL) - {"CLAUDE_CONFIG_DIR", "ZDOTDIR"}
            check(f"static: {s}: the environment is the small one", not lost, str(lost))
        check(f"static: {s}: " + ("what its plugin runs it on sets nothing aside" if x.get("plugin") else "one reply at another effort or of another model makes it no result"), odd[s] == ([None] * 4 if x.get("plugin") else [None, "wrong_effort", "wrong_effort", "wrong_model"]), str(odd[s]))
    said = c.python("import json, step\nstep.ASIDE.mkdir(exist_ok=True)\nfor kinds in (['limit'] * 9 + ['killed', 'stopped', 'ceiling'] * 3, ['broken_check'] * 2, ['broken_check', 'crashed', 'a kind that nobody foresaw']):\n"
                    "    (step.ASIDE / 'main.jsonl').write_text(''.join(json.dumps({'aside': k, 'started_at': '2026'}) + chr(10) for k in kinds))\n    print(bool(step.trouble('main')))")
    check("static: three runs that are no result stop the step, of any kind but those that pass by themselves", said.split() == ["False", "False", "True"], said)
    check("static: every task is once a round on every side", sorted(map(tuple, groups)) == sorted((t["name"], s, n) for t in TASKS for s in SIDES for n in range(6)))
    check("static: no side has its second run before all have their first", [n for _, _, n in groups] == sorted(n for _, _, n in groups))
    check("static: the order isn't the same in two rounds", len({tuple((t, s) for t, s, n in groups if n == r) for r in range(6)}) == 6)
    env = {k: v for k, v in c.env.items() if k in conf.SMALL} | {"REAL_OUT": str(TMP / "static")}
    code = '''
import json, conf
from pathlib import Path
from unittest import mock
conf.TASKS, conf.SIDES = [conf.T("a", "/some/tasks")], {"x": {"plugin": "/some/build"}}
import loop
hidden = loop.run.answer_paths(str(conf.OUT), *conf.ANSWERS)
cmd, env, _ = loop.command("x", {"id": "s", "model": conf.OPUS, "effort": "medium"}, {"claude": ["claude"], "model": conf.OPUS, "budget": 1, "hidden": hidden}, conf.OUT / "y")
deny = json.loads(cmd[cmd.index("--settings") + 1])["sandbox"]["filesystem"]["denyRead"]
print(json.dumps([conf.PROOF, str(conf.RUNS), [p for p in (str(conf.OUT), str(conf.TREE), str(conf.HERE), conf.NEXT + "/fresh3", str(conf.RUNS), str(Path.home() / ".config/model-router-bench"), str(conf.REPO))
      if not any(Path(h) == Path(p) or Path(h) in Path(p).parents for h in deny)]]))
'''
    r = subprocess.run([sys.executable, "-B", "-c", code], cwd=HERE, env=env, capture_output=True, text=True)
    check("static: a paid run can't read the results, the tree, this folder, the fresh tasks or another run's folder", r.stdout.strip() == json.dumps([False, f"/tmp/mrb-{os.getuid()}", []]), r.stdout + r.stderr[-800:])
    more = c.python("import conf; print([p for p in ('" + MADE + "', '" + str(TMP / "builds/a") + "', conf.EVERYDAY) if p not in conf.ANSWERS])")
    check("static: the folder of each task and each build is hidden as well", more.strip() == "[]", more)


def p_page():
    """The filled page: every number and list stands in it, and nothing of the blank one is left."""
    c = Case("page", tasks=(TOTAL, THREE), sides=("opus-medium", "router-a"), use="trial", numbers={"fewer": 23, "dearer": 1.7, "ceiling": 77, "look_from": 1, "rounds": 3})
    text = c.python("import conf; print(conf.page())")
    check("page: the numbers are in their places", all(w in text for w in ("at least 23 in 100 fewer than opus-medium", "at least 1.7 times", "ceiling of $77", "**Rounds:** 3.", "This study is a trial.", "- orders-total", "- shop-in-three", 'with the plugin and {"session_routing": "auto"}, can be stopped')) and "[[" not in text and "blank" not in text.replace("while a number is a blank", ""), text[:3000])
    text = Case("page3", tasks=(TOTAL,), sides=("opus-medium", "router-a")).python("import conf; print(conf.page())")
    check("page: it names how long a session may take and what a run may spend", f"after {conf.T('x')['minutes']} minutes" in text and f"once it has spent ${conf.STOP_USD}" in text, text)
    check("page: a proof's page has its own rule, nothing of a trial's and no blank", "## A proof's rule" in text and not re.search(r"____|## A trial's rule|\| in a trial|was stopped after round", text), text[-3000:])
    there = TMP / "page2/code"
    shutil.rmtree(there.parent, ignore_errors=True)
    there.mkdir(parents=True)
    shutil.copy(HERE / "conf.py", there)
    where = lambda: subprocess.run([sys.executable, "-B", str(there / "conf.py")], env={k: os.environ[k] for k in ("PATH", "HOME")}, capture_output=True, text=True).stdout.strip()  # noqa: E731
    before = where()
    (there.parent / "FROZEN.json").write_text("{}")
    check("page: a frozen copy works in the folder it was frozen in", where() == str(there.parent) and before.startswith(str(Path.home() / ".config/model-router-bench/results/")), f"{before} {where()}")
    marks = set(re.findall(r"\[\[(\w+)\]\]", (HERE / "RULES.md").read_text()))
    check("page: every number of conf.py has a place in it", set(conf.NUMBERS) <= marks, str(set(conf.NUMBERS) - marks))


def p_signal():
    """A check that something else on the machine ended is run again, and only one that ends so each time fails the work."""
    c = Case("signal")
    said = c.python('''
import json, conf, loop
from pathlib import Path
run, out = loop.run, []
work = conf.OUT / "work"; work.mkdir(); conf.RUNS.mkdir(exist_ok=True)
for said in (["the check exited -15", "fine"], ["the check exited -9"] * 3, ["wrong"]):
    left = list(said)
    run.grade = lambda *a: run.Grade("pass" if left[0] == "fine" else "fail", left.pop(0), "x")
    out.append([loop.grade(work / "check.py", work, work / "answer").verdict, len(said) - len(left)])
print(json.dumps(out))''')
    check("signal: a check that a signal ended is run again, three times at most", said.strip() == '[["pass", 2], ["fail", 3], ["fail", 1]]', said)


# ---- the parts of the choice: they run with the sides, the tasks and the numbers of conf.py, or with a made-up choice in `prove`

def p_choice():
    sys.path.insert(0, str(conf.TREE / "bench"))
    import loop, run, step  # noqa: E401
    ids, names = {t["id"]: t for t in run.load_tasks()}, [t["name"] for t in conf.TASKS]
    check("choice: every task is in the tree, and none twice", set(ids) == set(names) and len(set(names)) == len(names), f"{len(ids)} in the tree, {len(names)} chosen")
    lost = [f"{t}: prompt {i}" for t in names for i, p in enumerate(loop.prompts(ids[t]), 1) if not (p["brief"].strip() and (ids[t]["dir"] / p["check"]).is_file() and (ids[t]["dir"] / p["solution"]).is_dir())]
    check("choice: every prompt has a brief, a check and a solution", not lost, str(lost))
    briefs = [(t, p["brief"]) for t in names for p in loop.prompts(ids[t])]
    said = sorted({t for t, b in briefs if re.search(r"\b(haiku|sonnet|opus|fable|subagents?|model router|effort|tokens? budget)\b", b, re.I)})
    check("choice: no brief names a model, an agent or an effort", not said, str(said))
    odd = sorted({t for t, b in briefs if b.lstrip().startswith(("/", "!", "#"))})
    check("choice: no brief starts as a command would", not odd, str(odd))
    check("choice: the side that the others are held against is there and has no plugin", conf.BASE in conf.SIDES and not conf.SIDES[conf.BASE].get("plugin"))
    for s, x in conf.SIDES.items():
        check(f"choice: {s}: its model has a list price", run.price(x["model"]) is not None and x["effort"] in ("low", "medium", "high", "xhigh"), str(x))
        if x.get("plugin"):
            manifest = json.loads((loop.builds()[s] / ".claude-plugin/plugin.json").read_text())
            known = manifest.get("userConfig") or {}
            lost = [f"{o}={v}" for o, v in x["options"].items() if o not in known or v not in known[o].get("options", [v])]
            check(f"choice: {s}: the build is model-router and knows each option that the side sets", manifest["name"] == "model-router" and (not lost or "build" in x), f"{manifest['name']} doesn't know {lost}")
    n = conf.NUMBERS
    if conf.USE == "trial":
        check("choice: a side can be stopped, and there is a round after the first look", conf.stoppable() and 1 <= n["look_from"] < n["rounds"] and n["fewer"] > 0 and n["dearer"] > 1, str(n))
    else:
        check("choice: each claim is about two sides that are there, in words that the rule knows", all(a in conf.SIDES and b in conf.SIDES and a != b and w and set(w) <= {"solves more", "solves as often", "costs less"} for a, b, w in conf.CLAIMS), str(conf.CLAIMS))
        check("choice: there are as many tasks as a verdict needs", 2 <= n["least_tasks"] <= len(names) and 0 <= n["margin"] < 100, f"{len(names)} tasks, {n}")
    price = sum(step.expected("main", t, s) for t, s, _ in step.groups())
    check(f"choice: the forecast of ${price:.0f} is under the ceiling of ${n['ceiling']:g}", price < n["ceiling"])


def p_keys(part, of):
    """Every check in this machine's sandbox takes the solution of its prompt and refuses the folder as it was before it; and what a person sees agrees. No reason is printed, since a
    reason can tell an answer."""
    import tempfile
    import loop, run  # noqa: E401
    ids = {t["id"]: t for t in run.load_tasks()}
    names = sorted(t["name"] for t in conf.TASKS)[part::of]
    def look(name):
        begin, task, out = time.time(), ids[name], []
        tmp = Path(tempfile.mkdtemp(dir=run.runs_folder()))
        try:
            work = tmp / "work"
            shutil.copytree(task["dir"] / "repo", work)
            for i, p in enumerate(loop.prompts(task)):
                now = {**task, **p, "dir": task["dir"], "tests": task["dir"]} if i == 0 else {**task, **p, **loop.as_it_was(task, work, tmp, i)}
                for solved in (False, True):
                    reply = "Here it is.\n\nDONE"
                    if solved:
                        shutil.copytree(task["dir"] / p["solution"], work, dirs_exist_ok=True)
                        if (work / "remove.txt").is_file():
                            for gone in (work / "remove.txt").read_text().split():
                                (work / gone).unlink()
                            (work / "remove.txt").unlink()
                        if (work / "answer.txt").is_file():
                            reply = (work / "answer.txt").read_text()
                            (work / "answer.txt").unlink()
                    (tmp / "answer").write_text(reply)
                    g = loop.grade(task["dir"] / p["check"], work, tmp / "answer")
                    out.append((i + 1, "solved" if solved else "before", g.verdict, bool(loop.seen(now, work, {}, reply, None, 60)), g.sandbox))
            # before the solution a person sees that something is missing, unless the prompt asks for words alone
            want = [(i, w, "pass" if w == "solved" else "fail", w == "before" and not p["answers"], "sandbox-exec") for i, p in enumerate(loop.prompts(task), 1) for w in ("before", "solved")]
            return name, out == want, str([x for x, y in zip(out, want) if x != y]), time.time() - begin
        finally:
            run.remove_tree(tmp)
    with ThreadPoolExecutor(3) as pool:
        for name, ok, got, took in pool.map(look, names):
            check(f"keys: {name} ({took:.0f} s)", ok, got)


def with_api(name, sides, words):
    """The whole of main with the real Claude Code on these sides, with two made-up tasks, and api.py for the API. (the case, what the API was sent)"""
    log, base = TMP / f"{name}-api", TMP / f"{name}-base"
    for f in (log, base):
        shutil.rmtree(f, ignore_errors=True)
    test = {"USE": "proof", "TASKS": [t for t in TASKS if t["name"] in (TOTAL, THREE)], "SIDES": sides, "BASE": next(iter(sides)), "NUMBERS": NUMBERS, "CLAIMS": [[next(iter(sides)), next(iter(sides)), ["solves more"]]]}
    r = subprocess.run([sys.executable, "-B", str(HERE / "prove.py"), "build"], env=env_of(base, test, REAL_CLAUDE=STAND_IN), capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    api = subprocess.Popen([sys.executable, "-B", str(HERE / "api.py"), str(log), str(base / "tree/bench/tasks"), json.dumps(words)])
    try:
        waits(lambda: (log / "port").is_file() and (log / "port").read_text())
        c = Case(name, tasks=(TOTAL, THREE), sides=(), tree=base / "tree", **{k: v for k, v in test.items() if k not in ("USE", "NUMBERS", "TASKS")}, AT_ONCE=3)
        c.env = env_of(c.out, c.test, REAL_API=f"http://127.0.0.1:{(log / 'port').read_text()}")
        c.freeze()
        c.go("main")
    finally:
        api.kill()
    return c, [json.loads(p.read_text()) for p in sorted(log.glob("*.json"))]


def p_real(side):
    """One side with the real Claude Code 2.1.358: what it starts on, what each request goes out on, and that a plugin that is meant to sort prompts does and acts on it."""
    x = conf.SIDES[side]
    c, sent = with_api(f"{json.loads(os.environ['REAL_TEST']).get('PREFIX', '')}real-{side}", {side: x}, {"a tenth off": "opus", "": "sonnet"})
    rows, aside, _ = c.sound("real", 2)
    check("real: it does both tasks, and nothing is set aside", c.code == 0 and not aside and all(r["solved"] for r in rows), c.said + str([(r["aside"], [t["subtype"] for t in r["turns"]]) for r in aside]) + str([(r["task"], [(p["failure"], (p.get("grade") or {}).get("reason")) for p in r["prompts"]]) for r in rows if not r["solved"]]))
    check("real: no request had a login or a key", sent and all(s["key"] in ("none", None) and not s["login"] for s in sent))
    wire = [s["body"] for s in sent if s["path"].startswith("/v1/messages") and "count_tokens" not in s["path"]]
    of = lambda b: (b["model"], (b.get("output_config") or {}).get("effort"))  # noqa: E731
    talk, own = [b for b in wire if b.get("tools")], [b for b in wire if not b.get("tools")]
    recorded = collections.Counter((q[1], q[2]) for r in rows for t in r["turns"] for q in t["requests"])
    check("real: the model and effort on record for each request are those on the wire", talk and recorded == collections.Counter(map(of, talk)), f"{recorded} {collections.Counter(map(of, talk))}")
    n = sum(s["n"] for r in rows for s in r["own"].values())
    check("real: and every request of a plugin's own is on record", n == len(own), f"{n} on record, {len(own)} sent")
    check(f"real: it starts on {x['model']}", rows and all(r["turns"][0]["started_on"] == x["model"] for r in rows), str([r["turns"][0]["started_on"] for r in rows]))
    ran = set().union(*map(on, rows)) if rows else set()
    if not x.get("plugin"):
        check(f"real: it runs on it at {x['effort']}, also in each prompt that resumes it", ran == {(x["model"], x["effort"])} and all(r["unseen"] < 1e-5 and not r["own"] for r in rows), str(ran))
    elif conf.sorts(side):
        check("real: it sorts prompts", rows and all("sorting" in r["own"] for r in rows), f"it asked for something, and its debug line has other words than loop.SORTED looks for: {[r['own'] for r in rows]}" if any(r["own"] for r in rows)
              else f"NOTHING WAS SORTED in a side whose options are {json.dumps(x['options'])}: as it is started here, this build does nothing. It isn't frozen")
        check(f"real: it acts on it: its conversation leaves {x['model']} at {x['effort']} where the sorting says so", ran - {(x["model"], x["effort"])}, f"all requests went out on {ran}")
        check("real: what the plugin asked for itself is in the price", rows and all(r["unseen"] > 0 for r in rows), str([r["unseen"] for r in rows]))
    alone, agents = by(rows, TOTAL, side), [w for r in rows for w in r["who"] if w["who"] == "agent"]
    check("real: an agent that it starts is on record with its model and effort" + (", and the plugin counted it" if x.get("plugin") else ""), alone and alone["agents"] == len(agents) == 1 and agents[0]["models"] and "None" not in agents[0]["efforts"] and bool(on(alone, "agent")), str(agents)[:600])
    print(f"     {side}: its agent on {on(alone, 'agent') if alone else None}")
    talks = [r for r in rows if r["task"] == THREE]
    check("real: a conversation is one session, and its record shows what each prompt ran on", talks and all(len({t["session"] for t in r["turns"]}) == 1 and all(p["ran_on"] and p["usd"] > 0 for p in r["prompts"]) for r in talks))
    print(f"     {side}: " + "; ".join(f"prompt {p['n']} on {', '.join(p['ran_on'])}" for r in talks for p in r["prompts"]))
    def bare(v):
        return {k: bare(w) for k, w in v.items() if k != "cache_control"} if isinstance(v, dict) else [bare(w) for w in v] if isinstance(v, list) else v
    def parts(b):
        return [json.dumps(bare(b.get("tools"))), json.dumps(bare(b.get("system")))] + [json.dumps([m["role"], bare(k)]) for m in b["messages"] for k in (m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}])]
    by_folder = collections.defaultdict(list)
    for b in talk:
        if "for the made-up model" in json.dumps(b["messages"][:2]) and '"tool_use"' not in json.dumps(b["messages"][:2]):  # the agent's
            continue
        by_folder[re.search(r"Primary working directory: ([^\\]+)", json.dumps(b))[1]].append(b)
    long = [v for v in by_folder.values() if len(v) > 2 and len({of(b) for b in v}) == 1]
    broken = [i for v in long for i, (a, b) in enumerate(zip(v, v[1:])) if parts(b)[:len(parts(a))] != parts(a)]
    if long or not x.get("plugin"):
        check("real: where the model stays, each request begins with the whole one before it, also after a resume, so the cache can be read", long and not broken, f"{len(long)} conversations, {broken}")


def p_dead():
    """The part above has to notice a build that loads, counts its agents and sorts nothing: build-032 with `auto`, which leaves a session alone that nobody sits at."""
    test = {"SIDES": {"router": {**TODAY["router-032"], "options": {"session_routing": "auto"}}}, "BASE": "router", "PREFIX": "dead-"}
    r = subprocess.run([sys.executable, "-B", str(HERE / "prove.py"), "real-router"], env=env_of(TMP / "choice", {**json.loads(os.environ.get("REAL_TEST") or "{}"), **test}, REAL_CLAUDE=STAND_IN), capture_output=True, text=True)
    check("dead: a build that works and sorts nothing runs through, and the part `real` refuses it and says why", r.returncode == 1 and "ok   real: it does both tasks" in r.stdout and "BAD  real: it sorts prompts: NOTHING WAS SORTED" in r.stdout, r.stdout[-1500:] + r.stderr[-800:])


KEYS = 8
WRONG = {"loweffort": ("wrong_effort", "opus-high"), "othermodel": ("wrong_model", "opus-medium"), "noplugin": ("plugin_not_loaded", "router-a"), "tamper": ("plugin_changed", "router-a")}
CHOICE = {"choice": p_choice, **{f"real-{s}": (lambda s=s: p_real(s)) for s in conf.SIDES}, **{f"keys{i}": (lambda i=i: p_keys(i, KEYS)) for i in range(KEYS)}}
PARTS = {k[2:]: v for k, v in globals().items() if k.startswith("p_") and k not in ("p_wrong", "p_keys", "p_choice", "p_real")}
PARTS.update({k: (lambda k=k: p_wrong(k, *WRONG[k])) for k in WRONG})


def build() -> None:
    """The tree: bench/run.py with its tools at the named commit, the tasks, and each side's build. Once `main` has a run it can't change."""
    if any((conf.OUT / f / "main.jsonl").is_file() for f in ("rows", "aside")):
        sys.exit(f"`main` has runs in {conf.OUT}, so its files stay as they are. A changed build, task or rule is a new study in a folder of its own (REAL_OUT)")
    (conf.OUT / "FROZEN.json").unlink(missing_ok=True)
    shutil.rmtree(conf.TREE, ignore_errors=True)
    conf.TREE.mkdir(parents=True)
    ours = [f"bench/tasks/{t['name']}" for t in conf.TASKS if not t["where"]]
    if len({t["name"] for t in conf.TASKS}) < len(conf.TASKS):
        sys.exit("two tasks have the same name")
    tar = subprocess.run(["git", "-C", str(conf.REPO), "archive", conf.COMMIT, "bench/run.py", "bench/quality.py", "bench/rowfile.py", "bench/prices.json", "bench/configs.json", "tools",
                          "bench/tasks/*.py", "plugins/model-router/.claude-plugin/plugin.json", *ours], capture_output=True)
    if tar.returncode:
        sys.exit(tar.stderr.decode())
    subprocess.run(["tar", "-x", "-C", str(conf.TREE)], input=tar.stdout, check=True)
    skip = shutil.ignore_patterns("__pycache__", "*.pyc")
    for t in conf.TASKS:
        if t["where"]:
            where = Path(t["where"]).expanduser()
            shutil.copytree(where / t["name"], conf.TREE / "bench/tasks" / t["name"], ignore=skip)
            for helper in where.glob("*.py"):  # what checks load from beside their folder
                there = conf.TREE / "bench/tasks" / helper.name
                if there.is_file() and there.read_bytes() != helper.read_bytes():
                    sys.exit(f"{helper} isn't the {helper.name} that other tasks load: they can't stand in one study")
                shutil.copy(helper, there)
    for s, x in conf.SIDES.items():
        if x.get("plugin"):
            source = Path(x["plugin"]).expanduser()
            if not (source / ".claude-plugin/plugin.json").is_file():
                sys.exit(f"{s}: {source} is no exported plugin: it has no .claude-plugin/plugin.json")
            shutil.copytree(source, conf.TREE / "builds" / s / "model-router", ignore=skip)
    if not conf.PROOF and Path(conf.CLAUDE[0]).is_file() and not (conf.OUT / f"claude-{conf.VERSION}").exists():
        real = Path(conf.CLAUDE[0]).resolve()  # an update can delete that version: this copy of its folder can be put back then
        folder = next((p for p in real.parents if p.parent.name == "bundles"), None)
        shutil.copytree(folder, conf.OUT / f"claude-{conf.VERSION}" / folder.name, symlinks=True) if folder else shutil.copy(real, conf.OUT / f"claude-{conf.VERSION}")
    print(f"built: {len(conf.TASKS)} tasks, {sum(bool(x.get('plugin')) for x in conf.SIDES.values())} builds, bench/run.py of {conf.COMMIT}")


def made_up() -> dict:
    """The proofs' own builds and tree, and the choice that `prove` proves in the place of conf.py's. Returned: the environment of the parts of the choice."""
    for b in ("a", "b"):
        shutil.rmtree(TMP / "builds" / b, ignore_errors=True)
        (TMP / "builds" / b / ".claude-plugin").mkdir(parents=True)
        (TMP / "builds" / b / ".claude-plugin/plugin.json").write_text(json.dumps({"name": "model-router", "version": b}))
    made = {"USE": "proof", "TASKS": TASKS, "SIDES": SIDES, "BASE": "opus-medium", "NUMBERS": NUMBERS, "CLAIMS": CLAIMS}
    subprocess.run([sys.executable, "-B", __file__, "build"], env=env_of(TMP / "base", made, REAL_CLAUDE=STAND_IN), check=True)
    return {**made, "SIDES": TODAY, "CLAIMS": [["router", "opus-medium", ["solves as often", "costs less"]]]}


def parts(chosen: dict, tree: Path, lock: int) -> bool:
    """Every part in a process of its own, some side by side. Those of the choice work in TMP/choice, on the tree that would be paid for. Each keeps the lock: if this process is
    killed, no new proofs begin in the same folder before they have ended."""
    names = [*PARTS, "choice", *(f"keys{i}" for i in range(KEYS)), *(f"real-{s}" for s in chosen.get("SIDES", conf.SIDES))]
    choice = TMP / "choice"
    shutil.rmtree(choice, ignore_errors=True)
    choice.mkdir()
    (choice / "tree").symlink_to(tree.resolve())
    log = TMP / "log"
    shutil.rmtree(log, ignore_errors=True)
    log.mkdir()
    def part(name):
        t = time.time()
        r = subprocess.run([sys.executable, "-B", __file__, name], pass_fds=[lock], capture_output=True, text=True, env=env_of(choice, chosen, REAL_CLAUDE=STAND_IN) if name.startswith(("choice", "real-", "keys", "dead")) else env_of(TMP / "part", {}, REAL_CLAUDE=STAND_IN))
        (log / f"{name}.txt").write_text(r.stdout + r.stderr)
        print(f"{'ok  ' if r.returncode == 0 else 'BAD '} {name:20} {r.stdout.count('ok   '):3} proofs, {time.time() - t:.0f} s" + ("" if r.returncode == 0 else "\n" + "\n".join(x for x in (r.stdout + r.stderr[-1500:]).splitlines() if not x.startswith("ok"))[:3000]), flush=True)
        return r.returncode == 0, r.stdout.count("ok   ")
    first = ("clean", "talk", "trial", "power", "load", "finish", "real", "dead", "keys")
    with ThreadPoolExecutor(SIDE_BY_SIDE) as pool:
        got = list(pool.map(part, sorted(names, key=lambda p: (not p.startswith(first), p))))
    print(f"{sum(n for _, n in got)} proofs in {len(got)} parts, {sum(not ok for ok, _ in got)} parts BAD")
    return all(ok for ok, _ in got)


def prove(freeze: bool) -> int:
    begin = time.time()
    if freeze and not conf.full():
        return 1
    os.nice(10)
    TMP.mkdir(exist_ok=True)
    with open(TMP / "lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            print("the proofs are under way already")
            return 1
        chosen = made_up()
        if freeze:
            build()
            good = parts({}, conf.TREE, lock.fileno())
        else:
            subprocess.run([sys.executable, "-B", __file__, "build"], env=env_of(TMP / "chosen", chosen, REAL_CLAUDE=STAND_IN), check=True)
            good = parts(chosen, TMP / "chosen/tree", lock.fileno())
        logs = TMP / "log"
        for folder in TMP.iterdir():
            if folder.is_dir() and folder != logs and (good or folder.name.endswith("-api")):
                shutil.rmtree(folder, ignore_errors=True)
    if not freeze:
        print(f"{'proven' if good else 'NOT PROVEN'} in {time.time() - begin:.0f} s. Nothing is frozen: that is what run.sh free does")
        return not good
    if not good:
        print("NOT FROZEN: no paid step will start")
        return 1
    import step
    code = conf.OUT / "code"
    if HERE != code:
        shutil.rmtree(code, ignore_errors=True)
        code.mkdir(parents=True)
        for f in conf.FROZEN:
            shutil.copy(HERE / f, code / f)
    shutil.rmtree(conf.OUT / "proofs", ignore_errors=True)
    shutil.copytree(TMP / "log", conf.OUT / "proofs")
    (conf.OUT / "RULES.md").write_text(conf.page())
    (conf.OUT / "FROZEN.json").write_text(json.dumps(step.frozen_now(), indent=1))
    print(f"frozen in {time.time() - begin:.0f} s: {json.dumps(step.frozen_now())}\nthe rules with their numbers: {conf.OUT}/RULES.md\nfrom now on: {code}/run.sh main")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] in (["free"], ["prove"]):
        sys.exit(prove(sys.argv[1] == "free"))
    if sys.argv[1:] == ["build"]:
        build()
        sys.exit(0)
    for name in sys.argv[1:]:
        {**PARTS, **CHOICE}[name]()
    sys.exit(bool(bad))
