"""Free proofs, with fake.py in claude's place. prove.py free: builds the tree, runs every part side by side and freezes. prove.py PART...: these alone."""
import json, os, re, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import conf

HERE, DRY = conf.HERE, Path(os.environ.get("REAL_DRY") or conf.OUT / "dry")
SMALL = ["review-billing-change", "contract-renewals", "config-tenant-limits", "cachefix-stale-across-services"]  # quick checks, all four kinds of visible failure
bad = []
# The proofs keep the money of the round on Opus, which they were written for. Only prices and ceilings differ in this one.
WAS = {"CEILING": {"gate": 5, "levels": 0, "main": 330, "again": 95}, "TOTAL": 430, "STOP_USD": 20, "MARGIN": .5,
       "ON_FILE": {"xhigh": 2.15, "plugin-medium": .95, "plugin-xhigh": 1.0, "command": 1.0}}


def check(what, ok, more="") -> None:
    print(("ok   " if ok else "BAD  ") + what + (f": {more}" if more and not ok else ""), flush=True)
    bad.extend([] if ok else [what])


class Case:
    """A results folder of its own, with a stand-in that goes wrong as `fake` says."""

    def __init__(self, name, fake=None, tasks=SMALL[1:], usd=None, gate=True, **test):
        self.out = DRY / name
        shutil.rmtree(self.out, ignore_errors=True)
        (self.out / "state").mkdir(parents=True)
        (self.out / "tree").symlink_to(conf.TREE.resolve())
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("REAL_", "FAKE", "ANTHROPIC_"))}, "REAL_OUT": str(self.out), "REAL_CLAUDE": f"{sys.executable} {HERE / 'fake.py'}",
                    "REAL_AWAKE": "", "CLAUDE_CODE_OAUTH_TOKEN": "dry-run", "FAKE_STATE": str(self.out / "state"), "FAKE_TREE": str(conf.TREE.resolve()), "FAKE_OUT": str(self.out),
                    "FAKE_USD": json.dumps(usd or {"plain-medium": .75, "plugin-medium": .7, "plain-xhigh": 1.6, "plugin-xhigh": 1.3})}
        self.test = {"TASKS": [t for t in conf.TASKS if t["name"] in tasks], "HARD": [], "PAUSE": 0, "POLL": .3, **WAS, **test}
        self.fake(None)
        frozen = self.python("import json, conf, step; json.dump(step.frozen_now(), open(conf.OUT / 'FROZEN.json', 'w'))")
        if gate:
            self.go("gate")
            check(f"{name}: the gate before it passes", self.code == 0, self.said)
            shutil.rmtree(self.out / "state")
            (self.out / "state").mkdir()
        self.fake(fake)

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
    c = Case("clean", {}, SMALL)
    gate = c.lines("rows/gate.jsonl")
    check("clean: the gate mends its staged failure in the same session", [t["how"] for t in by(gate, conf.GATE, "plain-medium")["turns"]] == ["first", "same"])
    c.go("read")
    check("clean: before `main` nothing by arm is shown", "plain-" not in c.said and "COST" not in c.said, c.said)
    c.go("main")
    check("clean: main is whole", c.code == 0 and "main: whole" in c.said, c.said)
    check("clean: its log names no arm and no price of one", not re.search(r"(plain|plugin)-", c.said), c.said)
    rows, aside, book = c.sound("clean", runs=16)
    check("clean: every run is solved at once, none set aside", all(r["solved"] and len(r["turns"]) == 1 for r in rows) and not aside)
    agents = [w for r in rows for w in r["who"] if w["who"] == "agent"]
    check("clean: each agent has type, model, effort, tokens, cost, time and kind", len(agents) == 48 and all(w["type"] and w["models"] and w["efforts"] and w["tokens"]["output"] and w["usd"] and w["seconds"] is not None and w["kind"] for w in agents))
    check("clean: and so has the main conversation", all(any(w["who"] == "main" and w["usd"] and w["efforts"] == {("xhigh" if "xhigh" in r["arm"] else "medium"): 1} for w in r["who"]) for r in rows))
    check("clean: main and agents add up to the run", all(abs(sum(w["usd"] for w in r["who"]) - r["usd"]) < 1e-4 for r in rows))
    check("clean: every row has the hashes of the plugin and the rules", all(r["plugin_hash"] and r["rules_hash"] and r["plugin_commit"] == conf.COMMIT for r in rows))
    left = c.go("left").said
    c.go("main")
    check("clean: a second start pays nothing", "nothing left to run" in c.said and c.go("left").said == left)
    c.go("again")
    check("clean: nothing to run again", "nothing left to run" in c.said, c.said)
    c.go("read")
    check("clean: read gives the result", "RESULT over 4 of 4" in c.said and "can't show a loss of quality" in c.said and "ALWAYS" in c.said, c.said)


