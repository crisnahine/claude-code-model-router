"""Free proofs, with fake.py in claude's place. prove.py free: builds the tree, runs every part side by side and freezes. prove.py PART...: these alone."""
import json, os, re, shutil, signal, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import conf

HERE, DRY = conf.HERE, Path(os.environ.get("REAL_DRY") or conf.OUT / "dry")
SMALL = ["flags-safe-to-remove", "on-call-pay-november", "queries-without-index", "two-welcome-mails"]  # quick checks: three with a file to write, one with shipped tests
bad = []


def check(what, ok, more="") -> None:
    print(("ok   " if ok else "BAD  ") + what + (f": {more}" if more and not ok else ""), flush=True)
    bad.extend([] if ok else [what])


class Case:
    """A results folder of its own, with a stand-in that goes wrong as `fake` says."""

    def __init__(self, name, fake=None, tasks=SMALL[1:], usd=None, **test):
        self.out = DRY / name
        shutil.rmtree(self.out, ignore_errors=True)
        (self.out / "state").mkdir(parents=True)
        (self.out / "tree").symlink_to(conf.TREE.resolve())
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("REAL_", "FAKE", "ANTHROPIC_"))}, "REAL_OUT": str(self.out), "REAL_CLAUDE": f"{sys.executable} {HERE / 'fake.py'}",
                    "REAL_AWAKE": "", "CLAUDE_CODE_OAUTH_TOKEN": "dry-run", "FAKE_STATE": str(self.out / "state"), "FAKE_TREE": str(conf.TREE.resolve()), "FAKE_OUT": str(self.out),
                    "FAKE_USD": json.dumps(usd or {"plain": .6, "plugin": .4, "sonnet": .3})}
        self.test = {"TASKS": [t for t in conf.TASKS if t["name"] in tasks], "RUNS": 1, "AT_ONCE": 3, "PAUSE": 0, "POLL": .3, **test}
        self.fake(None)
        self.python("import json, conf, step; json.dump(step.frozen_now(), open(conf.OUT / 'FROZEN.json', 'w'))")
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
        check(f"{what}: the ceiling holds", spent <= {**conf.CEILING, **self.test.get("CEILING", {})}[step] + 1e-9, f"${spent:.2f}")
        return rows, aside, book


def by(rows, task, arm):
    return next((r for r in rows if r["task"] == task and r["arm"] == arm), None)


# ---- one case for each thing that can happen

def p_clean():
    c = Case("clean", {}, SMALL, RUNS=2)
    c.go("read")
    check("clean: before the step is closed nothing by arm is shown", "sonnet" not in c.said and "COST" not in c.said, c.said)
    c.go("main")
    check("clean: main is whole", c.code == 0 and "main: whole" in c.said, c.said)
    check("clean: its log names no arm and no price of one", not re.search(r"plain|plugin|sonnet", c.said), c.said)
    rows, aside, book = c.sound("clean", runs=24)
    check("clean: every run is solved at once, none set aside", all(r["solved"] and len(r["turns"]) == 1 for r in rows) and not aside)
    agents = [w for r in rows for w in r["who"] if w["who"] == "agent"]
    check("clean: each agent has type, model, effort, tokens, cost, time and kind", len(agents) == 72 and all(w["type"] and w["models"] and w["efforts"] and w["tokens"]["output"] and w["usd"] and w["seconds"] is not None and w["kind"] for w in agents))
    mains = {a: {m for r in rows if r["arm"] == a for w in r["who"] if w["who"] == "main" for m in w["models"]} for a in conf.ARMS}
    check("clean: the conversation's own model is on record, also where the plugin chose it", mains == {"plain": {conf.OPUS}, "plugin": {conf.SONNET}, "sonnet": {conf.SONNET}}, str(mains))
    check("clean: main, agents and what no transcript shows add up to the run", all(abs(sum(w["usd"] for w in r["who"]) + r["unseen"] - r["usd"]) < 1e-4 for r in rows))
    check("clean: the plugin's own request is in its price, and nobody else has one", all(abs(r["unseen"] - (.001 if r["arm"] == "plugin" else 0)) < 1e-5 for r in rows), str([(r["arm"], r["unseen"]) for r in rows]))
    check("clean: every row has the hashes of the plugin and the rules", all(r["plugin_hash"] and r["rules_hash"] and r["plugin_commit"] == conf.COMMIT for r in rows))
    left = c.go("left").said
    c.go("main")
    check("clean: a second start pays nothing", "nothing left to run" in c.said and c.go("left").said == left)
    c.go("read")
    check("clean: read gives the result", "RESULT over 4 of 4" in c.said and "Too few tasks" not in c.said.split("VERDICT")[0] and "ALWAYS" in c.said, c.said)


