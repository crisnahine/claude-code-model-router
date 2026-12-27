"""Free proofs, with fake.py in claude's place. The part `real` alone starts the real Claude Code, shut in, with api.py in the place of the API: no network but this machine's own, no
login. prove.py free: builds the tree, runs every part, two at a time, and freezes. prove.py PART...: these alone, after `prove.py build`."""
import collections, csv, json, os, re, shutil, signal, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import conf

os.environ.pop(conf.LOGIN, None)  # no proof needs a real login, so none gets one
HERE, DRY = conf.HERE, Path(os.environ.get("REAL_DRY") or conf.OUT / "dry")
SMALL = ["review-billing-change", "contract-renewals", "config-tenant-limits", "cachefix-stale-across-services"]  # quick checks, all four kinds of visible failure
SIDE_BY_SIDE = int(os.environ.get("REAL_PARTS") or 2)  # parts at once: 6 on an idle Mac
bad = []
# The proofs have prices and ceilings of their own, so that a change to the real ones breaks none of them.
WAS = {"CEILING": {"gate": 8, "main": 330, "again": 95}, "TOTAL": 440, "MARGIN": .5}
USD = {"review-billing-change": .75, "contract-renewals": 1.31, "config-tenant-limits": 1.22, "cachefix-stale-across-services": 1.09, "rules-service-credits": 1.18, "review-dispatch-change": 1.13}


def small(name, usd=None, **more) -> dict:
    """A task as the proofs price it."""
    usd = usd or USD[name]
    return {**conf.tasks()[name], "usd": {"plain-fable": usd, "plugin-fable": .95 * usd, "plain-opus": 2.15 * usd, "plugin-opus": 2.15 * usd}, "most": {"fable": 20, "opus": 20}, **more}


def check(what, ok, more="") -> bool:
    print(("ok   " if ok else "BAD  ") + what + (f": {more}" if more and not ok else ""), flush=True)
    bad.extend([] if ok else [what])
    return bool(ok)


class Case:
    """A results folder of its own, with a stand-in that goes wrong as `fake` says."""

    def __init__(self, name, fake=None, tasks=SMALL[1:], usd=None, gate=True, at=None, **test):
        """`tasks`: names, or tasks as small() makes them. `at`: another place for the folder."""
        self.out = (at or DRY) / name
        shutil.rmtree(self.out, ignore_errors=True)
        (self.out / "state").mkdir(parents=True)
        (self.out / "tree").symlink_to(conf.TREE.resolve())
        self.env = {**{k: os.environ[k] for k in conf.SMALL if k in os.environ}, "REAL_OUT": str(self.out), "REAL_CLAUDE": f"{sys.executable} {HERE / 'fake.py'}",
                    "REAL_AWAKE": "", conf.LOGIN: "made-up-login", "FAKE_STATE": str(self.out / "state"), "FAKE_TREE": str(conf.TREE.resolve()), "FAKE_OUT": str(self.out), "FAKE_ANSWERS": conf.ANSWERS[0],
                    "FAKE_USD": json.dumps(usd or {"plain-fable": .75, "plugin-fable": .7, "plain-opus": 1.6, "plugin-opus": 1.3})}
        some = [small(t) if isinstance(t, str) else t for t in tasks]
        self.test = {"TASKS": some, "GATE_TASK": small(conf.GATE), "HARD": [], "AT_ONCE": 2, "PAUSE": 0, "POLL": .3, "GAUGE": ["echo", "1.0 1.0"], "DISK": 0, "POWER": ["echo", "AC Power"], **WAS, **test}
        self.fake(None)
        self.freeze()
        if gate:
            self.go("gate")
            check(f"{name}: the gate before it passes", self.code == 0, self.said)
            shutil.rmtree(self.out / "state")
            (self.out / "state").mkdir()
        self.fake(fake)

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

    def held(self):
        out = []
        for path in (self.out / "holds").glob("*.json"):
            try:
                out.append(json.loads(path.read_text()))
            except (OSError, ValueError):  # it went just now
                pass
        return out

    def starts(self, key):
        path = self.out / "state" / key
        return len(path.read_text()) if path.is_file() else 0

    def sound(self, what, step="main", runs=None):
        """What must hold after anything: no run counted twice, each run's money on record once, no hold left, nothing open to a run that must be hidden, ceilings kept."""
        rows, aside, book = self.lines(f"rows/{step}.jsonl"), self.lines(f"aside/{step}.jsonl"), self.lines("money.jsonl")
        keys, ids = [(r["task"], r["arm"], r["run"]) for r in rows], [r["id"] for r in book]
        check(f"{what}: no run counts twice", len(set(keys)) == len(keys) and (runs is None or len(keys) == runs), f"{len(keys)} rows, {len(set(keys))} runs, wanted {runs}")
        check(f"{what}: each run's money is on record once", len(set(ids)) == len(ids) and {r["id"] for r in rows + aside} <= set(ids))
        check(f"{what}: no hold is left", not list((self.out / "holds").glob("*.json")))
        check(f"{what}: nothing was open to a run that must be hidden", not (self.out / "state/leaks").exists(), (self.out / "state/leaks").read_text()[:600] if (self.out / "state/leaks").exists() else "")
        spent = sum(r["usd"] for r in book if r["step"] == step)
        check(f"{what}: the ceiling holds", spent <= {**WAS["CEILING"], **self.test.get("CEILING", {})}[step] + WAS["MARGIN"], f"${spent:.2f}")  # a session can spend that much between two looks
        return rows, aside, book


def by(rows, task, arm):
    return next((r for r in rows if r["task"] == task and r["arm"] == arm), None)


# ---- one case for each thing that can happen

def p_clean():
    c = Case("clean", {}, SMALL, AT_ONCE=4)
    gate = c.lines("rows/gate.jsonl")
    check("clean: the gate mends its staged failure in the same session", [t["how"] for t in by(gate, conf.GATE, "plain-fable")["turns"]] == ["first", "same"])
    c.go("read")
    check("clean: before `main` nothing by arm is shown", "plain-" not in c.said and "COST" not in c.said, c.said)
    c.go("main")
    check("clean: main is whole", c.code == 0 and "main: whole" in c.said, c.said)
    check("clean: its log names no arm and no price of one", not re.search(r"(plain|plugin)-", c.said), c.said)
    rows, aside, book = c.sound("clean", runs=16)
    check("clean: every run is solved at once, none set aside", all(r["solved"] and len(r["turns"]) == 1 for r in rows) and not aside)
    agents = [w for r in rows for w in r["who"] if w["who"] == "agent"]
    check("clean: each agent has type, model, effort, tokens, cost, time and kind", len(agents) == 48 and all(w["type"] and w["models"] and w["efforts"] and w["tokens"]["output"] and w["usd"] and w["seconds"] is not None and w["kind"] for w in agents))
    check("clean: and so has the main conversation", all(any(w["who"] == "main" and w["usd"] and w["efforts"] == {"medium": 1} and set(w["models"]) == {conf.ARMS[r["arm"]]["model"]} for w in r["who"]) for r in rows))
    check("clean: main and agents add up to the run", all(abs(sum(w["usd"] for w in r["who"]) - r["usd"]) < 1e-4 for r in rows))
    orders = [list(dict.fromkeys(r["order"])) for r in rows]
    check("clean: a task's four sides stand in one block, one after another", all(sorted(o) == sorted(conf.ARMS) for o in orders) and all([r["arm"] for r in rows if r["task"] == t] == next(r["order"] for r in rows if r["task"] == t) for t in SMALL))
    check("clean: every row has the hashes of the plugin and the rules", all(r["plugin_hash"] and r["rules_hash"] and r["plugin_commit"] == conf.COMMIT for r in rows))
    left = c.go("left").said
    c.go("main")
    check("clean: a second start pays nothing", "nothing left to run" in c.said and c.go("left").said == left)
    c.go("again")
    check("clean: nothing to run again", "nothing left to run" in c.said, c.said)
    c.go("read")
    check("clean: read gives the result", "RESULT over 4 of 4" in c.said and "can't show a loss of quality" in c.said and "ALWAYS" in c.said and "didn't win this benchmark: too few tasks were finished." in c.said, c.said)


def p_same():
    c = Case("same", {"contract-renewals|plugin-opus": ["visible", "ok"], "config-tenant-limits|plain-fable": ["notdone", "notdone", "ok"]}, SMALL[1:3]).go("main")
    rows, _, _ = c.sound("same", runs=8)
    r = by(rows, "contract-renewals", "plugin-opus")
    check("same: a missing file is mended by a follow-up in the same session", [t["how"] for t in r["turns"]] == ["first", "same"] and r["turns"][0]["session"] == r["turns"][1]["session"] and r["solved"] and "isn't there" in r["turns"][0]["wrong"])
    check("same: both turns are in its cost, each once", abs(r["usd"] - sum(t["usd"] for t in r["turns"])) < 1e-4 and r["turns"][1]["usd"] > 0 and all(t["usd_gap"] < 1e-3 for t in r["turns"]))
    r = by(rows, "config-tenant-limits", "plain-fable")
    check("same: a session that says it isn't done gets a second follow-up", [t["how"] for t in r["turns"]] == ["first", "same", "same"] and r["mended_by"] == "same")