def p_same():
    c = Case("same", {"contract-renewals|plugin-xhigh": ["visible", "ok"], "config-tenant-limits|plain-medium": ["notdone", "notdone", "ok"]}, SMALL[1:3]).go("main")
    rows, _, _ = c.sound("same", runs=8)
    r = by(rows, "contract-renewals", "plugin-xhigh")
    check("same: a missing file is mended by a follow-up in the same session", [t["how"] for t in r["turns"]] == ["first", "same"] and r["turns"][0]["session"] == r["turns"][1]["session"] and r["solved"] and "isn't there" in r["turns"][0]["wrong"])
    check("same: both turns are in its cost, each once", abs(r["usd"] - sum(t["usd"] for t in r["turns"])) < 1e-4 and r["turns"][1]["usd"] > 0 and all(t["usd_gap"] < 1e-3 for t in r["turns"]))
    r = by(rows, "config-tenant-limits", "plain-medium")
    check("same: a session that says it isn't done gets a second follow-up", [t["how"] for t in r["turns"]] == ["first", "same", "same"] and r["mended_by"] == "same")


def p_new():
    c = Case("new", {"cachefix-stale-across-services|plain-xhigh": ["visible", "visible", "visible", "ok"], "contract-renewals|plain-medium": ["visible"]}, SMALL[1:2] + SMALL[3:]).go("main")
    rows, _, _ = c.sound("new", runs=8)
    r = by(rows, "cachefix-stale-across-services", "plain-xhigh")
    check("new: failing tests go back twice, then a new session mends them", [t["how"] for t in r["turns"]] == ["first", "same", "same", "new"] and r["turns"][3]["session"] != r["turns"][0]["session"] and r["mended_by"] == "new" and r["solved"], str([(t["how"], t["wrong"]) for t in r["turns"]]))
    check("new: the message holds what the shipped test printed", "test_checkout.py fails" in (r["turns"][0]["wrong"] or "") or "No file was changed" in (r["turns"][0]["wrong"] or ""))
    check("new: all sessions are in its cost", abs(r["usd"] - sum(t["usd"] for t in r["turns"])) < 1e-4)
    r = by(rows, "contract-renewals", "plain-medium")
    check("new: what is never mended ends after four sessions, unsolved", len(r["turns"]) == 4 and not r["solved"] and not r["visible_ok"])
    got = c.python("import read, step; a = read.whole()['contract-renewals']; print(read.cost(a, 'plain-medium') / a['plain-medium']['usd'], read.cost(a, 'plugin-medium') / a['plugin-medium']['usd'])")
    check("new: and is charged one more plain run", got.split() == ["2.0", "1.0"], got)


def p_hidden():
    c = Case("hidden", {"contract-renewals|plugin-xhigh": ["hidden"], "config-tenant-limits|plain-medium": ["hidden", "ok"]}, SMALL[1:3]).go("main")
    rows, _, _ = c.sound("hidden", runs=8)
    r = by(rows, "contract-renewals", "plugin-xhigh")
    check("hidden: a fault that nothing shows gets no follow-up, and isn't solved", len(r["turns"]) == 1 and r["visible_ok"] and not r["solved"])
    c.go("again")
    more = c.lines("rows/again.jsonl")
    check("hidden: again runs both tasks that decide, twice more on both sides", c.code == 0 and sorted((r["task"], r["arm"], r["run"]) for r in more) == sorted(
        (t, f"{s}-{e}", n) for t, e in (("contract-renewals", "xhigh"), ("config-tenant-limits", "medium")) for s in ("plain", "plugin") for n in (1, 2)), c.said)
    first = c.python("import read; print(read.deciding()[0][0])")
    check("hidden: the plugin's loss comes first", first.strip() == "contract-renewals", first)
    c.go("read")
    first = next((x for x in c.said.splitlines() if x.startswith(("QUALITY", "COST"))), "")
    check("hidden: a task the plugin fails three times stands first", "contract-renewals at xhigh: with Model Router 3 of 3 runs failed" in first, c.said)
    check("hidden: a slip that doesn't come back shows nothing", "config-tenant-limits at medium: one side alone solved it the first time" in c.said, c.said)