def p_same():
    c = Case("same", {"on-call-pay-november|plugin": ["visible", "ok"], "queries-without-index|plain": ["notdone", "notdone", "ok"]}, SMALL[1:3]).go("main")
    rows, _, _ = c.sound("same", runs=6)
    r = by(rows, "on-call-pay-november", "plugin")
    check("same: a missing file is mended by a follow-up in the same session", [t["how"] for t in r["turns"]] == ["first", "same"] and r["turns"][0]["session"] == r["turns"][1]["session"] and r["solved"] and "isn't there" in r["turns"][0]["wrong"])
    check("same: both turns are in its cost, each once, and what no transcript shows too", abs(r["usd"] - sum(t["usd"] for t in r["turns"]) - .002) < 1e-4 and r["turns"][1]["usd"] > 0, f"{r['usd']} {r['unseen']}")
    r = by(rows, "queries-without-index", "plain")
    check("same: a session that says it isn't done gets a second follow-up", [t["how"] for t in r["turns"]] == ["first", "same", "same"] and r["mended_by"] == "same" and r["unseen"] < 1e-5)


def p_new():
    c = Case("new", {"two-welcome-mails|sonnet": ["visible", "visible", "visible", "ok"], "on-call-pay-november|plain": ["visible"], "on-call-pay-november|plugin": ["visible"]}, SMALL[1:2] + SMALL[3:]).go("main")
    rows, _, _ = c.sound("new", runs=6)
    r = by(rows, "two-welcome-mails", "sonnet")
    check("new: a visible failure goes back twice, then a new session mends it", [t["how"] for t in r["turns"]] == ["first", "same", "same", "new"] and r["turns"][3]["session"] != r["turns"][0]["session"] and r["mended_by"] == "new" and r["solved"])
    check("new: the message holds what the person saw", "No file was changed" in (r["turns"][0]["wrong"] or "") or "fails" in (r["turns"][0]["wrong"] or ""), str(r["turns"][0]["wrong"]))
    check("new: all sessions are in its cost", abs(r["usd"] - sum(t["usd"] for t in r["turns"])) < 1e-4)
    r, p = (by(rows, "on-call-pay-november", a) for a in ("plain", "plugin"))
    check("new: what is never mended ends after four sessions, unsolved", len(r["turns"]) == 4 and not r["solved"] and not r["visible_ok"])
    check("new: what no transcript shows is counted once a start", abs(p["unseen"] - .004) < 1e-5, str(p["unseen"]))
    got = c.python("import read; a = read.blocks()['on-call-pay-november']; print(round(read.cost(a, 'plain') / a[0]['plain']['usd'], 6), round((read.cost(a, 'plugin') - a[0]['plugin']['usd']) / a[0]['plain']['usd'], 6))")
    check("new: and is charged one more plain run, in either arm", got.split() == ["2.0", "1.0"], got)