def p_new():
    c = Case("new", {"cachefix-stale-across-services|plain-opus": ["visible", "visible", "visible", "ok"], "contract-renewals|plain-fable": ["visible"]}, SMALL[1:2] + SMALL[3:]).go("main")
    rows, _, _ = c.sound("new", runs=8)
    r = by(rows, "cachefix-stale-across-services", "plain-opus")
    check("new: failing tests go back twice, then a new session mends them", [t["how"] for t in r["turns"]] == ["first", "same", "same", "new"] and r["turns"][3]["session"] != r["turns"][0]["session"] and r["mended_by"] == "new" and r["solved"], str([(t["how"], t["wrong"]) for t in r["turns"]]))
    check("new: the message holds what the shipped test printed", "test_checkout.py fails" in (r["turns"][0]["wrong"] or "") or "No file was changed" in (r["turns"][0]["wrong"] or ""))
    check("new: all sessions are in its cost", abs(r["usd"] - sum(t["usd"] for t in r["turns"])) < 1e-4)
    r = by(rows, "contract-renewals", "plain-fable")
    check("new: what is never mended ends after four sessions, unsolved", len(r["turns"]) == 4 and not r["solved"] and not r["visible_ok"])
    got = c.python("import read, step; a = read.whole()['contract-renewals']; print(read.cost(a, 'plain-fable') / a['plain-fable']['usd'], read.cost(a, 'plugin-fable') / a['plugin-fable']['usd'])")
    check("new: and is charged one more plain run", got.split() == ["2.0", "1.0"], got)


def p_hidden():
    c = Case("hidden", {"contract-renewals|plugin-opus": ["hidden"], "config-tenant-limits|plain-fable": ["hidden", "ok"]}, SMALL[1:3]).go("main")
    rows, _, _ = c.sound("hidden", runs=8)
    r = by(rows, "contract-renewals", "plugin-opus")
    check("hidden: a fault that nothing shows gets no follow-up, and isn't solved", len(r["turns"]) == 1 and r["visible_ok"] and not r["solved"])
    c.go("again")
    more = c.lines("rows/again.jsonl")
    check("hidden: again runs both tasks that decide, twice more on both sides", c.code == 0 and sorted((r["task"], r["arm"], r["run"]) for r in more) == sorted(
        (t, f"{s}-{e}", n) for t, e in (("contract-renewals", "opus"), ("config-tenant-limits", "fable")) for s in ("plain", "plugin") for n in (1, 2)), c.said)
    first = c.python("import read; print(read.deciding()[0][0])")
    check("hidden: the plugin's loss comes first", first.strip() == "contract-renewals", first)
    c.go("read")
    first = next((x for x in c.said.splitlines() if x.startswith(("QUALITY", "COST"))), "")
    check("hidden: a task the plugin fails three times stands first", "contract-renewals in the Opus 5.6 session: with Model Router 3 of 3 runs failed" in first, c.said)
    check("hidden: a slip that doesn't come back shows nothing", "config-tenant-limits in the Fable 5.2 session: one side alone solved it the first time" in c.said, c.said)


def p_limit():
    c = Case("limit", {"contract-renewals|plugin-fable": ["limit", "limit", "ok"], "contract-renewals|plain-opus": ["agentlimit", "ok"], "contract-renewals|plain-fable": ["visible", "limit", "ok"]}, SMALL[1:2]).go("main")
    rows, aside, book = c.sound("limit", runs=4)
    check("limit: runs that met one are set aside and run again", sorted(r["aside"] for r in aside) == ["agent_limit", "limit", "limit", "limit"] and all(r["solved"] for r in rows) and c.code == 0, c.said)
    check("limit: what they paid is on record", sum(r["usd"] for r in book if r["aside"]) > 0)
    c = Case("account", {"*|*": ["account"]}, SMALL[1:3]).go("main")
    check("account: three refusals of the account stop the step", c.code == 2 and len(c.lines("aside/main.jsonl")) <= 5 and "runs that are no result" in c.said, c.said)
    c = Case("forever", {"contract-renewals|*": ["limit"]}, SMALL[1:2], PAUSES=2).go("main")
    check("limit: one that doesn't pass ends the step, for a later start", c.code == 2 and "still met a limit" in c.said and not c.lines("rows/main.jsonl"), c.said)
    c.fake({})
    c.go("main")
    c.sound("limit, started again", runs=4)


def waits(c, until, seconds=40):
    end = time.time() + seconds
    while time.time() < end and not until():
        time.sleep(.1)
    return until()


def working(c):
    return [h for h in c.held() if h.get("session") and list(Path(h["scratch"]).glob("config/projects/run/*.jsonl"))]


def p_kill():
    c = Case("kill", {"*|*": ["dear"]}, SMALL[1:3], usd={a: .01 for a in conf.ARMS})
    p = c.begin("main")
    check("kill: two runs are under way", waits(c, lambda: len(working(c)) == 2))
    at = working(c)
    os.killpg(p.pid, signal.SIGKILL)  # all of ours at once; claude has a group of its own and goes on
    p.wait()
    still = [h for h in at if subprocess.run(["ps", "-p", str(h["session"])], capture_output=True).returncode == 0]
    c.fake({})
    c.go("main")
    rows, aside, book = c.sound("kill", runs=8)
    check("kill: the start after it ends the sessions left running", still and not any(subprocess.run(["ps", "-p", str(h["session"])], capture_output=True).returncode == 0 for h in at))
    check("kill: their money is read from their transcripts", sorted(r["aside"] for r in aside) == ["killed", "killed"] and all(r["usd"] > 0 for r in aside) and {r["id"] for r in aside} == {h["id"] for h in at})
    check("kill: their folders are gone", not any(Path(h["scratch"]).exists() for h in at))


def p_kill_one():
    c = Case("killone", {"contract-renewals|*": ["dear"]}, SMALL[1:3], usd={a: .01 for a in conf.ARMS})
    p = c.begin("main")
    waits(c, lambda: any(h["task"] == "contract-renewals" for h in working(c)))
    h = next(h for h in working(c) if h["task"] == "contract-renewals")
    os.kill(h["pid"], signal.SIGKILL)
    p.communicate()
    check("killone: the step puts a killed process's run on record itself", [r["aside"] for r in c.lines("aside/main.jsonl")] == ["killed"])
    c.fake({})
    c.go("main")
    c.sound("killone", runs=8)
    # a kill between the money and the row, and one in the middle of a line
    book = c.out / "money.jsonl"
    lost = json.loads(book.read_text().splitlines()[-1])
    rows = (c.out / "rows/main.jsonl").read_text().splitlines()
    (c.out / "rows/main.jsonl").write_text("\n".join(r for r in rows if json.loads(r)["id"] != lost["id"]) + '\n{"id": "cut sho')
    (c.out / "holds" / f"main~x~1.json").write_text(json.dumps({"step": "main", "task": "x", "run": 3.0, "rest": 0, "pid": 1, "born": "never", "id": lost["id"]}))
    before = c.python("import money; print(round(money.left('main'), 4))")
    c.go("main")
    check("killone: money written before a kill isn't counted again with its hold", abs(float(before) - (WAS["CEILING"]["main"] - sum(r["usd"] for r in map(json.loads, book.read_text().splitlines()[:-1]) if r["step"] == "main"))) < .01, before)
    kept = [json.loads(x) for x in (c.out / "rows/main.jsonl").read_text().splitlines() if x.endswith("}")]
    check("killone: the lost row is run again, a torn line hurts nothing", c.code == 0 and len({(r["task"], r["arm"]) for r in kept}) == len(kept) == 8, c.said)


def p_stop():
    c = Case("stop", {"*|*": ["hang"]}, SMALL[1:3])
    p = c.begin("main")
    waits(c, lambda: len(working(c)) == 2)
    second = Case.go(c, "main")
    check("stop: a second start at once is refused", second.code != 0 and "whole" not in second.said)
    ours = subprocess.run(["pgrep", "-g", str(p.pid), "-f", "step.py main"], capture_output=True, text=True).stdout.split()
    os.kill(int(ours[-1]), signal.SIGTERM)
    p.communicate()
    check("stop: SIGTERM ends the runs and writes them down", [r["aside"] for r in c.lines("aside/main.jsonl")] == ["stopped", "stopped"])
    p = c.begin("main")
    waits(c, lambda: len(working(c)) == 2)
    ours = subprocess.run(["pgrep", "-g", str(p.pid), "-f", "step.py main"], capture_output=True, text=True).stdout.split()
    [os.kill(int(x), signal.SIGKILL) for x in ours]  # the parent alone: its processes see that it is gone
    waits(c, lambda: not list((c.out / "holds").glob("*.json")))
    check("stop: processes whose parent was killed end too", len(c.lines("aside/main.jsonl")) == 4 and not list((c.out / "holds").glob("*.json")))
    p = c.begin("main")
    waits(c, lambda: len(working(c)) == 2)
    os.killpg(p.pid, signal.SIGINT)  # Ctrl-C reaches all of ours, and claude only through them
    waits(c, lambda: not list((c.out / "holds").glob("*.json")))
    check("stop: so does Ctrl-C", len(c.lines("aside/main.jsonl")) == 6 and not list((c.out / "holds").glob("*.json")))
    c.fake({})
    c.go("main")
    c.sound("stop", runs=8)