def p_limit():
    c = Case("limit", {"contract-renewals|plugin-medium": ["limit", "limit", "ok"], "contract-renewals|plain-xhigh": ["agentlimit", "ok"], "contract-renewals|plain-medium": ["visible", "limit", "ok"]}, SMALL[1:2]).go("main")
    rows, aside, book = c.sound("limit", runs=4)
    check("limit: runs that met one are set aside and run again", sorted(r["aside"] for r in aside) == ["agent_limit", "limit", "limit", "limit"] and all(r["solved"] for r in rows) and c.code == 0, c.said)
    check("limit: what they paid is on record", sum(r["usd"] for r in book if r["aside"]) > 0)
    c = Case("account", {"*|*": ["account"]}, SMALL[1:3], gate=False, CEILING={**WAS["CEILING"], "levels": 26}).go("levels")
    check("account: three refusals of the account stop the step", c.code == 2 and len(c.lines("aside/levels.jsonl")) <= 5 and "runs that are no result" in c.said, c.said)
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
    return [h for h in (json.loads(p.read_text()) for p in (c.out / "holds").glob("*.json")) if h.get("session") and list(Path(h["scratch"]).glob("config/projects/run/*.jsonl"))]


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
    check("ceiling: main doesn't start where its price passes what is left", c.code == 3 and "not started" in c.said and not c.lines("money.jsonl")[3:], c.said)
    c = Case("ceiling2", {"*|*": ["ok"]}, SMALL[1:], CEILING={**WAS["CEILING"], "main": 26})
    c.env["FAKE_USD"] = json.dumps({a: 3.4 for a in conf.ARMS})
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
    hard = [{**t, "screen": "x"} for t in conf.TASKS if t["name"] == SMALL[3]]
    c = Case("hard", {}, names + ["rules-service-credits", "review-dispatch-change"], HARD=hard, AT_ONCE=1).go("main")
    rows, _, _ = c.sound("hard", runs=20)
    order = list(dict.fromkeys(r["task"] for r in rows))
    check("hard: a hard task starts early where the money is there for all", order.index(SMALL[3]) == 3, str(order))
    c.go("read")
    check("hard: it is read apart from the verdict on cost", "RESULT over 4 of 4 tasks and 1 of 1 hard ones" in c.said and "4, and 12 are needed" in c.said, c.said)
    c = Case("hardlast", {}, names + ["rules-service-credits", "review-dispatch-change"], HARD=[{**hard[0], "usd": 2.5}], AT_ONCE=1, CEILING={**WAS["CEILING"], "main": 52})
    c.env["FAKE_USD"] = json.dumps({a: 1.9 for a in conf.ARMS})  # dearer than the forecast
    c.go("main")
    rows, _, _ = c.sound("hard, little money", runs=16)
    check("hard: when money gets short it waits, and the 16 are finished first", c.code == 3 and "the ceiling holds no more" in c.said and not any(r["task"] == SMALL[3] for r in rows), c.said)


def p_gatecut():
    c = Case("gatecut", {"*|plugin-xhigh": ["dear"]}, usd={"plain-medium": .75, "plain-xhigh": 1.6, "plugin-xhigh": .3}, gate=False).go("gate")
    check("gatecut: a gate whose last run meets its ceiling has seen the agents, or fails", c.code == 1 and "BAD  the command starts agents" in c.said, c.said)
    c.sound("gatecut", "gate", 2)
    c = Case("gatecut2", {"*|plugin-xhigh": ["late"]}, usd={"plain-medium": .75, "plain-xhigh": 1.6, "plugin-xhigh": 1.0}, gate=False).go("gate")
    c.sound("gatecut, late", "gate", 2)
    check("gatecut: cut after its agents started it passes", c.code == 0 and "it can start" in c.said and c.lines("aside/gate.jsonl")[0]["aside"] == "ceiling", c.said)


def p_time():
    tasks = [{**t, "minutes": .02} for t in conf.TASKS if t["name"] == "contract-renewals"]
    c = Case("time", {"contract-renewals|plain-medium": ["hang", "ok"], "contract-renewals|plugin-medium": ["dear"]}, usd={a: .75 for a in conf.ARMS}, STOP_USD=4)
    c.test["TASKS"] = [{**t, "minutes": .02 if t["name"] == "contract-renewals" else 60} for t in c.test["TASKS"] if t["name"] == "contract-renewals"]
    c.fake({"contract-renewals|plain-medium": ["hang", "ok"]})
    c.go("main")
    rows, _, _ = c.sound("time", runs=4)
    r = by(rows, "contract-renewals", "plain-medium")
    check("time: a session past its time is told so and goes on in the same session", r["turns"][0]["ended_by"] == "time" and r["turns"][1]["how"] == "same" and r["solved"])
    c = Case("dear", {"contract-renewals|plugin-medium": ["dear"]}, SMALL[1:2], usd={a: .75 for a in conf.ARMS}, STOP_USD=4)
    c.go("main")
    r = by(c.sound("dear", runs=4)[0], "contract-renewals", "plugin-medium")
    check("dear: work that passes the most a run may cost counts as unsolved", r["turns"][0]["ended_by"] == "dear" and not r["solved"] and not r["visible_ok"])