def p_hidden():
    c = Case("hidden", {"on-call-pay-november|plugin": ["hidden"], "queries-without-index|plain": ["hidden", "ok"]}, SMALL[1:], RUNS=3).go("main")
    rows, _, _ = c.sound("hidden", runs=27)
    r = by(rows, "on-call-pay-november", "plugin")
    check("hidden: a fault that nothing shows gets no follow-up, and isn't solved", len(r["turns"]) == 1 and r["visible_ok"] and not r["solved"])
    c.go("read")
    check("hidden: a task that the plugin fails is named", "on-call-pay-november: with Model Router 3 of 3 runs failed, and without it none." in c.said, c.said)
    check("hidden: a slip of plain's names nothing", "queries-without-index: with" not in c.said and "didn't win" in c.said, c.said)


def p_limit():
    c = Case("limit", {"on-call-pay-november|plugin": ["limit", "limit", "ok"], "on-call-pay-november|sonnet": ["agentlimit", "ok"], "on-call-pay-november|plain": ["visible", "limit", "ok"]}, SMALL[1:2]).go("main")
    rows, aside, book = c.sound("limit", runs=3)
    check("limit: runs that met one are set aside and run again", sorted(r["aside"] for r in aside) == ["agent_limit", "limit", "limit", "limit"] and all(r["solved"] for r in rows) and c.code == 0, c.said)
    check("limit: what they paid is on record", sum(r["usd"] for r in book if r["aside"]) > 0)
    c = Case("account", {"*|*": ["account"]}, SMALL[1:3]).go("main")
    check("account: three refusals of the account stop the step", c.code == 2 and len(c.lines("aside/main.jsonl")) <= 5 and "runs that are no result" in c.said, c.said)
    c = Case("forever", {"on-call-pay-november|*": ["limit"]}, SMALL[1:2], PAUSES=2).go("main")
    check("limit: one that doesn't pass ends the step, for a later start", c.code == 2 and "still met a limit" in c.said and not c.lines("rows/main.jsonl"), c.said)
    c.fake({})
    c.go("main")
    c.sound("limit, started again", runs=3)


def p_silent():
    """A plugin whose own request nobody sees may not have sorted at all: three such runs stop the step for a look."""
    c = Case("silent", {"*|plugin": ["unsorted"]}, SMALL, RUNS=3).go("main")
    check("silent: three runs without a sorting stop the step", c.code == 2 and "sorted nothing" in c.said and "runs still missing" in c.said, c.said)
    c.go("main", REAL_LOOKED="ok")
    c.sound("silent, looked at", runs=36)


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
    rows, aside, book = c.sound("kill", runs=6)
    check("kill: the start after it ends the sessions left running", still and not any(subprocess.run(["ps", "-p", str(h["session"])], capture_output=True).returncode == 0 for h in at))
    check("kill: their money is read from their transcripts", sorted(r["aside"] for r in aside) == ["killed", "killed"] and all(r["usd"] > 0 for r in aside) and {r["id"] for r in aside} == {h["id"] for h in at})
    check("kill: their folders are gone", not any(Path(h["scratch"]).exists() for h in at))


def p_kill_one():
    c = Case("killone", {"on-call-pay-november|*": ["dear"]}, SMALL[1:3], usd={a: .01 for a in conf.ARMS})
    p = c.begin("main")
    waits(c, lambda: any(h["task"].startswith("on-call-pay-november") for h in working(c)))
    h = next(h for h in working(c) if h["task"].startswith("on-call-pay-november"))
    os.kill(h["pid"], signal.SIGKILL)
    p.communicate()
    check("killone: the step puts a killed process's run on record itself", [r["aside"] for r in c.lines("aside/main.jsonl")] == ["killed"])
    c.fake({})
    c.go("main")
    c.sound("killone", runs=6)
    # a kill between the money and the row, and one in the middle of a line
    book = c.out / "money.jsonl"
    lost = json.loads(book.read_text().splitlines()[-1])
    rows = (c.out / "rows/main.jsonl").read_text().splitlines()
    (c.out / "rows/main.jsonl").write_text("\n".join(r for r in rows if json.loads(r)["id"] != lost["id"]) + '\n{"id": "cut sho')
    (c.out / "holds" / f"main~x~1.json").write_text(json.dumps({"step": "main", "task": "x", "run": 3.0, "rest": 0, "pid": 1, "born": "never", "id": lost["id"]}))
    before = c.python("import money; print(round(money.left('main'), 4))")
    c.go("main")
    check("killone: money written before a kill isn't counted again with its hold", abs(float(before) - (conf.CEILING["main"] - sum(r["usd"] for r in map(json.loads, book.read_text().splitlines()[:-1]) if r["step"] == "main"))) < .01, before)
    kept = [json.loads(x) for x in (c.out / "rows/main.jsonl").read_text().splitlines() if x.endswith("}")]
    check("killone: the lost row is run again, a torn line hurts nothing", c.code == 0 and len({(r["task"], r["arm"]) for r in kept}) == len(kept) == 6, c.said)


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
    c.sound("stop", runs=6)