def p_ceiling():
    c = Case("ceiling", {}, SMALL[1:], CEILING={**WAS["CEILING"], "main": 13})
    c.go("main")
    check("ceiling: main doesn't start where its price passes what is left", c.code == 3 and "not started" in c.said and not c.lines("money.jsonl")[4:], c.said)
    c = Case("ceiling2", {"*|*": ["ok"]}, SMALL[1:], CEILING={**WAS["CEILING"], "main": 26})
    c.env.update(FAKE_USD=json.dumps({a: 3.4 for a in conf.ARMS}), FAKE_SLEEP=".35")
    c.go("main")
    rows, aside, _ = c.sound("ceiling, reached between runs")
    whole = [t for t in SMALL if sum(r["task"] == t for r in rows) == 4]
    check("ceiling: a dearer round ends under it", c.code == 3 and rows and len(rows) < 12, c.said)
    before = c.go("left").said
    c.go("main")
    check("ceiling: a second start doesn't pass it either", c.code == 3 and c.go("left").said == before, c.said)
    c.go("read")
    check("ceiling: the reading keeps to whole tasks", f"RESULT over {len(whole)} of 3" in c.said and "too few" in c.said, c.said)
    c = Case("ceiling3", {"*|*": ["dear"]}, SMALL[1:2], usd={a: .75 for a in conf.ARMS}, CEILING={**WAS["CEILING"], "gate": 12, "main": 14})
    c.env["FAKE_USD"] = json.dumps({a: 1.0 for a in conf.ARMS})
    c.go("main")
    _, aside, _ = c.sound("ceiling, reached inside a run", runs=0)
    check("ceiling: a run that goes on spending is ended under it", c.code == 3 and [r["aside"] for r in aside] == ["ceiling"], c.said)


def p_hard():
    names = SMALL[1:3]
    c = Case("hard", {}, names + ["rules-service-credits", "review-dispatch-change"], HARD=[small(SMALL[3])], AT_ONCE=1).go("main")
    rows, _, _ = c.sound("hard", runs=20)
    order = list(dict.fromkeys(r["task"] for r in rows))
    check("hard: a hard task starts early where the money is there for all", order.index(SMALL[3]) == 3, str(order))
    c.go("read")
    check("hard: it is read apart from the verdict on cost", "RESULT over 4 of 4 tasks and 1 of 1 hard ones" in c.said and "4, and 16 are needed" in c.said, c.said)
    c = Case("hardlast", {}, names + ["rules-service-credits", "review-dispatch-change"], HARD=[small(SMALL[3], 2.5)], AT_ONCE=1, CEILING={**WAS["CEILING"], "main": 50})
    c.env["FAKE_USD"] = json.dumps({a: 1.9 for a in conf.ARMS})  # dearer than the forecast
    c.go("main")
    rows, _, _ = c.sound("hard, little money", runs=16)
    check("hard: when money gets short it waits, and the others are finished first", c.code == 3 and "the ceiling holds no more" in c.said and not any(r["task"] == SMALL[3] for r in rows), c.said)


def p_gatecut():
    c = Case("gatecut", {"*|plugin-opus": ["dear"]}, usd={"plain-fable": .75, "plugin-fable": .7, "plain-opus": 1.6, "plugin-opus": .6}, gate=False, CEILING={**WAS["CEILING"], "gate": 5}).go("gate")
    check("gatecut: a gate that its ceiling cuts short hasn't passed", c.code == 1 and "BAD  3 of its 4 runs are there" in c.said, c.said)
    c.sound("gatecut", "gate", 3)
    c.go("main")
    check("gatecut: and main doesn't start", c.code == 1 and "gate hasn't passed" in c.said and not c.lines("rows/main.jsonl"), c.said)


def p_time():
    c = Case("time", {"contract-renewals|plain-fable": ["hang", "ok"]}, [small("contract-renewals", minutes=.02)])
    c.go("main")
    r = by(c.sound("time", runs=4)[0], "contract-renewals", "plain-fable")
    check("time: a session past its time is told so and goes on in the same session", r["turns"][0]["ended_by"] == "time" and r["turns"][1]["how"] == "same" and r["solved"])
    c = Case("dear", {"contract-renewals|plugin-fable": ["dear"], "contract-renewals|plugin-opus": ["dear"]}, [small("contract-renewals", most={"fable": 4, "opus": 2})], usd={a: .75 for a in conf.ARMS})
    c.go("main")
    rows = c.sound("dear", runs=4)[0]
    r, o = by(rows, "contract-renewals", "plugin-fable"), by(rows, "contract-renewals", "plugin-opus")
    check("dear: work that passes the most a run may cost counts as unsolved", r["turns"][0]["ended_by"] == "dear" and not r["solved"] and not r["visible_ok"])
    check("dear: each session has a limit of its own, the same on both sides", 4 <= r["usd"] < 6 and 2 <= o["usd"] < 4 and by(rows, "contract-renewals", "plain-opus")["most_usd"] == 2, f"{r['usd']} {o['usd']}")


def p_leaves():
    """What a session leaves at work in its folder is ended with it, and nobody else's work is."""
    DRY.mkdir(parents=True, exist_ok=True)
    other = subprocess.Popen(["sleep", "120"], cwd=DRY)
    c = Case("leaves", {"contract-renewals|plain-opus": ["leaves"]}, SMALL[1:2])
    c.go("main")
    rows = c.sound("leaves", runs=4)[0]
    left = by(rows, "contract-renewals", "plain-opus")["turns"][0]["left"]
    check("leaves: a job in a group of its own is ended and named, also one that ignores the first signal", "sleep" in left and any(n in ("sh", "bash") for n in left), str(left))
    check("leaves: a session that left nothing names nothing", by(rows, "contract-renewals", "plugin-fable")["turns"][0]["left"] == [])
    jobs = (c.out / "state/jobs").read_text().split()
    check("leaves: none of them is there any more", len(jobs) == 2 and subprocess.run(["ps", "-o", "pid=", "-p", ",".join(jobs)], capture_output=True, text=True).stdout.strip() == "", str(jobs))
    check("leaves: a process outside the run's folder goes on", other.poll() is None)
    other.kill()
    c.go("read")
    check("leaves: the reading counts such sessions", "1 sessions that left jobs behind" in c.said, c.said)


def p_load():
    """No run starts on an overloaded machine. The figures of the small job come from a file here, so that no proof has to load the machine."""
    file = DRY / "load.txt"
    say = lambda s: (file.with_suffix(".new").write_text(s), os.replace(file.with_suffix(".new"), file))  # noqa: E731
    lines = lambda said, w: sum(w in x for x in said.splitlines())  # noqa: E731
    DRY.mkdir(parents=True, exist_ok=True)
    say("1.0 1.0")
    c = Case("load", GAUGE=["cat", str(file)], AGAIN=.2, EACH=1)
    say("2.1 1.0")
    p = c.begin("main")
    busy = lambda: (c.out / "load.json").is_file() and json.loads((c.out / "load.json").read_text())["busy"]  # noqa: E731
    waits(c, busy)
    time.sleep(4)
    check("load: a job that takes 2.1 times its CPU time lets no run start", busy() and not c.lines("money.jsonl")[4:] and not working(c))
    say("2.0 1.0")
    check("load: at twice its CPU time they start", waits(c, lambda: len(c.lines("rows/main.jsonl")) >= 2))
    say("3.5 1.0")
    waits(c, busy)
    time.sleep(2)  # a process that measured just before may still start its run
    waits(c, lambda: not any(h.get("id") for h in c.held()))  # also none that is being checked
    n = len(c.lines("money.jsonl"))
    time.sleep(3)
    check("load: when the machine gets overloaded later, the runs at work end as they would and no other starts", 6 <= n < 16 and len(c.lines("money.jsonl")) == n == 4 + len(c.lines("rows/main.jsonl")), f"{n} on record, then {len(c.lines('money.jsonl'))}, {len(c.lines('rows/main.jsonl'))} rows")
    say("1.0 1.0")
    c.said = said = p.communicate(timeout=100)[0]
    rows, aside, _ = c.sound("load", runs=12)
    check("load: each wait has one line at its begin and one at its end, whoever waits", lines(said, "the machine is overloaded") == lines(said, "the machine is free again") == 2 and "took 2.10 s" in said and p.returncode == 0, said)
    check("load: both figures are in each row, from its start and from its end", all(r["load_start"] in ([2.0, 1.0], [1.0, 1.0]) and r["load_end"] in ([2.0, 1.0], [3.5, 1.0], [1.0, 1.0]) for r in rows) and not aside, str([(r["load_start"], r["load_end"]) for r in rows]))
    late = sum(r["load_end"] == [3.5, 1.0] for r in rows)
    check("load: the reading counts the runs that began or ended on an overloaded machine", f"main: 12 runs on record, set aside 0, 0 with a follow-up, 0 with a thin record, {late} that began" in c.go("read").said, c.said)
    got = json.loads(subprocess.run([sys.executable, "-B", "-c", "import json, step; print(json.dumps(step.gauge()))"], cwd=HERE, env={**c.env, "REAL_TEST": "{}"}, capture_output=True, text=True).stdout)
    check("load: the job of a paid run is about a second of CPU work, and takes no less in truth", len(got) == 2 and .3 < got[1] < 6 and got[0] > .95 * got[1], str(got))
    print(f"     this machine now: {got[1]} s of CPU time took {got[0]} s")