def p_wrong():
    for does, why in (("noplugin", "plugin_not_loaded"), ("loweffort", "wrong_effort"), ("nocommand", "no_command")):
        c = Case(does, {"*|plugin-xhigh" if does == "noplugin" else "*|*": [does]}, SMALL[1:3]).go("main")
        aside = c.lines("aside/main.jsonl")
        check(f"{does}: is no result, and three stop the step", c.code == 2 and {r["aside"] for r in aside} == {why} and 3 <= len(aside) <= 5 and "runs that are no result" in c.said, c.said)
        check(f"{does}: none of them counts", not any(r["arm"] == "plugin-xhigh" for r in c.lines("rows/main.jsonl")))


def p_idle():
    c = Case("idle", {"*|plain-xhigh": ["idle"]}, SMALL, gate=False)
    c.go("gate")
    check("idle: an arm that starts no agents fails the gate", c.code == 1 and "BAD  the command starts agents" in c.said, c.said)
    c.go("main")
    check("idle: and main doesn't start without it", c.code != 0 and "gate hasn't passed" in c.said and not c.lines("rows/main.jsonl"), c.said)
    c = Case("idle2", {"*|plugin-medium": ["idle"]}, SMALL, AT_ONCE=1).go("main")
    check("idle: in main it stops the step after three tasks", c.code == 2 and "started no agent" in c.said, c.said)
    c.go("main", REAL_LOOKED="ok")
    rows, _, _ = c.sound("idle, looked at", runs=16)
    check("idle: such runs count, and the row says so", c.code == 0 and all(r["agents"] == (0 if r["arm"] == "plugin-medium" else 3) for r in rows))