def p_ceiling():
    c = Case("ceiling", {}, SMALL[1:], CEILING={"main": 3})
    c.go("main")
    check("ceiling: main doesn't start where its price passes what is left", c.code == 3 and "not started" in c.said and not c.lines("money.jsonl"), c.said)
    c = Case("ceiling2", {}, SMALL, usd={a: 2.4 for a in conf.ARMS}, RUNS=3, CEILING={"main": 22})
    c.env["FAKE_SLEEP"] = "1"  # long enough for a look at what it spent
    c.go("main")
    rows, _, _ = c.sound("ceiling, reached between runs")
    count = {}
    for r in rows:
        count[r["task"], r["run"]] = count.get((r["task"], r["run"]), 0) + 1
    whole = {t for (t, _), n in count.items() if n == 3}
    check("ceiling: a dearer round ends under it", c.code == 3 and rows and len(rows) < 36, c.said)
    c.go("main")
    code, spent = c.code, sum(r["usd"] for r in c.lines("money.jsonl"))  # what others had set aside is free again, so a block may start and be ended
    check("ceiling: a second start passes it by no more than what a session may spend between two looks", code == 3 and spent <= 22 + 3 * conf.MARGIN, f"{code} ${spent:.2f}")
    rows, count = c.lines("rows/main.jsonl"), {}
    for r in rows:
        count[r["task"], r["run"]] = count.get((r["task"], r["run"]), 0) + 1
    whole = {t for (t, _), n in count.items() if n == 3}
    c.go("read")
    check("ceiling: the reading keeps to whole blocks", f"RESULT over {len(whole)} of 4 tasks, {sum(n == 3 for n in count.values())} blocks" in c.said and "too few" in c.said.lower(), c.said)
    c = Case("ceiling3", {"*|*": ["dear"]}, SMALL[1:2], CEILING={"main": 5})
    c.go("main")
    _, aside, _ = c.sound("ceiling, reached inside a run", runs=0)
    check("ceiling: a run that goes on spending is ended under it", c.code == 3 and [r["aside"] for r in aside] == ["ceiling"], c.said)


def p_time():
    c = Case("time", {"on-call-pay-november|plain": ["hang", "ok"]}, SMALL[1:2])
    c.test["TASKS"] = [{**t, "minutes": .05} for t in c.test["TASKS"]]
    c.fake({"on-call-pay-november|plain": ["hang", "ok"]})
    c.go("main")
    rows, _, _ = c.sound("time", runs=3)
    r = by(rows, "on-call-pay-november", "plain")
    check("time: a session past its time is told so and goes on in the same session", r["turns"][0]["ended_by"] == "time" and r["turns"][1]["how"] == "same" and r["solved"])
    c = Case("dear", {"on-call-pay-november|plugin": ["dear"]}, SMALL[1:2], STOP_USD=4)
    c.go("main")
    r = by(c.sound("dear", runs=3)[0], "on-call-pay-november", "plugin")
    check("dear: work that passes the most a run may cost counts as unsolved", r["turns"][0]["ended_by"] == "dear" and not r["solved"] and not r["visible_ok"])