def p_power():
    """No run starts on a low battery without mains, or on a full disk."""
    one = lambda **k: Case("power", tasks=SMALL[1:2], **k).go("main")  # noqa: E731
    say = lambda source, level: ["echo", f"Now drawing from '{source}'\n -InternalBattery-0 (id=1)\t{level}%; discharging"]  # noqa: E731
    file = DRY / "power.txt"
    DRY.mkdir(parents=True, exist_ok=True)
    def after_gate(**k):
        c = Case("power", tasks=SMALL[1:2])
        c.test.update(PATIENCE=2, **k)
        c.fake({})
        return c.go("main")
    c = after_gate(POWER=say("Battery Power", 49))
    check("power: 49% without mains starts nothing", c.code == 4 and "the battery is at 49%" in c.said and not c.lines("money.jsonl")[4:], c.said)
    c = after_gate(POWER=["true"])
    check("power: nor does a battery that can't be read", c.code == 4 and "not started" in c.said and not c.lines("money.jsonl")[4:], c.said)
    c = after_gate(DISK=10 ** 6)
    check("power: nor a full disk", c.code == 4 and "GiB are free on the disk" in c.said and not c.lines("money.jsonl")[4:], c.said)
    for source, level in (("Battery Power", 50), ("AC Power", 3)):
        c = one(POWER=say(source, level))
        check(f"power: {source} at {level}% does", c.code == 0 and len(c.lines("rows/main.jsonl")) == 4, c.said)
    file.write_text("AC Power")
    c = Case("power2", POWER=["cat", str(file)], PATIENCE=2)
    p = c.begin("main")
    waits(c, lambda: len(c.lines("rows/main.jsonl")) >= 2)
    file.write_text("Battery Power 40%")
    try:
        said = p.communicate(timeout=60)[0]
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGTERM)
        said = "it still waits after a minute: " + p.communicate()[0]
    n = len(c.lines("rows/main.jsonl"))
    check("power: when the mains go, the runs at work end as they would, no other starts, and after its patience the step ends", p.returncode == 4 and 2 <= n < 12 and not c.lines("aside/main.jsonl") and "stopped: no mains" in said, said)
    file.write_text("AC Power")
    c.go("main")
    c.sound("power, back on mains", runs=12)


def p_signal():
    """A check that something else on the machine ended is run again, and only one that ends so each time fails the work."""
    c = Case("signal", gate=False)
    said = c.python('''
import json, conf, loop, os, shutil, signal, tempfile
from pathlib import Path
run, out = loop.run, []
work = conf.OUT / "work"; work.mkdir()
(work.parent / "answer").write_text("DONE")
real, task = run.grade, {"dir": Path(tempfile.mkdtemp(prefix="mrbench-proof-", dir=run.runs_folder()))}  # a check can't read the folder of the rounds
for said in (["the check exited -15", "fine"], ["the check exited -9"] * 3, ["wrong"]):
    left = list(said)
    run.grade = lambda *a: run.Grade("pass" if left[0] == "fine" else "fail", left.pop(0), "x")
    out.append([loop.grade(task, work, work.parent / "answer", conf.OUT).verdict, len(said) - len(left)])
# and one that is killed in truth, by a check that kills itself until its third start
(task["dir"] / "check.py").write_text(f"import os, sys\\nprint('x' * 3)\\nos.kill(os.getpid(), 9)\\n")
starts = []
def counted(*a):
    starts.append(1)
    if len(starts) == 3:
        (task["dir"] / "check.py").write_text("raise SystemExit(0)")
    return real(*a)
run.grade = counted
out.append([loop.grade(task, work, work.parent / "answer", conf.OUT).verdict, len(starts)])
shutil.rmtree(task["dir"])
print(json.dumps(out))''')
    check("signal: a check that a signal ended is run again, three times at most", said.strip().startswith('[["pass", 2], ["fail", 3], ["fail", 1]'), said)
    check("signal: so is one that is killed in truth, and the third try counts", said.strip().endswith('["pass", 3]]'), said)


def p_small():
    """Of the environment that a step is started from, a session gets the short list of conf.py, and a check gets the same without the login."""
    c = Case("small", {}, SMALL[1:2], gate=False)
    # what the step is started with: variables that the list doesn't have, and the login under a second name
    c.env.update(MADE_UP_VARIABLE="1", MADE_UP_API_KEY="made-up-key", GH_TOKEN="made-up-key", ANTHROPIC_API_KEY="made-up-key", COPY_OF_IT="made-up-login", CLAUDE_CODE_SAFE_MODE="1", BASH_ENV="/nowhere", TMPDIR="/tmp", PYTHONPATH="/nowhere")
    c.go("gate")
    rows = c.sound("small", "gate", 4)[0]
    check("small: with other variables and keys set outside, each session gets the short list and the login, and nothing else", c.code == 0 and all(r["solved"] for r in rows) and not (c.out / "state/leaks").exists(), c.said)
    code = '''
import json, shutil, sys, tempfile
sys.path.insert(0, ".")
import conf, loop
from pathlib import Path
home = Path(tempfile.mkdtemp(prefix="mrbench-proof-", dir=loop.run.runs_folder()))  # a check can't read the folder of the rounds, but for the frozen tasks
(home / "task/repo/tests").mkdir(parents=True)
look = """
import os
may = %r
bad = sorted(k for k, v in os.environ.items() if k not in may or "made-up" in v)
""" % ([*(k for k in conf.SMALL if k != conf.LOGIN), "TMPDIR", "PYTHONDONTWRITEBYTECODE", "__CF_USER_TEXT_ENCODING", "PWD", "SHLVL", "OLDPWD", "_"],)
(home / "task/check.py").write_text(look + "print('names', *bad)\\nraise SystemExit(1 if bad else 0)")
(home / "task/repo/tests/test_names.py").write_text("import unittest\\n" + look + "class T(unittest.TestCase):\\n    def test_names(self):\\n        self.assertEqual(bad, [])\\n")
(home / "task/repo/tests/__init__.py").write_text("")
(home / "answer").write_text("DONE")
task = {"dir": home / "task", "brief": "Make tests/test_names.py pass."}
got = loop.grade(task, home / "task/repo", home / "answer", home)
print(json.dumps([got.verdict, got.reason, loop.tests(task, home / "task/repo"), conf.LOGIN in loop.base_env(), conf.LOGIN in loop._grading({conf.LOGIN: "x"})]))
shutil.rmtree(home)
'''
    said = c.python(code)
    check("small: a task's check and a shipped test see neither a variable from outside nor any login, and the step still has it for the session", said.strip() == '["pass", "names", [], true, false]', said)
    r = subprocess.run([sys.executable, "-B", "-c", "import json, os, conf; print(json.dumps(sorted(k for k in os.environ if k not in conf.SMALL and not k.startswith(('REAL_', '__CF')))))"], cwd=HERE,
                       env={k: v for k, v in c.env.items() if not k.startswith("FAKE") and k != "REAL_CLAUDE"}, capture_output=True, text=True)
    check("small: every script that begins with conf.py has thrown the rest away", r.stdout.strip() == "[]", r.stdout + r.stderr)


def p_finish():
    """run.sh pause: the runs at work are finished, no other starts, also not the other sides of their tasks, and the step goes on later."""
    c = Case("finish")
    c.env["FAKE_SLEEP"] = ".5"
    c.go("pause")
    check("finish: with nothing at work there is nothing to pause", "nothing is at work" in c.said and not (c.out / "paused").exists(), c.said)
    p = c.begin("main")
    waits(c, lambda: len(c.lines("rows/main.jsonl")) >= 1 and len(working(c)) == 2)
    at = {h["id"] for h in working(c)}
    said = c.go("pause").said
    out = p.communicate(timeout=100)[0]
    rows = c.lines("rows/main.jsonl")
    check("finish: the runs at work are finished and count", at and at <= {r["id"] for r in rows} and not c.lines("aside/main.jsonl") and "at work are finished" in said, said + out)
    check("finish: no other starts, and main says that it was paused", len(rows) < 12 and p.returncode == 5 and "paused: the runs that were at work are finished" in out and "runs still missing" in out and not list((c.out / "holds").glob("*.json")), out)
    c.env.pop("FAKE_SLEEP")
    c.go("main")
    c.sound("finish, gone on", runs=12)
    check("finish: and the next main isn't paused", c.code == 0 and "main: whole" in c.said and "paused" not in c.said, c.said)
    file = DRY / "finish.txt"  # what the small job says
    file.write_text("1 1")
    for name, more in (("on an overloaded machine", {"GAUGE": ["cat", str(file)], "AGAIN": .2, "EACH": 60}), ("after a plan limit", {"PAUSE": 60})):
        c = Case("finish2", {"*|*": ["limit"]}, SMALL[1:2], **more)
        file.write_text("3 1")
        p = c.begin("main")
        waits(c, lambda: (c.out / "load.json").is_file() and (json.loads((c.out / "load.json").read_text())["busy"] or len(c.lines("aside/main.jsonl")) == 1))
        time.sleep(1)
        c.go("pause")
        begin = time.time()
        out = p.communicate(timeout=100)[0]
        check(f"finish: a step that waits {name} ends at once", time.time() - begin < 20 and p.returncode == 5 and "runs still missing" in out, out)


def p_wrong():
    for does, why in (("noplugin", "plugin_not_loaded"), ("loweffort", "wrong_effort"), ("nocommand", "no_command")):
        c = Case(does, {"*|plugin-opus" if does == "noplugin" else "*|*": [does]}, SMALL[1:3]).go("main")
        aside = c.lines("aside/main.jsonl")
        check(f"{does}: is no result, and three stop the step", c.code == 2 and {r["aside"] for r in aside} == {why} and 3 <= len(aside) <= 5 and "runs that are no result" in c.said, c.said)
        check(f"{does}: none of them counts", not any(r["arm"] == "plugin-opus" for r in c.lines("rows/main.jsonl")))


def p_idle():
    c = Case("idle", {"*|plain-opus": ["idle"]}, SMALL, gate=False)
    c.go("gate")
    check("idle: an arm that starts no agents fails the gate", c.code == 1 and "BAD  the command starts agents" in c.said, c.said)
    c.go("main")
    check("idle: and main doesn't start without it", c.code != 0 and "gate hasn't passed" in c.said and not c.lines("rows/main.jsonl"), c.said)
    c = Case("idle2", {"*|plugin-fable": ["idle"]}, SMALL, AT_ONCE=1).go("main")
    check("idle: in main it stops the step after three tasks, and doesn't say which side it was", c.code == 2 and "one side started no agent" in c.said and "plugin-" not in c.said, c.said)
    c.go("main", REAL_LOOKED="ok")
    rows, _, _ = c.sound("idle, looked at", runs=16)
    check("idle: such runs count, and the row says so", c.code == 0 and all(r["agents"] == (0 if r["arm"] == "plugin-fable" else 3) for r in rows))