def p_levels():
    names = ("config-tenant-limits", "rules-service-credits")
    c = Case("levels", {"config-tenant-limits|claude-haiku-5-5": ["hidden"]}, usd={"claude-haiku-5-5": .1, "claude-sonnet-5-6": .3, "claude-opus-5-6": .6}, gate=False,
             LISTS=[t for t in conf.LISTS if t["name"] in names], CEILING={**WAS["CEILING"], "levels": 26}).go("levels")
    rows, _, _ = c.sound("levels", "levels", 18)
    check("levels: single agents, no command, three runs at each of three models", c.code == 0 and all(r["agents"] == 0 and r["command"] is None and set(r["who"][0]["models"]) == {conf.LEVELS[r["arm"]][0]} for r in rows), c.said)
    c.go("read")
    check("levels: the reading names the model that misses more", "haiku-medium missed +" in c.said and "MORE THAN 2" in c.said, c.said)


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
    """The reading on made-up rows of all 17 tasks: each word of the rule comes out where it should, as RULES.md has it."""
    import random
    c = Case("verdict", {}, [t["name"] for t in conf.TASKS], gate=False, HARD=conf.HARD)
    def rows(ratio, fails=()):
        rng, out = random.Random(3), []
        for t in conf.TASKS + conf.HARD:
            for arm in conf.ARMS:
                usd = t["usd"] * (2.15 if "xhigh" in arm else 1) * (ratio if "plugin" in arm else 1) * rng.lognormvariate(0, .12)
                ok = (t["name"], arm) not in fails
                out.append({"id": f"{t['name']}{arm}", "step": "main", "task": t["name"], "arm": arm, "run": 0, "usd": usd, "visible_ok": True, "solved": ok, "agents": 1, "seconds": 60, "turns": [{}],
                            "grade": {"score": {"found": 9 + ok, "of": 10, "stray": 0}}, "who": [{"who": "main", "usd": usd / 2}, {"who": "agent", "usd": usd / 2, "models": {conf.MODEL: usd / 2}, "efforts": {"medium": 1}, "kind": "review"}]})
        return out
    def read(rows_):
        (c.out / "rows").mkdir(exist_ok=True)
        (c.out / "rows/main.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_))
        return c.go("read").said
    said = read(rows(.6))
    check("verdict: a ratio of 0.6 costs less at both efforts", said.count("% less with Model Router until it was solved") == 2 and "can't show a loss" in said, said)
    check("verdict: the plugin at xhigh against plain at medium is there", "in a session at xhigh the work cost 1." in said, said)
    check("verdict: and what is on file for a plain request", "typed plainly" in said)
    said = read(rows(1.6))
    check("verdict: a ratio of 1.6 costs more", said.count("% more with Model Router until it was solved") == 2, said)
    said = read(rows(1.0, {("licence-inventory", "plugin-xhigh")}))
    check("verdict: a ratio of 1 is no proven difference", said.count("no proven difference in cost") == 2, said)
    check("verdict: a task that one side alone solved waits for `again`, and nobody says all was solved", "It decides nothing until" in said and "can't show a loss" not in said, said)
    said = read([r for r in rows(.6) if (r["task"], r["arm"]) != ("contract-renewals", "plain-xhigh")])
    check("verdict: with one arm of one task missing nothing by arm is shown", "Nothing by arm is shown" in said and "COST" not in said and "plugin-" not in said, said)
    import read as reading
    text = " ".join((HERE / "RULES.md").read_text().split())
    plain = lambda s: re.sub(r"\{(\w+)[^}]*\}", lambda m: {"effort": "EFFORT", "task": "TASK"}.get(m[1], "N"), s)  # noqa: E731
    lost = [k for k, s in reading.SAY.items() if plain(s) not in text]
    check("verdict: every sentence the reading can say is in RULES.md, word for word", not lost, str(lost))


def p_static():
    """What needs no session: the commands, the lists, the briefs."""
    sys.path.insert(0, str(conf.TREE / "bench"))
    import run
    words = re.compile(r"\b(haiku|sonnet|opus|fable|model|effort|medium|xhigh|cheap\w*|token|cost|router|low|high)\b", re.I)
    for f in sorted((HERE / "commands").glob("*.md")):
        found = words.findall(f.read_text().split("---\n", 2)[2])
        check(f"static: {f.stem} names no model, effort or price", not found, str(found))
    ids = {t["id"]: t for t in run.load_tasks()}
    every = conf.TASKS + conf.HARD + conf.LISTS
    check("static: every task is in the tree", all(t["name"] in ids for t in every), str([t["name"] for t in every if t["name"] not in ids]))
    check("static: every hard task has its paid screen", all(t["screen"] for t in conf.HARD))
    check("static: no brief holds what a command would expand", not [t["name"] for t in every if t["command"] and re.search(r"[$@]|!`", ids[t["name"]]["brief"])])
    check("static: each step's ceiling is under the total", sum(WAS["CEILING"][s] for s in ("gate", "levels", "main")) <= conf.TOTAL)
    import step
    orders = step.arm_orders(len(conf.TASKS))
    check("static: each arm stands as often in each place", all(sum(o[i] == a for o in orders) == len(conf.TASKS) / 4 for a in conf.ARMS for i in range(4)))
    check("static: and follows each other arm as often", all(sum(o[i:i + 2] == [a, b] for o in orders for i in range(3)) == len(conf.TASKS) / 4 for a in conf.ARMS for b in conf.ARMS if a != b))


SLOW = ("refactor-live-board",)  # its check takes two minutes, since what it checks is speed. `prove.py slow` runs it alone, `free` doesn't


def p_keys(part=0, of=1, slow=False):
    """Every check in this machine's sandbox takes the task's solution and refuses the shipped folder; and the visible look agrees."""
    import tempfile
    import loop, run  # noqa: E401
    ids = {t["id"]: t for t in run.load_tasks()}
    names = sorted({t["name"] for t in conf.TASKS + conf.HARD + conf.LISTS if (t["name"] in SLOW) == slow})[part::of]
    def look(name):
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
            return name, got == ["pass", False, "sandbox-exec", "fail", True, "sandbox-exec"], f"{got}", time.time() - begin
        finally:
            run.remove_tree(tmp)
    with ThreadPoolExecutor(3) as pool:
        for name, ok, got, took in pool.map(look, names):
            check(f"keys: {name} ({took:.0f} s)", ok, got)


def p_sim():
    r = subprocess.run([sys.executable, "-B", str(HERE / "sim.py"), "check"], capture_output=True, text=True)
    check("sim: the error rates in RULES.md are what the rule's own code gives", r.returncode == 0, r.stdout[-600:] + r.stderr[-600:])


PARTS = {k[2:]: v for k, v in globals().items() if k.startswith("p_") and k != "p_keys"}
PARTS["slow"] = lambda: p_keys(slow=True)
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
    for t in conf.TASKS + conf.HARD + conf.LISTS:
        if t["where"]:
            shutil.copytree(Path(t["where"]).expanduser() / t["name"], conf.TREE / "bench/tasks" / t["name"], ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True)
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
    with ThreadPoolExecutor(6) as pool:
        good = all(list(pool.map(part, sorted(set(PARTS) - {"slow"}, key=lambda p: (not p.startswith("keys"), p)))))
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