def p_wrong():
    for does, why, arm in (("noplugin", "plugin_not_loaded", "plugin"), ("loweffort", "wrong_effort", "*"), ("othermodel", "wrong_model", "plain")):
        c = Case(does, {f"*|{arm}": [does]}, SMALL[1:]).go("main")
        aside = c.lines("aside/main.jsonl")
        check(f"{does}: is no result, and three stop the step", c.code == 2 and {r["aside"] for r in aside} == {why} and 3 <= len(aside) <= 6 and "runs that are no result" in c.said, c.said)
        check(f"{does}: none of them counts", not any(arm in ("*", r["arm"]) for r in c.lines("rows/main.jsonl")))


def p_changed():
    c = Case("changed", {}, SMALL[1:2])
    frozen = c.out / "FROZEN.json"
    for what in ("plugin_hash", "rules_hash", "code_hash", "tree_hash"):
        was = json.loads(frozen.read_text())
        frozen.write_text(json.dumps({**was, what: "0"}))
        c.go("main")
        check(f"changed: another {what} is refused", c.code == 1 and "run the free step first" in c.said and not c.lines("money.jsonl"), c.said)
        frozen.write_text(json.dumps(was))
    for f in ("rows", "aside"):
        (c.out / f).mkdir(exist_ok=True)
        (c.out / f / "main.jsonl").write_text("")
        said = c.python("import prove; prove.build()")
        check(f"changed: nothing is built anew once main has {f}", "stay as they are" in said and frozen.is_file(), said)
        (c.out / f / "main.jsonl").unlink()