def p_changed():
    c = Case("changed", {}, SMALL[1:2], gate=False)
    frozen = c.out / "FROZEN.json"
    for what in ("plugin_hash", "rules_hash", "code_hash", "tree_hash"):
        was = json.loads(frozen.read_text())
        frozen.write_text(json.dumps({**was, what: "0"}))
        c.go("gate")
        check(f"changed: another {what} is refused", c.code == 1 and "run the free step first" in c.said and not c.lines("money.jsonl"), c.said)
        frozen.write_text(json.dumps(was))
    for f in ("rows", "aside"):
        (c.out / f).mkdir(exist_ok=True)
        (c.out / f / "main.jsonl").write_text("")
        said = c.python("import prove; prove.build()")
        check(f"changed: nothing is built anew once main has {f}", "stay as they are" in said and frozen.is_file(), said)
        (c.out / f / "main.jsonl").unlink()
    c.go("main")
    check("changed: no main without a gate", c.code == 1 and "gate hasn't passed" in c.said, c.said)


def p_verdict():
    """The reading on made-up rows of all 21 tasks: each word of the rule comes out where it should, as RULES.md has it."""
    import random
    c = Case("verdict", {}, conf.TASKS, gate=False, HARD=conf.HARD)
    names = [t["name"] for t in conf.TASKS + conf.HARD]
    def rows(fable, opus, fails=(), step="main", tasks=names, arms=conf.ARMS, runs=(0,)):
        rng, out = random.Random(3), []
        for n in runs:
            for t in tasks:
                for arm in arms:
                    usd = conf.tasks()[t]["usd"]["plain-" + arm.split("-")[1]] * ((fable if "fable" in arm else opus) if "plugin" in arm else 1) * rng.lognormvariate(0, .12)
                    ok = (t, arm) not in fails
                    out.append({"id": f"{step}{t}{arm}{n}", "step": step, "task": t, "arm": arm, "run": n, "usd": usd, "visible_ok": True, "solved": ok, "agents": 1, "seconds": 60, "turns": [{"left": []}],
                                "load_start": [1, 1], "load_end": None, "grade": {"score": {"found": 9 + ok, "of": 10, "stray": 0}},
                                "who": [{"who": "main", "usd": usd / 2}, {"who": "agent", "usd": usd / 2, "models": {conf.OPUS: usd / 2}, "efforts": {"medium": 1}, "kind": "review"}]})
        return out
    def read(main, again=(), **test):
        (c.out / "rows").mkdir(exist_ok=True)
        for step, rows_ in (("main", main), ("again", again)):
            (c.out / f"rows/{step}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_))
        kept, c.test = c.test, {**c.test, **test}
        c.fake({})
        said, c.test = c.go("read").said, kept
        return said
    of = lambda said: next((x[9:] for x in said.splitlines() if x.startswith("VERDICT")), said)  # noqa: E731
    import read as reading
    WON, LOST = reading.SAY["won"], lambda why: reading.SAY["lost"].format(why=why)
    said = read(rows(.6, .95))
    check("verdict: less in the Fable session and no more in the Opus session is won", of(said) == WON and re.search(r"in the Fable 5.2 session at medium, the work cost \d+% less", said) and "can't show a loss" in said, said)
    check("verdict: the Opus session is told by itself, and how many were solved on both", "Opus 5.6 session at medium we found no proven difference" in said and said.count("of 21 tasks were solved with Model Router") == 2, said)
    check("verdict: what stands on every page is there", "without it in an Opus 5.6 session" in said and "typed plainly" in said and "aren't new to Model Router" in said and "0.56 times as much" in said, said)
    said = read(rows(1.0, .6))
    check("verdict: no saving in the Fable session isn't won, whatever the Opus session says", of(said) == LOST("no lower cost was proven in the Fable 5.2 session") and re.search(r"in the Opus 5.6 session at medium, the work cost \d+% less", said), said)
    check("verdict: more in the Opus session isn't won", of(read(rows(.6, 1.6))) == LOST("it cost more in the Opus 5.6 session"))
    check("verdict: nor more in both", of(read(rows(1.6, 1.6))) == LOST("it cost more in the Fable 5.2 session, and it cost more in the Opus 5.6 session"))
    one = "licence-inventory"
    lost = rows(.6, .95, {(one, "plugin-opus")})
    said = read(lost)
    check("verdict: a task that one side alone solved waits for `again`", of(said) == reading.SAY["waits"] and "It decides nothing until" in said and "can't show a loss" not in said and "(difference -1)" in said, said)
    pair = [a for a in conf.ARMS if "opus" in a]
    said = read(lost, rows(.6, .95, {(one, "plugin-opus")}, "again", [one], pair, (1, 2)))
    check("verdict: one that the plugin fails after `again` isn't won, and stands first", of(said) == LOST("it solved fewer tasks in the Opus 5.6 session") and said.split("VERDICT")[1].splitlines()[1].startswith(f"QUALITY  {one} in the Opus 5.6 session: with Model Router 3 of 3 runs failed"), said)
    said = read(lost, rows(.6, .95, (), "again", [one], pair, (1, 2)))
    check("verdict: a slip that doesn't come back leaves it won", of(said) == WON and "don't show which is better" in said, said)
    said = read(lost, rows(.6, .95, (), "again", [one], pair[:1], (1,)), CEILING={**WAS["CEILING"], "again": .01})
    check("verdict: where the money ends before the repeats, the plugin's loss counts", of(said) == LOST("it solved fewer tasks in the Opus 5.6 session") and "the money ended before its repeats" in said, said)
    both = [("contract-renewals", "plain-opus"), (one, "plugin-opus")]
    said = read(rows(.6, .95, both), rows(.6, .95, both, "again", [t for t, _ in both], pair, (1, 2)))
    check("verdict: a task that each side fails for good is no fewer, and both are told", of(said) == WON and said.count("3 of 3 runs failed") == 2, said)
    for n, end in ((5, WON), (6, LOST("it solved fewer tasks in the Fable 5.2 session"))):
        fails = {(t, "plugin-fable") for t in names[:n]}
        said = read(rows(.6, .95, fails), rows(.6, .95, (), "again", names[:n], [a for a in conf.ARMS if "fable" in a], (1, 2)))
        shown = "show" if n == 6 else "don't show"
        check(f"verdict: {n} tasks lost in the first runs and none won {shown} by themselves that it solves fewer", of(said) == end, said)
    said = read([r for r in rows(.6, .95) if (r["task"], r["arm"]) != ("contract-renewals", "plain-opus")])
    check("verdict: with one side of one task missing nothing by side is shown", "Nothing by side is shown" in said and "COST" not in said and "VERDICT" not in said and "plugin-" not in said, said)
    for n, end in ((16, WON), (15, LOST("too few tasks were finished"))):
        said = read(rows(.6, .95, tasks=names[:n]), CEILING={**WAS["CEILING"], "main": 1})
        check(f"verdict: with {n} whole tasks as the money ends", of(said) == end and "Not whole: " in said and ("16 are needed" in said) == (n == 15), said)
    text = " ".join((HERE / "RULES.md").read_text().split())
    plain = lambda s: re.sub(r"\{(\w+)[^}]*\}", lambda m: {"session": "SESSION", "task": "TASK", "why": "WHY"}.get(m[1], "N"), s)  # noqa: E731
    gone = [k for k, s in {**reading.SAY, **reading.WHY}.items() if plain(s) not in text]
    check("verdict: every sentence the reading can say is in RULES.md, word for word", not gone, str(gone))


def p_judged():
    """The last step, in a clone made for it: what it prints makes tools/won.py put the guide on record, and nothing makes it print that of a round that wasn't won."""
    clone, name = Path(tempfile.mkdtemp(prefix="mr-judged-")) / "clone", "docs/BENCHMARK_PROOF.md"
    git = lambda *a: subprocess.run(["git", "-C", str(clone), *a], capture_output=True, text=True, check=True).stdout  # noqa: E731
    try:
        subprocess.run(["git", "clone", "-q", "--no-checkout", str(conf.REPO), str(clone)], check=True, capture_output=True)
        git("checkout", "-q", conf.COMMIT)
        c = Case("judged", {}, conf.TASKS, gate=False, HARD=conf.HARD)
        def rows(ratio):
            (c.out / "rows").mkdir(exist_ok=True)
            (c.out / "rows/main.jsonl").write_text("".join(json.dumps({"id": t["name"] + a, "step": "main", "task": t["name"], "arm": a, "run": 0, "usd": 5 * (ratio + i / 1000 if a == "plugin-fable" else 1), "visible_ok": True, "solved": True}) + "\n"
                                                                   for i, t in enumerate(conf.TASKS + conf.HARD) for a in conf.ARMS))
        c.go("judged", str(clone))
        check("judged: before the round is over it says so and no more", c.code == 1 and "no verdict before" in c.said and "What was measured" not in c.said, c.said)
        rows(1.0)
        c.go("judged", str(clone))
        check("judged: a round that wasn't won gives no lines", c.code == 1 and "didn't win this benchmark" in c.said and "What was measured" not in c.said, c.said)
        rows(.6)
        c.go("judged", str(clone))
        check("judged: a won one gives the lines, and says that the guide is the one that ran", c.code == 0 and c.said.count("as in the build that ran") == 2 and "NOT the one" not in c.said, c.said)
        page = "\n".join(x for x in c.said.splitlines() if x.startswith("**Model Router won") or x.startswith("- **Wh"))
        won = lambda *a: subprocess.run([sys.executable, "-B", "tools/won.py", *a], cwd=clone, capture_output=True, text=True)  # noqa: E731
        (clone / name).write_text(page + "\n")
        said = won("--renew", name)
        check("judged: without the round's FROZEN.json in bench/ tools/won.py refuses the page", said.returncode and "no round froze that build" in said.stderr, said.stdout + said.stderr)
        (clone / "bench/agents").mkdir()
        shutil.copy(c.out / "FROZEN.json", clone / "bench/agents/FROZEN.json")
        said = won("--renew", name)
        parts = json.loads((clone / "bench/won.json").read_text())["parts"]
        check("judged: with it, it puts both parts of the guide on record as won, and no other", not said.returncode and [n for n, x in parts.items() if x["round"] == name] == ["guide text", "guide place"] and all(conf.COMMIT.startswith(x["build"]) for x in parts.values() if x["round"] == name),
              said.stdout + said.stderr)
        text = clone / "plugins/model-router/hooks/core/guide.ts"
        text.write_text(text.read_text().replace("for all other work, a design, a review or research too", "for all other work"))
        c.go("judged", str(clone))
        check("judged: it says so where the guide has changed since", c.code == 1 and "guide text: NOT the one that ran" in c.said, c.said)
    finally:
        shutil.rmtree(clone.parent, ignore_errors=True)


def made_up(rules: str, fable: float, opus: float, fails=(), unmended=(), tasks=None, again=()) -> dict:
    """The rows of a round that nobody ran, as loop.one() writes them: {file: rows}. `fails` has (task, arm) whose work looks finished and isn't right, `unmended` those that never
    got to an end that a person would take, and `again` the (task, session) that ran twice more, and what each of the two runs of a side came to."""
    import random
    rng, prices = random.Random(5), json.loads((conf.TREE / "bench/prices.json").read_text())
    def talk(who, model, usd, kind=None):
        tokens = round(usd / prices[model]["output"] * 1e6)
        return {"who": who, "kind": kind, "usd": round(tokens * prices[model]["output"] / 1e6, 6), "models": {model: usd}, "efforts": {"medium": 3}, "requests": 3, "tokens": {"output": tokens}}
    def run(step, task, arm, n, solved=True, visible=True):
        spec, plugin, session = conf.tasks()[task], arm.startswith("plugin"), arm.split("-")[1]
        usd = spec["usd"][f"plain-{session}"] * ((fable if session == "fable" else opus) if plugin else 1) * rng.lognormvariate(0, .1)
        own = {"fable": conf.FABLE, "opus": conf.OPUS}[session]
        who = [talk("main", own, .2 * usd), talk("agent", conf.OPUS if plugin else own, .5 * usd, "review"), talk("agent", "claude-sonnet-5-6" if plugin else own, .3 * usd, "check")]
        ended = [None] if visible else ["time", "time", None, "dear"]
        if step == "gate" and arm == "plain-fable":
            ended = [None, None]
        turns = [{"how": "first" if not i else "same", "session": "s", "usd": .1, "usd_gap": None if e else .001 * i, "ended_by": e, "seconds": 60, "left": ["sleep"] * (i == 1), "denied": [{"tool": "Bash"}] * plugin, "wrong": "gone" if len(ended) > 1 and i < len(ended) - 1 else None} for i, e in enumerate(ended)]
        return {"id": f"{step}{task}{arm}{n}", "step": step, "task": task, "arm": arm, "run": n, "usd": round(sum(w["usd"] for w in who), 6), "visible_ok": visible, "solved": solved and visible, "agents": 2, "seconds": 60 * len(turns), "turns": turns, "aside": None, "thin": False,
                "most_usd": spec["most"][session], "grade": {"verdict": "pass" if solved else "fail", "score": {"found": 9 + solved, "of": 10, "stray": 0}}, "who": who, "order": list(conf.ARMS), "rules_hash": rules, "load_start": [1.01, 1.0], "load_end": [2.4 if n == 0 and task == "contract-renewals" else 1.02, 1.0],
                "started_at": f"2027-01-0{4 if step == 'gate' else 5 + (task > 'm')}T10:00:00+00:00"}
    names = tasks or [t["name"] for t in conf.TASKS + conf.HARD]
    one = {**run("main", names[0], "plugin-fable", 0), "id": "l", "aside": "limit", "usd": 0.0, "turns": [], "who": [], "agents": 0, "grade": None, "solved": None, "visible_ok": None, "load_end": None}
    return {"rows/gate.jsonl": [run("gate", conf.GATE, a, 0) for a in conf.ARMS], "rows/main.jsonl": [run("main", t, a, 0, (t, a) not in fails, (t, a) not in unmended) for t in names for a in conf.ARMS],
            "rows/again.jsonl": [run("again", t, f"{side}-{s}", n + 1, ok) for t, s, plain, plugin in again for side, oks in (("plain", plain), ("plugin", plugin)) for n, ok in enumerate(oks)],
            "aside/main.jsonl": [one, {"id": "k", "step": "main", "task": names[0], "arm": "plain-opus", "run": 0, "aside": "killed", "usd": 1.25, "started_at": "", "who": []}]}


def p_publish():
    """The page and the records of each way that the round can come out, in a clone made for it. The rows are made up, and nothing of this leaves that clone."""
    home = Path(tempfile.mkdtemp(prefix="mr-publish-"))
    clone, name = home / "clone", "docs/BENCHMARK_FABLE_5.2_AND_OPUS_5.6_2027-01.md"
    git = lambda *a: subprocess.run(["git", "-C", str(clone), *a], capture_output=True, text=True, check=True).stdout  # noqa: E731
    py = lambda *a, cwd=clone: subprocess.run([sys.executable, "-B", *map(str, a)], cwd=cwd, capture_output=True, text=True)  # noqa: E731
    try:
        subprocess.run(["git", "clone", "-q", "--no-checkout", str(conf.REPO), str(clone)], check=True, capture_output=True)
        git("checkout", "-q", conf.COMMIT)
        c = Case("publish", {}, conf.TASKS, gate=False, HARD=conf.HARD)
        for f in conf.FROZEN:
            (c.out / "code" / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(HERE / f, c.out / "code" / f)
        rules = json.loads((c.out / "FROZEN.json").read_text())["rules_hash"]
        def publish(money=0.0, **round_):
            git("checkout", "-q", "-f", conf.COMMIT)
            git("clean", "-fdq")
            for file, rows in made_up(rules, **round_).items():
                (c.out / file).parent.mkdir(exist_ok=True)
                (c.out / file).write_text("".join(json.dumps(r) + "\n" for r in rows))
            (c.out / "money.jsonl").write_text(json.dumps({"id": "x", "step": "main", "usd": money}) + "\n")
            r = py(c.out / "code/publish.py", c.out, clone, cwd=HERE)
            return r.returncode, r.stdout + r.stderr, (clone / name).read_text() if (clone / name).is_file() else ""
        def tests(what):
            r = py("-m", "unittest", "test_docs_sentences", "test_docs_assets", "test_bench_agents", "test_bench_fable", "test_shipped", "test_headline.Headline", "test_won", cwd=clone / "tests")
            check(f"publish, {what}: the repository's tests of its pages and links pass, and the round's own test", r.returncode == 0 and "OK" in r.stderr, r.stderr[-1500:])
        code, said, _ = publish(fable=.56, opus=.94, fails={("licence-inventory", "plugin-opus")})
        check("publish: before `again` is over there is no page", code == 1 and "the round isn't over" in said and not git("status", "--porcelain"), said)
        slip, lost = ("licence-inventory", "opus", (True, True), (True, True)), ("licence-inventory", "opus", (True, True), (False, False))
        few = [t["name"] for t in conf.TASKS][:10] + ["tests-that-catch-pools"]
        WON, LOST = "Model Router won this benchmark", "Model Router didn't win this benchmark: "
        for what, begins, has, round_ in (
                ("won", WON, ["on 5 and 6 January 2027", "no difference in cost is shown", "A win doesn't mean that anything was saved there", "don't show which is better", "1 run looked finished"], dict(fable=.56, opus=.94, fails={("licence-inventory", "plugin-opus")}, again=[slip])),
                ("not won for its cost", LOST + "no lower cost was proven in the Fable 5.2 session, and it cost more in the Opus 5.6 session.", ["no saving is shown", "Each is charged one more plain run"], dict(fable=1.0, opus=1.4, unmended={("deadlock-three-modules", "plain-fable"), ("deadlock-three-modules", "plugin-fable")})),
                ("not won for solving", LOST + "it solved fewer tasks in the Opus 5.6 session.", ["It solved fewer tasks in the Opus 5.6 session", "with Model Router 3 of 3 runs failed"], dict(fable=.56, opus=.94, fails={("licence-inventory", "plugin-opus")}, again=[lost])),
                ("too few tasks", LOST + "too few tasks were finished.", ["The money ended before every task was finished", "It can't say what this build does to the cost"], dict(fable=.56, opus=.94, tasks=few, money=conf.CEILING["main"] - .5)),
                ("won, and less in both", WON, ["The verdict above doesn't rest on that", "Every run was solved"], dict(fable=.5, opus=.6)),
                ("more in the Fable session", LOST + "it cost more in the Fable 5.2 session.", ["the build is no way to save"], dict(fable=1.6, opus=1.0))):
            code, said, page = publish(**round_)
            if not check(f"publish, {what}: it writes the page and the records, and they give the frozen reading word for word", code == 0 and page, said[-1500:]):
                continue
            top, flat = page.split("\n## ", 1)[0], " ".join(page.split())
            check(f"publish, {what}: the verdict's sentence stands first", re.sub(r"^<!--.*?-->\n\n(?=# )", "", page, flags=re.S).split("\n\n")[1].startswith(f"**{begins}"), top[:900])
            check(f"publish, {what}: and it says what belongs to it", all(h in flat for h in has), str([h for h in has if h not in flat]))
            check(f"publish, {what}: no place is left open, no figure is missing, and the plugin's version isn't named", not re.search(r"\[\[|\]\]|\{\w+\}|to fill|\bnan\b|\bNone\b", page) and "0.3.2" not in page, str(re.findall(r".{30}(?:\[\[|\]\]|\{\w+\}|to fill|\bnan\b|\bNone\b|0\.3\.2).{0,30}", page)))
            if what == "not won for solving":
                check("publish: the task that the plugin fails stands right under the verdict", top.split("\n\n")[-3].lstrip().startswith("- licence-inventory in the Opus 5.6 session: with Model Router 3 of 3") or "**\n\n- licence-inventory in the Opus 5.6 session: with Model Router 3 of 3 runs failed" in page, top)
            tests(what)
            built, table = py("-c", f"import sys; sys.path.insert(0, 'tools'); import won, docs_pages; won.WON = 'Model Router '; won.LOST = 'words that stand nowhere'; print(won.build_of({name!r}), {name!r} in [p[0] for p in docs_pages.PAGES])"), (clone / "docs/BENCHMARKS.md").read_text()
            check(f"publish, {what}: the page links its folder in bench/ and names the build that was frozen there, and stands in the lists of pages and of rounds", built.stdout.split() == [conf.COMMIT[:9], "True"] and table.count(f"]({name.split('/')[-1]}): ") == 1, built.stdout + built.stderr)
            check(f"publish, {what}: no other page says that no round measured this", "No round has measured that in a Fable session" not in (clone / "docs/BENCHMARK_FABLE_5.2.md").read_text() and "look yourself" not in said, said)
            r = py("tools/won.py", "--renew", name)
            parts = [n for n, x in json.loads((clone / "bench/won.json").read_text())["parts"].items() if x["round"] == name]
            check(f"publish, {what}: tools/won.py " + ("puts the guide on record by this page, and nothing else" if begins == WON else "refuses the page"), (r.returncode == 0 and parts == ["guide text", "guide place"]) if begins == WON else (r.returncode and not parts and "wasn't won" in r.stderr), r.stdout + r.stderr)
            if what == "won":
                left = [py(*a) for a in (("tools/headline.py", "--check"), ("tools/docs_assets.py", "--check"))]
                check("publish, won: with the record renewed no page is out of date", not any(x.returncode for x in left), "".join(x.stdout + x.stderr for x in left)[-900:])
                (clone / name).write_text(page.replace("bench/agents", "bench/other"))
                r = py("tools/won.py", "--renew", name)
                check("publish, won: without the link to its folder tools/won.py would refuse it", r.returncode and "has to link its round's folder" in r.stderr, r.stdout + r.stderr)
            if os.environ.get("REAL_PAGES"):  # to read them
                Path(os.environ["REAL_PAGES"]).mkdir(exist_ok=True)
                (Path(os.environ["REAL_PAGES"]) / f"{what.replace(' ', '-').replace(',', '')}.md").write_text(page)
        # rows as the harness itself writes them, of a run that needed a follow-up, one that was set aside and one that left a job behind
        own = Case("publish2", {"contract-renewals|plain-fable": ["visible", "ok"], "contract-renewals|plugin-opus": ["limit", "ok"], "config-tenant-limits|plain-opus": ["leaves"]}, SMALL[1:3])
        own.go("main")
        own.sound("publish2", runs=8)
        shutil.copytree(c.out / "code", own.out / "code")
        money_ = own.out / "money.jsonl"
        money_.write_text(money_.read_text() + json.dumps({"id": "x", "step": "main", "usd": conf.CEILING["main"] - 15}) + "\n")
        git("checkout", "-q", "-f", conf.COMMIT)
        git("clean", "-fdq")
        r = py(own.out / "code/publish.py", own.out, clone, cwd=HERE)
        found = sorted((clone / "docs").glob("BENCHMARK_FABLE_5.2_AND_OPUS_5.6_*.md"))
        text = " ".join(found[0].read_text().split()) if found else ""
        check("publish: rows that the harness itself wrote give a page and records too", r.returncode == 0 and "2 of 20 are there" in text and "1 for `limit`" in text, (r.stdout + r.stderr)[-1500:] + text[:600])
        tests("rows of the harness")
        file = c.out / "code/rule.py"
        file.write_text(file.read_text().replace("LEAST = 16", "LEAST = 6"))
        code, said, _ = publish(fable=.56, opus=.94)
        check("publish: with a changed rule it writes nothing", code == 1 and "aren't the frozen ones" in said and not git("status", "--porcelain"), said)
    finally:
        shutil.rmtree(home, ignore_errors=True)


def p_static():
    """What needs no session: the commands, the lists, the briefs, and that all of it is as in the published rounds."""
    sys.path.insert(0, str(conf.TREE / "bench"))
    import run, step  # noqa: E401
    priced = lambda path: subprocess.run(["git", "-C", str(conf.REPO), "show", f"{conf.PRICED}:{path}"], capture_output=True, text=True, check=True).stdout  # noqa: E731
    words = re.compile(r"\b(haiku|sonnet|opus|fable|model|effort|medium|xhigh|cheap\w*|token|cost|router|low|high)\b", re.I)
    for f in sorted((HERE / "commands").glob("*.md")):
        found = words.findall(f.read_text().split("---\n", 2)[2])
        check(f"static: {f.stem} names no model, effort or price", not found, str(found))
        check(f"static: {f.stem} is the command of the published round", f.read_text() == priced(f"bench/fable/commands/{f.name}"))
    ids, every = {t["id"]: t for t in run.load_tasks()}, conf.TASKS + conf.HARD
    check("static: every task is in the tree, 20 and the hard one", all(t["name"] in ids for t in every) and (len(conf.TASKS), len(conf.HARD)) == (20, 1), str([t["name"] for t in every if t["name"] not in ids]))
    check("static: the 21 tasks are those of the round on Fable, to the byte", step.tasks_hash(conf.TREE / "bench/tasks") == conf.TASKS_HASH, step.tasks_hash(conf.TREE / "bench/tasks"))
    check("static: no brief holds what a command would expand", not [t["name"] for t in every if re.search(r"[$@]|!`", ids[t["name"]]["brief"])])
    was = {(r["task"], r["side"]): r for r in csv.DictReader(priced("bench/fable/runs.csv").splitlines()) if r["step"] == "main" and not r["aside"]}
    lost = [t["name"] for t in every for side in ("plain", "plugin") for r in [was[t["name"], f"{side}-medium"]] if abs(float(r["usd"]) - t["usd"][f"{side}-fable"]) > .0051 or float(r["price_limit"]) != t["most"]["fable"]]
    check("static: the prices and the price limits in the Fable session are those of that round's runs at medium", not lost, str(lost))
    page = priced("docs/BENCHMARK_0.3.1.md")
    row = {m[0]: (float(m[1]), float(m[2])) for m in re.findall(r"\| `([\w-]+)` \| [^|]+ \| ([\d.]+) \| ([\d.]+) \|", page)}
    lost = [t["name"] for t in conf.TASKS if row.get(t["name"]) != (t["usd"]["plain-opus"], t["usd"]["plugin-opus"])]
    check("static: the prices in the Opus session are those of the page on that round", not lost, str(lost))
    price = {s: sum(sum(t["usd"].values()) * k for t in every) for s, k in (("main", 1), ("again", 2))}
    check(f"static: `main` may cost over three times the ${price['main']:.0f} that it should, and `again` more than all tasks twice more", conf.CEILING["main"] > 3 * price["main"] and conf.CEILING["again"] > price["again"] and sum(conf.CEILING.values()) <= conf.TOTAL)
    orders = step.arm_orders(len(conf.TASKS))
    check("static: each side stands as often in each place", all(sum(o[i] == a for o in orders) == len(conf.TASKS) / 4 for a in conf.ARMS for i in range(4)))
    check("static: and follows each other side as often", all(sum(o[i:i + 2] == [a, b] for o in orders for i in range(3)) == len(conf.TASKS) / 4 for a in conf.ARMS for b in conf.ARMS if a != b))
    check("static: no side sets an option of the plugin or an effort, and both sessions have both sides", all(set(a) == {"plugin", "effort", "model"} and a["effort"] is None for a in conf.ARMS.values()) and {(a["plugin"], a["model"]) for a in conf.ARMS.values()} == {(p, m) for p in (True, False) for m in (conf.FABLE, conf.OPUS)})
    here = {p.relative_to(HERE).as_posix() for p in HERE.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    check("static: every file of this folder is among those that are frozen", here == set(conf.FROZEN), str(here ^ set(conf.FROZEN)))
    options = json.loads((conf.TREE / "plugins/model-router/.claude-plugin/plugin.json").read_text())["userConfig"]
    check("static: session_routing is off as the build comes", options["session_routing"]["default"] == "off")
    given, none = (subprocess.run([sys.executable, "-B", str(HERE / "conf.py")], env={**os.environ, "REAL_OUT": out}, capture_output=True, text=True).stdout.strip() for out in ("/tmp/x", ""))
    own = re.fullmatch(r".*/\.config/model-router-bench/results/\d{4}-\d\d-\d\d-agents", none) or none == str(HERE.parent)  # the frozen copy belongs to the folder it lies in
    check("static: the results go where REAL_OUT says, and else to a folder of the day", given == "/tmp/x" and own, none)


def p_keys(part=0, of=1):
    """Every check in this machine's sandbox takes the task's solution and refuses the shipped folder; and the visible look agrees."""
    import loop, run  # noqa: E401
    ids = {t["id"]: t for t in run.load_tasks()}
    for name in sorted(conf.tasks())[part::of]:
        begin = time.time()
        task, tmp = ids[name], Path(tempfile.mkdtemp(dir=run.runs_folder()))
        try:
            got = []
            for solved in (True, False):
                work = tmp / f"w{solved}"
                shutil.copytree(task["dir"] / "repo", work)
                (work / ".claude/commands").mkdir(parents=True)
                (work / ".claude/commands/x.md").write_text("x")
                if solved:
                    shutil.copytree(task["dir"] / "solution", work, dirs_exist_ok=True)
                (tmp / "answer").write_text("Here it is.\n\nDONE")
                g = loop.grade(task, work, tmp / "answer", tmp)
                got += [g.verdict, bool(loop.seen(task, work, {}, "Here it is.\n\nDONE", None, 60)), g.sandbox]
            check(f"keys: {name} ({time.time() - begin:.0f} s)", got == ["pass", False, "sandbox-exec", "fail", True, "sandbox-exec"], f"{got}")
        finally:
            run.remove_tree(tmp)


def p_sim():
    r = subprocess.run([sys.executable, "-B", str(HERE / "sim.py"), "check"], capture_output=True, text=True)
    check("sim: the error rates in RULES.md are what the rule's own code gives", r.returncode == 0, r.stdout[-900:] + r.stderr[-600:])


def p_real():
    """The real Claude Code, shut in, with api.py for the API. Its folder stays if something was wrong."""
    home = Path(tempfile.mkdtemp(prefix="mr-real-", dir="/private/tmp"))  # not in the results folder, which this claude can't read
    try:
        real(home)
    finally:
        if bad:
            print(f"     what was sent is in {home}")
        else:
            shutil.rmtree(home, ignore_errors=True)


def real(home) -> None:
    """One task on all four sides: that the command is expanded, what each request goes out on, and that each plugin session reads the guide meant for its model, under the
    list of agents and nowhere else."""
    log = home / "api"
    c = Case("real", {}, ["config-tenant-limits"], at=home)
    api = subprocess.Popen([sys.executable, "-B", str(HERE / "api.py"), str(log), str(conf.TREE / "bench/tasks"), "{}"])
    try:
        waits(c, lambda: (log / "port").is_file() and (log / "port").read_text())
        c.env = {k: v for k, v in c.env.items() if not k.startswith("FAKE") and k != "REAL_CLAUDE"}
        c.env["REAL_API"] = f"http://127.0.0.1:{(log / 'port').read_text()}"
        c.freeze()
        c.go("main")
    finally:
        api.kill()
    rows, aside, _ = c.sound("real", runs=4)
    check("real: all four sides do the task, and nothing is set aside", c.code == 0 and not aside and all(r["solved"] and r["agents"] == 1 for r in rows), c.said + str([(r["arm"], r["aside"], r.get("error"), [t["subtype"] for t in r["turns"]]) for r in aside + rows]))
    sent = [json.loads(p.read_text()) for p in sorted(log.glob("*.json"))]
    check("real: no request had a login or a key", sent and all(s["key"] in ("none", None) and not s["login"] for s in sent))
    wire = [s["body"] for s in sent if s["path"].startswith("/v1/messages") and "count_tokens" not in s["path"] and s["body"].get("tools")]
    check("real: each request is on its session's model at medium", wire and {(b["model"], (b.get("output_config") or {}).get("effort")) for b in wire} == {(conf.FABLE, "medium"), (conf.OPUS, "medium")}, str(collections.Counter((b["model"], str(b.get("output_config"))) for b in wire)))
    first = {}  # the first request of each conversation, by its folder
    for b in wire:
        if "for the made-up model" not in json.dumps(b["messages"][:2]):
            first.setdefault(re.search(r"Primary working directory: ([^\\\"]+)", json.dumps(b))[1], b)
    texts = lambda b: [p["text"] for m in b["messages"] for p in (m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]) if p.get("type") == "text"]  # noqa: E731
    guide = lambda b: next((t for t in texts(b) if "## Which model" in t), None)  # noqa: E731
    pairs = {m: sorted((b for b in first.values() if b["model"] == m), key=lambda b: guide(b) is not None) for m in (conf.FABLE, conf.OPUS)}
    check("real: in each session one side has the guide and the other hasn't", all([guide(b) is not None for b in v] == [False, True] for v in pairs.values()), str({m: [guide(b) is not None for b in v] for m, v in pairs.items()}))
    if not all(len(v) == 2 and guide(v[1]) for v in pairs.values()):
        return
    fable, opus = (guide(pairs[m][1]) for m in (conf.FABLE, conf.OPUS))
    check("real: it stands under the list of agents", all("Available agent types" in t.split("## Which model")[0] for t in (fable, opus)), fable[:400])
    check("real: and in no tool and no system prompt, which are the same on both sides", all("## Which model" not in json.dumps([b["tools"], b.get("system")]) for v in pairs.values() for b in v) and all(json.dumps(v[0]["tools"]) == json.dumps(v[1]["tools"]) for v in pairs.values()))
    check("real: in the Fable session it has a line for `opus`, and in the Opus session none", "\n- `opus`:" in fable and "\n- `opus`:" not in opus and "\n- `sonnet`:" in opus and "leave `model` out" in opus, opus[-1500:])


PARTS = {k[2:]: v for k, v in globals().items() if k.startswith("p_") and k != "p_keys"}
PARTS.update({f"keys{i}": (lambda i=i: p_keys(i, 8)) for i in range(8)})


def build() -> None:
    """The tree: the plugin, the bench and the tasks at the named commit, and the tasks that are drafts yet. Once `main` has a run it can't change. Before that it
    can, and the money spent so far stays on record, but the gate has to be passed again."""
    if any((conf.OUT / f / "main.jsonl").is_file() for f in ("rows", "aside")):
        sys.exit(f"`main` has runs in {conf.OUT}, so its files stay as they are. A changed plugin or rule is a new study in a folder of its own (REAL_OUT)")
    (conf.OUT / "FROZEN.json").unlink(missing_ok=True)
    shutil.rmtree(conf.TREE, ignore_errors=True)
    conf.TREE.mkdir(parents=True)
    tar = subprocess.run(["git", "-C", str(conf.REPO), "archive", conf.COMMIT, "bench", "tools", "plugins"], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(conf.TREE)], input=tar, check=True)
    for t in conf.TASKS + conf.HARD:
        if t["where"]:
            shutil.copytree(Path(t["where"]) / t["name"], conf.TREE / "bench/tasks" / t["name"], ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
    if not conf.FAKE and Path(conf.CLAUDE[0]).is_file() and not (conf.OUT / f"claude-{conf.VERSION}").exists():
        real = Path(conf.CLAUDE[0]).resolve()  # an update can delete that version: this copy of its folder can be put back then
        folder = next((p for p in real.parents if p.parent.name == "bundles"), None)
        shutil.copytree(folder, conf.OUT / f"claude-{conf.VERSION}" / folder.name, symlinks=True) if folder else shutil.copy(real, conf.OUT / f"claude-{conf.VERSION}")
    print(f"built from {conf.COMMIT}: " + subprocess.run(["git", "-C", str(conf.REPO), "log", "-1", "--format=%s", conf.COMMIT], capture_output=True, text=True).stdout.strip())


def free() -> int:
    begin = time.time()
    build()
    log = conf.OUT / "proofs"
    shutil.rmtree(log, ignore_errors=True)
    log.mkdir()
    def part(name):
        t = time.time()
        r = subprocess.run([sys.executable, "-B", __file__, name], capture_output=True, text=True)
        (log / f"{name}.txt").write_text(r.stdout + r.stderr)
        print(f"{'ok  ' if r.returncode == 0 else 'BAD '} {name:9} {r.stdout.count('ok   ')} proofs, {time.time() - t:.0f} s" + ("" if r.returncode == 0 else "\n" + "\n".join(x for x in (r.stdout + r.stderr[-1500:]).splitlines() if not x.startswith("ok"))[:3000]), flush=True)
        return r.returncode == 0
    with ThreadPoolExecutor(SIDE_BY_SIDE) as pool:
        good = all(list(pool.map(part, sorted(PARTS, key=lambda p: (not p.startswith("keys"), p)))))
    shutil.rmtree(DRY, ignore_errors=True)
    if not good:
        print("NOT FROZEN: no paid step will start")
        return 1
    import step
    code = conf.OUT / "code"
    if HERE != code:
        shutil.rmtree(code, ignore_errors=True)
        (code / "commands").mkdir(parents=True)
        for f in conf.FROZEN:
            shutil.copy(HERE / f, code / f)
    for f in ("rows", "aside"):
        if (conf.OUT / f / "gate.jsonl").is_file():  # an earlier gate was for other files
            (conf.OUT / "earlier" / time.strftime("%m%d-%H%M%S") / f).mkdir(parents=True)
            (conf.OUT / f / "gate.jsonl").rename(sorted((conf.OUT / "earlier").iterdir())[-1] / f / "gate.jsonl")
    (conf.OUT / "FROZEN.json").write_text(json.dumps(step.frozen_now(), indent=1))
    print(f"frozen in {time.time() - begin:.0f} s: {json.dumps(step.frozen_now())}\nfrom now on: {code}/run.sh gate")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["free"]:
        sys.exit(free())
    if sys.argv[1:] == ["build"]:
        build()
        sys.exit(0)
    for name in sys.argv[1:] or PARTS:
        PARTS[name]()
    sys.exit(bool(bad))