def p_verdict():
    """The reading on made-up rows of all tasks: each word of the rule comes out where it should, as RULES.md has it."""
    import random
    c = Case("verdict", {}, [t["name"] for t in conf.TASKS], RUNS=4)
    frozen, m = json.loads((c.out / "FROZEN.json").read_text()), 4 * len(conf.TASKS)
    def rows(ratio, fails=(), leave=()):
        rng, out = random.Random(3), []
        for t in conf.TASKS:
            for arm in conf.ARMS:
                for n in range(4):
                    if (t["name"], arm, n) in leave:
                        continue
                    usd = t["usd"] * {"plugin": ratio, "sonnet": .5}.get(arm, 1) * rng.lognormvariate(0, .12)
                    out.append({**{k: frozen[k] for k in ("plugin_hash", "rules_hash", "code_hash")}, "id": f"{t['name']}{arm}{n}", "step": "main", "task": t["name"], "arm": arm, "run": n, "usd": usd, "unseen": 0, "visible_ok": True, "agents": 0, "seconds": 60,
                                "solved": (t["name"], arm, n) not in fails, "turns": [{"ended_by": None, "denied": 0, "seconds": 50}],
                                "who": [{"who": "main", "usd": usd, "models": {conf.SONNET if n % 2 else conf.OPUS: usd}, "efforts": {"medium": 1}}]})
        return out
    def read(rows_):
        (c.out / "rows").mkdir(exist_ok=True)
        (c.out / "rows/main.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_))
        return c.go("read").said
    names = [t["name"] for t in conf.TASKS]
    said = read(rows(.7))
    check("verdict: a ratio of 0.7 and all solved wins", "Model Router won" in said and "% less on average with Model Router" in said and f"With Model Router {m} of {m} runs were solved, and without it {m}" in said, said)
    check("verdict: what plain Sonnet did stands beside it", "for 0.5" in said and f"solved {m} of {m} runs" in said and "Against that Sonnet session the work cost 1.3" in said, said)
    check("verdict: and what the conversation ran on", f"opus-5-6 in {m // 2} of {m} runs" in said and f"sonnet-5-6 in {m // 2} of {m} runs" in said, said)
    said = read(rows(.7, {(names[0], "plugin", n) for n in range(4)}))
    check("verdict: a task lost four times is named", f"{names[0]}: with Model Router 4 of 4 runs failed" in said, said)
    said = read(rows(.7, {(t, "plugin", n) for t in names[:4] for n in range(4)}))
    check("verdict: a saving with four tasks lost is no win", "didn't win" in said and "solves fewer" in said, said)
    said = read(rows(.7, {(t, "plugin", n) for t in names[:12] for n in range(4)}))
    check("verdict: where it solves fewer it says so", "It solves fewer." in said and "didn't win" in said, said)
    said = read(rows(1.6))
    check("verdict: a ratio of 1.6 costs more", "% more on average with Model Router" in said and "didn't win" in said, said)
    said = read(rows(1.0))
    check("verdict: a ratio of 1 is no proven difference", "no proven difference in cost" in said and "didn't win" in said, said)
    said = read(rows(.7, leave={(names[1], "plain", 3)}))
    check("verdict: how often the first answer was right is told", f"already right in {m} of {m} runs with Model Router, in {m} without it" in read(rows(.7)), "")
    check("verdict: with one run missing nothing by arm is shown", "Nothing by arm is shown" in said and "COST" not in said and "won" not in said, said)
    frozen["rules_hash"] = "0"
    said = read(rows(.7))
    check("verdict: rows of another rule aren't read", "NO READING" in said and "COST" not in said, said)
    import read as reading
    text = " ".join((HERE / "RULES.md").read_text().split())
    plain = lambda s: re.sub(r"\{(\w+)[^}]*\}", lambda m: {"task": "TASK", "models": "MODELS"}.get(m[1], "N"), s)  # noqa: E731
    lost = [k for k, s in reading.SAY.items() if plain(s) not in text]
    check("verdict: every sentence the reading can say is in RULES.md, word for word", not lost, str(lost))


def p_static():
    """What needs no session: the lists, the briefs, the order."""
    sys.path.insert(0, str(conf.TREE / "bench"))
    import run, step
    ids = {t["id"]: t for t in run.load_tasks()}
    check("static: every task is in the tree", all(t["name"] in ids for t in conf.TASKS), str([t["name"] for t in conf.TASKS if t["name"] not in ids]))
    check("static: no task is there twice", len({t["name"] for t in conf.TASKS}) == len(conf.TASKS) >= 12)
    known = json.loads((conf.TREE / "plugins/model-router/.claude-plugin/plugin.json").read_text())["userConfig"]
    lost = [f"{o}={v}" for a in conf.ARMS.values() for o, v in (a.get("options") or {}).items() if v not in known.get(o, {}).get("options", [])]
    check("static: the plugin under test has each option that an arm sets", not lost, str(lost))
    said = [t["name"] for t in conf.TASKS if re.search(r"\b(haiku|sonnet|opus|fable|subagents?|model router|effort|tokens? budget)\b", ids[t["name"]]["brief"], re.I)]
    check("static: no brief names a model, an agent or an effort", not said, str(said))
    odd = [t["name"] for t in conf.TASKS if ids[t["name"]]["brief"].lstrip().startswith(("/", "!", "#"))]
    check("static: no brief starts as a command would", not odd, str(odd))
    blocks = step.groups()
    check("static: every task is once in every arm, as often as RUNS says", sorted((t, a, n) for t, runs in blocks for a, n in runs) == sorted((t["name"], a, n) for t in conf.TASKS for a in conf.ARMS for n in range(conf.RUNS)))
    check("static: each arm stands as often in each place", all(sum(runs[i][0] == a for _, runs in blocks) == len(blocks) / 3 for a in conf.ARMS for i in range(3)))
    check("static: and follows each other arm as often", len({sum([x for x, _ in runs][i:i + 2] == [a, b] for _, runs in blocks for i in range(2)) for a in conf.ARMS for b in conf.ARMS if a != b}) == 1)
    check("static: no task has its second run before all have their first", [n for _, runs in blocks for _, n in runs[:1]] == sorted(n for _, runs in blocks for _, n in runs[:1]))


def p_keys(part=0, of=1):
    """Every check in this machine's sandbox takes the task's solution and refuses the shipped folder; and the visible look agrees."""
    import tempfile
    import loop, run  # noqa: E401
    ids = {t["id"]: t for t in run.load_tasks()}
    names = sorted(t["name"] for t in conf.TASKS)[part::of]
    def look(name):
        begin = time.time()
        task, tmp = ids[name], Path(tempfile.mkdtemp(dir=run.runs_folder()))
        try:
            got = []
            for solved in (True, False):
                work = tmp / f"w{solved}"
                shutil.copytree(task["dir"] / "repo", work)
                if solved:
                    shutil.copytree(task["dir"] / "solution", work, dirs_exist_ok=True)
                    if (work / "remove.txt").is_file():  # what the solution deletes
                        for gone in (work / "remove.txt").read_text().split():
                            (work / gone).unlink()
                        (work / "remove.txt").unlink()
                (tmp / "answer").write_text("Here it is.\n\nDONE")
                g = loop.grade(task, work, tmp / "answer", tmp)
                got += [g.verdict, bool(loop.seen(task, work, {}, "Here it is.\n\nDONE", None, 60)), g.sandbox]
            return name, got == ["pass", False, "sandbox-exec", "fail", True, "sandbox-exec"], f"{got}", time.time() - begin
        finally:
            run.remove_tree(tmp)
    with ThreadPoolExecutor(3) as pool:
        for name, ok, got, took in pool.map(look, names):
            check(f"keys: {name} ({took:.0f} s)", ok, got)


def p_signal():
    """A check that something else on the machine ended is run again, and only one that ends so each time fails the work."""
    import tempfile
    import loop, run  # noqa: E401
    with tempfile.TemporaryDirectory(dir=run.runs_folder()) as tmp:
        work, real = Path(tmp) / "work", run.grade
        work.mkdir()
        for said, want, calls in ((["the check exited -15", "fine"], "pass", 2), (["the check exited -9"] * 3, "fail", 3), (["wrong"], "fail", 1)):
            left = list(said)
            run.grade = lambda *a: run.Grade("pass" if left[0] == "fine" else "fail", left.pop(0), "x")
            got = loop.grade({"dir": work}, work, work / "answer", Path(tmp))
            check(f"signal: {said} is graded {want}", got.verdict == want and len(said) - len(left) == calls, f"{got}")
        run.grade = real


def p_sim():
    r = subprocess.run([sys.executable, "-B", str(HERE / "sim.py"), "check"], capture_output=True, text=True)
    check("sim: the error rates in RULES.md are what the rule's own code gives", r.returncode == 0, r.stdout[-600:] + r.stderr[-600:])


PARTS = {k[2:]: v for k, v in globals().items() if k.startswith("p_") and k != "p_keys"}
PARTS.update({f"keys{i}": (lambda i=i: p_keys(i, 8)) for i in range(8)})


def build() -> None:
    """The tree: the plugin and the bench at the named commit, and the tasks. Once `main` has a run it can't change."""
    if any((conf.OUT / f / "main.jsonl").is_file() for f in ("rows", "aside")):
        sys.exit(f"`main` has runs in {conf.OUT}, so its files stay as they are. A changed plugin or rule is a new study in a folder of its own (REAL_OUT)")
    (conf.OUT / "FROZEN.json").unlink(missing_ok=True)
    shutil.rmtree(conf.TREE, ignore_errors=True)
    conf.TREE.mkdir(parents=True)
    tar = subprocess.run(["git", "-C", str(conf.REPO), "archive", conf.COMMIT, "bench", "tools", "plugins"], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(conf.TREE)], input=tar, check=True)
    for t in conf.TASKS:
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
        good = all(list(pool.map(part, sorted(PARTS, key=lambda p: (not p.startswith("keys"), p)))))
    shutil.rmtree(DRY, ignore_errors=True)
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
    (conf.OUT / "FROZEN.json").write_text(json.dumps(step.frozen_now(), indent=1))
    print(f"frozen in {time.time() - begin:.0f} s: {json.dumps(step.frozen_now())}\nfrom now on: {code}/run.sh main")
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
