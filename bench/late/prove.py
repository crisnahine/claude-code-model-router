"""Free proofs. prove.py free: builds the tree and the project, runs every part and freezes. prove.py PART...: these alone, on the tree that is there.
fake.py stands in for claude; in the part `real` api.py stands in for the API and the claude is the real one, shut in: no network but this machine's own, no login."""
import json, os, re, shutil, signal, subprocess, sys, threading, time
from pathlib import Path

import answers, bases, conf, rule

HERE, TMP = conf.HERE, conf.TMP
QUICK = ["research-rolled-back-limits", "finance-ledger-reconcile", "vendor-fields-extract", "config-service-timeouts"]  # one file to write, and a check of a second
bad = []


def check(what, ok, more="") -> None:
    print(("ok   " if ok else "BAD  ") + what + (f": {more}" if more and not ok else ""), flush=True)
    bad.extend([] if ok else [what])


class Case:
    """A results folder of its own, with a stand-in that goes wrong as `fake` says."""

    def __init__(self, name, fake=None, tasks=QUICK[:3], usd=None, real=None, **test):
        self.out = TMP / name
        shutil.rmtree(self.out, ignore_errors=True)
        (self.out / "state").mkdir(parents=True)
        (self.out / "tree").symlink_to(conf.TREE.resolve())
        self.env = {**{k: os.environ[k] for k in conf.SMALL if k in os.environ}, "REAL_OUT": str(self.out), "REAL_AWAKE": "", "CLAUDE_CODE_OAUTH_TOKEN": "dry-run"}
        if real:
            self.env.update(REAL_API=real)
        else:
            self.env.update(REAL_CLAUDE=f"{sys.executable} {HERE / 'fake.py'}", FAKE_STATE=str(self.out / "state"), FAKE_TREE=str(conf.TREE.resolve()),
                            FAKE_USD=json.dumps({"base": .3, "sonnet": .1, "opus": .2, **(usd or {})}))
        self.test = {"LATE": {t: conf.LATE[t] for t in tasks}, "PAUSE": 0, "POLL": .3, **test}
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
        return [json.loads(x) for x in path.read_text().split("\n") if x] if path.is_file() else []

    def rows(self, step="main"):
        return self.lines(f"rows/{step}.jsonl")

    def run(self, task, base, model, step="main"):
        return next((r for r in self.rows(step) if (r["task"], r["base"], r["model"]) == (task, base, model)), {})

    def starts(self):
        """How often each prompt was sent, by task, base and model."""
        return {tuple(p.name.split("~")): len(p.read_text()) for p in (self.out / "state").glob("*~*")}

    def spent(self):
        return sum(r["usd"] for r in self.lines("money.jsonl"))

    def sound(self, what, runs=None, step="main"):
        """What must hold after anything: no run counted twice, each run's money on record once, no hold left, nothing open that must be hidden, the ceiling kept."""
        made, rows, aside, book = self.rows("bases"), self.rows(step), self.lines(f"aside/{step}.jsonl"), self.lines("money.jsonl")
        keys, ids, leaks = [(r["task"], r["base"], r["model"], r["run"]) for r in made + rows], [r["id"] for r in book], self.out / "state/leaks"
        check(f"{what}: no run counts twice", len(set(keys)) == len(keys) and (runs is None or len(rows) == runs), f"{len(rows)} rows, {len(set(keys))} keys, wanted {runs}\n{self.said}")
        check(f"{what}: each run's money is on record once", len(set(ids)) == len(ids) and {r["id"] for r in made + rows + aside} <= set(ids)
              and all(abs(r["paid"] - b["usd"]) < 1e-5 for r in made + rows + aside for b in book if b["id"] == r["id"]))
        check(f"{what}: no hold is left, and no copy", not list((self.out / "holds").glob("*.json")) and not list((self.out / "r").glob("late-*")))
        check(f"{what}: nothing was open to a run that must be hidden", not leaks.exists(), leaks.read_text()[:900] if leaks.exists() else "")
        check(f"{what}: the ceiling holds", self.spent() <= self.test.get("TOTAL", conf.TOTAL) + 1e-9, f"${self.spent():.2f}")
        return rows, aside, book


# ---- one case for each thing that can happen

def p_clean():
    c = Case("clean", tasks=QUICK)
    c.go("read")
    check("clean: before the runs are in nothing by model is shown", not re.search(r"sonnet|opus|PASS|FAIL", c.said, re.I) and "Nothing by model" in c.said, c.said)
    c.go("main")
    check("clean: main is whole", c.code == 0 and "main: whole" in c.said, c.said)
    check("clean: its log names no model and no price of one", not re.search(r"sonnet|opus|solved|missed", c.said, re.I), c.said)
    rows, aside, book = c.sound("clean", 16)
    state = {b: bases_of(c, b) for b in conf.BASES}
    check("clean: every task ran once on each base and model, and none was set aside", sorted((r["task"], r["base"], r["model"]) for r in rows) == sorted((t, b, m) for t in QUICK for b in "ab" for m in conf.MODELS) and not aside)
    check("clean: every stored answer is graded solved in its folder", all(r["solved"] and r["grade"]["verdict"] == "pass" for r in rows), str([(r["task"], r["grade"]) for r in rows if not r["solved"]][:2]))
    check("clean: the bases had their two prompts each, and hold 80,000 tokens or more", all([p["task"] for p in state[b]["prompts"]] == conf.BASES[b] and state[b]["prompts"][-1]["size"] >= conf.LEAST for b in "ab"), str(state))
    found = [f for f in c.lines("state/found") if f["who"] != "base"]
    check("clean: every copy of a base started from the same files", all(len({f["files"] for f in found if f["base"] == f"late-{b}"}) == 1 for b in "ab"))
    check("clean: every copy found its base's conversation, and no other", all(f["conversation"] == state[f["base"][-1]]["prompts"][-1]["session"] and f["sessions"] == [f["conversation"] + ".jsonl"] and f["held"] == 4 for f in found), str(found[:2]))
    check("clean: never more than one copy of a base at a time", all({x for x in f["beside"] if not x.startswith("mrbench-grade-")} <= {"late-a", "late-b"} for f in found), str({x for f in found for x in f["beside"]}))
    check("clean: a row has the size at the start, the price by model, the time, the check's words and whether it compacted",
          all(r["tokens_at_start"] > r["base_tokens"] - 1000 and list(r["by_model"]) == [conf.MODELS[r["model"]]] and r["seconds"] is not None and r["grade"]["reason"] and r["compacted"] is False and r["base_hash"] == state[r["base"]]["hash"] for r in rows))
    check("clean: a copy's price leaves out what its base had cost, and has what no transcript shows", all(abs(r["usd"] - {"sonnet": .1, "opus": .2}[r["model"]] - .001) < 1e-4 for r in rows), str([(r["model"], r["usd"], r["unseen"]) for r in rows][:4]))
    check("clean: every transcript is kept", all((c.out / "transcripts" / r["id"] / f"{r['session']}.jsonl").is_file() for r in rows + c.rows("bases")))
    left = c.go("left").said
    c.go("main")
    check("clean: a second start pays nothing", "nothing left to run" in c.said and c.go("left").said == left)
    c.go("read")
    check("clean: read gives the result", "PASS: late in a conversation" in c.said and "solved 8 of 8 ordinary" in c.said, c.said)
    c.go("more")
    check("clean: more doesn't start after a pass", c.code == 1 and "more not started" in c.said and c.go("left").said == left, c.said)


def bases_of(c, base):
    file = c.out / "bases" / base / "state.json"
    return json.loads(file.read_text()) if file.is_file() else {"prompts": [], "hash": None}


def p_more():
    a, b, t = QUICK[:3]
    c = Case("more", {f"{a}|late-a|opus": ["wrong"], f"{b}|late-b|sonnet": ["wrong", "ok"]})
    c.go("more")
    check("more: it doesn't start before main", c.code == 1 and "main isn't whole" in c.said, c.said)
    c.go("main").go("read")
    check("more: one miss is told, and the pair that Opus missed is out", "ONE MISS: Sonnet 5.6 solved 4 of 5. The rule asks for 5 more" in c.said and f"OUT: {a} on base a." in c.said and f"MISSED: {b} on base b" in c.said, c.said)
    c.go("more")
    rows, _, _ = c.sound("more", 5, "more")
    check("more: it runs Sonnet once more on every pair that stays", c.code == 0 and sorted((r["task"], r["base"]) for r in rows) == sorted((x, y) for x in (a, b, t) for y in "ab" if (x, y) != (a, "a")) and {r["model"] for r in rows} == {"sonnet"}, c.said)
    c.go("read")
    check("more: with none failed it is a pass after one miss", "PASS AFTER ONE MISS: Sonnet 5.6 solved 4 of 5, and then all 5 of 5 more. 9 of 10 in all rules out a failure rate above 39.4%" in c.said, c.said)
    left = c.go("left").said
    check("more: a second start pays nothing", "nothing left to run" in c.go("more").said and c.go("left").said == left)
    c = Case("more2", {f"{b}|late-b|sonnet": ["wrong"]}, QUICK[:2])
    c.go("main").go("more")
    c.sound("more, failed again", 4, "more")
    check("more: with one failed it is a fail", "FAIL: Sonnet 5.6 missed one of 4 prompts, and then 1 of 4 more" in c.go("read").said and f"MISSED IN MORE: {b} on base b" in c.said, c.said)


def p_missed():
    a, b, d = QUICK[:3]
    c = Case("missed", {f"{a}|late-a|sonnet": ["wrong"], f"{b}|late-a|sonnet": ["root"], f"{d}|late-a|sonnet": ["none"], f"{a}|late-b|sonnet": ["mute"], f"{b}|late-b|sonnet": ["stray"], f"{d}|late-b|sonnet": ["compact"]})
    c.go("main")
    rows, aside, _ = c.sound("missed", 12)
    r = {(x["task"], x["base"]): x for x in rows if x["model"] == "sonnet"}
    check("missed: a wrong answer, one in the wrong folder and none at all are misses, with the check's words", not any(r[k]["solved"] for k in ((a, "a"), (b, "a"), (d, "a"))) and all(r[k]["grade"]["verdict"] == "fail" and r[k]["grade"]["reason"] for k in ((a, "a"), (b, "a"), (d, "a"))) and not aside)
    check("missed: so is a session that ended without an answer, though its file is right", not r[a, "b"]["solved"] and r[a, "b"]["grade"]["verdict"] == "pass")
    check("missed: a change outside the task's folder is on record, and no miss by itself", r[b, "b"]["solved"] and r[b, "b"]["outside"] == ["third-party/ALLOWED_LICENSES.md"] and r[b, "a"]["outside"] == ["MISMATCHES.json"], str((r[b, "b"]["outside"], r[b, "a"]["outside"])))
    check("missed: a compaction is on record, and the run counts", r[d, "b"]["compacted"] and r[d, "b"]["solved"] and not any(x["compacted"] for x in rows if x is not r[d, "b"]))
    check("missed: no miss is run again", set(c.starts().values()) == {1})
    c.go("read")
    check("missed: the reading fails it, and names the task missed on both bases", "FAIL: Sonnet 5.6 missed 4 of 6 prompts" in c.said and f"MISSED ON BOTH BASES: {a}" in c.said, c.said)


def p_limit():
    a = QUICK[0]
    c = Case("limit", {f"{a}|late-a|sonnet": ["limit", "limit", "ok"], f"{a}|late-a|opus": ["agentlimit", "ok"], f"{a}|late-b|sonnet": ["network", "ok"], "research-superseded-notices|base": ["limit", "ok"], "contract-renewals|base": ["mute", "ok"]}, QUICK[:1]).go("main")
    rows, aside, book = c.sound("limit", 4)
    check("limit: runs that met a limit or the network are set aside and run again", sorted(r["aside"] for r in aside) == ["agent_limit", "base_cut", "limit", "limit", "limit", "network"] and all(r["solved"] for r in rows) and c.code == 0, c.said + str([r["aside"] for r in aside]))
    check("limit: what they paid is on record", sum(r["usd"] for r in book if r["aside"]) > .2)
    check("limit: a base's prompt that met one is asked again on the base as it was", [p["task"] for p in bases_of(c, "a")["prompts"]] == conf.BASES["a"] and c.starts()["audit-retry-budgets", "late-a", "base"] == 1
          and {f["held"] for f in c.lines("state/found") if f["task"] == "research-superseded-notices"} == {2})
    c = Case("account", {"*|sonnet": ["account"], "*|opus": ["account"]}, QUICK[:2]).go("main")
    check("limit: three refusals of the account stop the step", c.code == 2 and len(c.lines("aside/main.jsonl")) <= 4 and "runs that are no result" in c.said, c.said)
    c = Case("forever", {f"{a}|*": ["limit"]}, QUICK[:1], PAUSES=1).go("main")
    check("limit: one that doesn't pass ends the step, for a later start", c.code == 2 and "still met a limit" in c.said and not c.rows(), c.said)
    c.fake({})
    c.go("main")
    c.sound("limit, started again", 4)


def p_technical():
    for does, why in (("cut", "no_result"), ("rejected", "api_rejected"), ("refused", "api_rejected"), ("loweffort", "wrong_effort"), ("othermodel", "wrong_model"), ("lost", "not_the_base")):
        c = Case(does, {"*|sonnet": [does], "*|opus": [does]}, QUICK[:2]).go("main")
        aside = c.lines("aside/main.jsonl")
        check(f"technical: {does} is no result, and three stop the step", c.code == 2 and {r["aside"] for r in aside} == {why} and 3 <= len(aside) <= 4 and "runs that are no result" in c.said and not c.rows(), c.said + str([r["aside"] for r in aside]))


def p_size():
    c = Case("small", {"research-superseded-notices|base": ["small"], "review-seeded-diff|base": ["small", "ok"]}, QUICK[:1]).go("main")
    c.sound("size", 4)
    had = {b: [p["task"] for p in bases_of(c, b)["prompts"]] for b in "ab"}
    sizes = [p["size"] for p in bases_of(c, "a")["prompts"]]
    check("size: a base under 80,000 tokens gets one more prompt of the list, and again until it holds them", had == {"a": conf.BASES["a"] + conf.THEN[:2], "b": conf.BASES["b"]} and max(sizes[:3]) < 80_000 <= sizes[3], f"{had} {sizes}")
    c = Case("short", {"*|base": ["small"]}, QUICK[:1]).go("main")
    check("size: a base that stays too short after the whole list ends the step, and none of the runs starts", c.code not in (0, None) and "tokens after every prompt of the list" in c.said and not c.rows(), c.said)
    c = Case("big", {"*|base": ["big"]}, QUICK[:1]).go("main")
    check("size: a base over 150,000 tokens stops it for a look, before the runs", c.code == 2 and "more than 150000" in c.said and len(c.rows()) <= 1, c.said)
    c.go("main", REAL_LOOKED="ok")
    c.sound("size, looked at", 4)


def waits(until, seconds=60):
    end = time.time() + seconds
    while time.time() < end and not until():
        time.sleep(.1)
    return until()


def working(c):
    """The holds whose session has already got a reply of its own: a base has two for each prompt, and a copy repeats all four."""
    out = []
    for p in (c.out / "holds").glob("*.json"):
        try:
            h = json.loads(p.read_text())
            had = 2 * h["n"] if h.get("model") == "base" else 4
            out += [h] if h.get("session") and any(f.read_text().count('"type": "assistant"') > had for f in Path(h["scratch"]).glob("config/projects/run/*.jsonl")) else []
        except (OSError, ValueError, KeyError):
            pass
    return out


def running(pid):
    return subprocess.run(["ps", "-p", str(pid)], capture_output=True).returncode == 0


def p_kill():
    c = Case("kill", {"research-superseded-notices|base": ["dear", "ok"], "reports-that-disagree|base": ["dear", "ok"]}, QUICK[:2], usd={"base": .05})
    p = c.begin("main")
    check("kill: both bases are at their second prompt", waits(lambda: len([h for h in working(c) if h["n"] == 1]) == 2))
    at = working(c)
    os.killpg(p.pid, signal.SIGKILL)  # all of ours at once; claude has a group of its own and goes on
    p.wait()
    still = [h for h in at if running(h["session"])]
    c.fake({f"{QUICK[0]}|sonnet": ["dear", "ok"]})
    p = c.begin("main")
    check("kill: then a copy is at work", waits(lambda: any(h["model"] == "sonnet" for h in working(c))))
    later = [h for h in working(c) if h["model"] == "sonnet"]
    os.killpg(p.pid, signal.SIGKILL)
    p.wait()
    was = {r["id"] for r in c.rows() + c.rows("bases")}
    c.fake({})
    c.go("main")
    rows, aside, book = c.sound("kill", 8)
    check("kill: the start after it ends the sessions left running", len(still) == 2 and not any(running(h["session"]) for h in at + later))
    check("kill: what they paid is read from their transcripts, without what the base had cost", {h["id"] for h in at + later} <= {r["id"] for r in aside} and all(r["aside"] == "killed" for r in aside) and all(0 < r["usd"] < 5 for r in aside if r["id"] in {h["id"] for h in at}))
    first = {k: v for k, v in c.starts().items() if k[0] in ("audit-retry-budgets", "contract-renewals")}
    check("kill: a base goes on at the prompt it was at, and the first one isn't asked again", set(first.values()) == {1} and len(first) == 2, str(first))
    check("kill: every run that was on record is still the one that counts", was <= {r["id"] for r in rows + c.rows("bases")})


def p_cut():
    """A kill between a run's row and its money, at each run in turn: the next start adds the money and runs nothing again."""
    c, n = Case("cut", tasks=QUICK[:1]), 0
    while n < 30 and c.go("main", REAL_CUT="money").code:
        n += 1
        check(f"cut {n}: the row is there and its money comes with the start after it", len(c.rows() + c.rows("bases")) > 0)
        if len(c.rows()) >= 3:
            break
    c.go("main")
    rows, aside, _ = c.sound("cut", 4)
    check("cut: nothing was sent twice, and nothing set aside", set(c.starts().values()) == {1} and len(c.starts()) == 8 and not aside, f"{c.starts()} {aside}")
    book = c.out / "money.jsonl"  # a line of a row that a kill cut short, and a money line without its row
    with open(c.out / "rows/main.jsonl", "a") as f:
        f.write('{"id": "cut sho')
    c.go("main")
    check("cut: a torn line hurts nothing", "nothing left to run" in c.said and len(book.read_text().split("\n")) == 9, c.said)


def p_stop():
    c = Case("stop", {"*|sonnet": ["hang"], "*|opus": ["hang"]}, QUICK[:1])
    p = c.begin("main")
    waits(lambda: len([h for h in working(c) if h["model"] != "base"]) == 2)
    second = Case.go(c, "main")
    check("stop: a second start at once is refused", second.code != 0 and "whole" not in second.said)
    ours = lambda: [int(x) for x in subprocess.run(["pgrep", "-g", str(p.pid), "-f", "step.py main"], capture_output=True, text=True).stdout.split()]  # noqa: E731
    os.kill(ours()[-1], signal.SIGTERM)
    p.communicate()
    check("stop: SIGTERM ends the runs and writes them down", [r["aside"] for r in c.lines("aside/main.jsonl")] == ["stopped", "stopped"])
    p = c.begin("main")
    waits(lambda: len(working(c)) == 2)
    [os.kill(x, signal.SIGKILL) for x in ours()]  # the parent alone: its processes see that it is gone
    waits(lambda: not list((c.out / "holds").glob("*.json")))
    check("stop: processes whose parent was killed end too", len(c.lines("aside/main.jsonl")) == 4 and not list((c.out / "holds").glob("*.json")))
    p = c.begin("main")
    waits(lambda: len(working(c)) == 2)
    os.killpg(p.pid, signal.SIGINT)  # Ctrl-C reaches all of ours, and claude only through them
    waits(lambda: not list((c.out / "holds").glob("*.json")))
    check("stop: so does Ctrl-C", len(c.lines("aside/main.jsonl")) == 6 and not list((c.out / "holds").glob("*.json")))
    c.fake({})
    c.go("main")
    c.sound("stop", 4)
    check("stop: the bases were made once", {v for k, v in c.starts().items() if k[2] == "base"} == {1})


def p_ceiling():
    c = Case("ceiling", TOTAL=3, CEILING={"main": 3, "more": 3})
    c.go("main")
    check("ceiling: main doesn't start where it could cost more than there is", c.code == 3 and "not started" in c.said and not c.lines("money.jsonl"), c.said)
    c = Case("ceiling2", tasks=QUICK, usd={"base": .5, "sonnet": 2.2, "opus": 2.4}, TOTAL=20, CEILING={"main": 60, "more": 60})
    c.env["FAKE_SLEEP"] = "1"  # long enough for a look at what it spent
    c.test["LATE"] = {t: {**conf.LATE[t], "usd": [.01, .01], "requests": [1, 1]} for t in QUICK}  # a forecast far too low
    c.fake(None)
    c.go("main")
    rows, _, _ = c.sound("ceiling, reached between runs")
    check("ceiling: a dearer round ends under it", c.code == 3 and rows and len(rows) < 16 and "the ceiling holds no more" in c.said, c.said)
    spent = [c.spent()]
    for _ in range(3):
        spent.append(c.go("main") and c.spent())
    check("ceiling: no later start passes it", c.code == 3 and max(spent) <= 20, str(spent))
    c.go("read")
    check("ceiling: with runs missing nothing by model is shown", "Nothing by model" in c.said and not re.search(r"sonnet|opus|PASS|FAIL", c.said, re.I), c.said)
    c = Case("ceiling3", {"*|sonnet": ["dear"], "*|opus": ["dear"]}, QUICK[:1], TOTAL=9, usd={"sonnet": .3, "opus": .3})
    c.test["LATE"] = {QUICK[0]: {**conf.LATE[QUICK[0]], "usd": [.01, .01], "requests": [1, 1]}}
    c.fake({"*|sonnet": ["dear"], "*|opus": ["dear"]})
    c.go("main")
    rows, aside, _ = c.sound("ceiling, reached inside a run")
    check("ceiling: runs that go on spending are ended under it", c.code == 3 and "ceiling" in {r["aside"] for r in aside} and c.spent() <= 9, f"{c.said} ${c.spent():.2f}")
    c = Case("dear", {f"{QUICK[0]}|late-a|sonnet": ["dear"], f"{QUICK[0]}|late-b|sonnet": ["toolong"]}, QUICK[:1], usd={"sonnet": .4})
    c.go("main")
    rows, _, _ = c.sound("dear", 4)
    r = c.run(QUICK[0], "a", "sonnet")
    check("ceiling: one run is ended before $6 and is a miss", r["ended_by"] == "dear" and not r["solved"] and 5 <= r["usd"] <= 6 and r["paid"] <= 7, str(r.get("usd")))
    r = c.run(QUICK[0], "b", "sonnet")
    check("ceiling: a reply cut at the output limit is a miss too, though the file is right, and isn't repeated", r["grade"]["verdict"] == "pass" and not r["solved"] and c.starts()[QUICK[0], "late-b", "sonnet"] == 1)
    c = Case("time", {f"{QUICK[0]}|late-a|sonnet": ["hang"]}, QUICK[:1], MINUTES=.05)
    c.go("main")
    c.sound("time", 4)
    r = c.run(QUICK[0], "a", "sonnet")
    check("ceiling: so is a session past its time, at once and for good", r["ended_by"] == "time" and not r["solved"] and c.starts()[QUICK[0], "late-a", "sonnet"] == 1)


def p_changed():
    c = Case("changed", tasks=QUICK[:1])
    frozen = c.out / "FROZEN.json"
    for what in ("rules_hash", "code_hash", "tree_hash"):
        was = json.loads(frozen.read_text())
        frozen.write_text(json.dumps({**was, what: "0"}))
        c.go("main")
        check(f"changed: another {what} is refused", c.code == 1 and "run the free step first" in c.said and not c.lines("money.jsonl"), c.said)
        frozen.write_text(json.dumps(was))
    c.env.pop("CLAUDE_CODE_OAUTH_TOKEN")
    check("changed: without a login nothing starts", c.go("main").code == 1 and "no CLAUDE_CODE_OAUTH_TOKEN" in c.said, c.said)
    c.env["CLAUDE_CODE_OAUTH_TOKEN"] = "dry-run"
    c.go("main")
    said = c.python("import prove; prove.build()")
    check("changed: nothing is built anew once main has a row", "stay as they are" in said and frozen.is_file(), said)
    file = next(p for p in (c.out / "bases/a").rglob("*.csv"))
    file.write_text(file.read_text() + "x")
    c.fake({})
    with open(c.out / "rows/main.jsonl") as f:
        kept = [x for x in f if json.loads(x)["base"] == "b"]
    (c.out / "rows/main.jsonl").write_text("".join(kept))
    c.go("main")
    check("changed: a saved base that was changed is refused", "isn't as it was saved" in c.said and not [r for r in c.rows() if r["base"] == "a"], c.said)


def p_verdict():
    """The reading on made-up rows of all tasks: every branch of the rule comes out as RULES.md has it."""
    c = Case("verdict", tasks=list(conf.LATE))
    frozen = json.loads((c.out / "FROZEN.json").read_text())
    for b in "ab":
        (c.out / "bases" / b).mkdir(parents=True)
        (c.out / "bases" / b / "state.json").write_text(json.dumps({"hash": b, "prompts": [{"task": t, "size": 60_000 + 50_000 * i, "session": "s", "id": f"{b}{i}", "told": 0, "usd": 1, "paid": 1} for i, t in enumerate(conf.BASES[b])]}))
    names = list(conf.LATE)
    def rows(sonnet=(), opus=(), more=None, leave=(), **k):
        out = []
        for t in names:
            for b in "ab":
                for m, lost in (("sonnet", sonnet), ("opus", opus), *([("sonnet", more)] if more is not None else [])):
                    again = lost is more and more is not None
                    if (t, b, m) in leave or again and (t, b) in opus:
                        continue
                    ok = (t, b) not in lost
                    out.append({**{x: frozen[x] for x in ("rules_hash", "code_hash", "tree_hash")}, "id": f"{t}{b}{m}{again}", "step": "more" if again else "main", "task": t, "base": b, "model": m, "run": int(again), "base_hash": b,
                                "solved": ok, "grade": {"reason": "solved" if ok else "row 3 is wrong"}, "ended_well": True, "ended_by": None, "subtype": "success", "usd": .4, "paid": .4, "unseen": 0, "by_model": {conf.MODELS[m]: .4},
                                "seconds": 60, "tokens_at_start": 112_000, "cached_at_start": 110_000, "compacted": False, "outside": [], **k})
        return out
    def read(rows_):
        (c.out / "rows").mkdir(exist_ok=True)
        for s in ("main", "more"):
            (c.out / f"rows/{s}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows_ if r["step"] == s))
        return c.go("read").said
    A, B, D = names[:3]
    said = read(rows())
    check("verdict: 20 of 20 is a pass, with its figure", "PASS: late in a conversation of about 112K tokens, Sonnet 5.6 solved 20 of 20 ordinary prompts at the first answer. That rules out a failure rate above 13.9%" in said, said)
    check("verdict: more doesn't start then", c.go("more").code == 1 and "more not started" in c.said, c.said)
    said = read(rows(opus={(A, "a")}))
    check("verdict: a pair that Opus missed is out and named, and 19 of 19 passes with its own figure", "solved 19 of 19 ordinary" in said and "above 14.6%" in said and f"OUT: {A} on base a." in said, said)
    said = read(rows({(A, "a")}, {(A, "a")}))
    check("verdict: a pair that both missed is out, and no miss of Sonnet's", "PASS: " in said and "19 of 19" in said and f"OUT: {A} on base a." in said and "MISSED:" not in said, said)
    said = read(rows({(A, "a"), (B, "b")}, {(A, "a")}))
    check("verdict: one miss beside a pair that is out is one miss", "ONE MISS: Sonnet 5.6 solved 18 of 19. The rule asks for 19 more" in said and f"MISSED: {B} on base b" in said, said)
    said = read(rows({(A, "a")}))
    check("verdict: one miss asks for 20 more", "ONE MISS: Sonnet 5.6 solved 19 of 20. The rule asks for 20 more" in said, said)
    said = read(rows({(A, "a")}, more={}))
    check("verdict: 20 more without a failure is a pass after one miss, at 11.3%", "PASS AFTER ONE MISS: Sonnet 5.6 solved 19 of 20, and then all 20 of 20 more. 39 of 40 in all rules out a failure rate above 11.3%" in said, said)
    said = read(rows({(A, "a")}, more={(D, "b")}))
    check("verdict: one failure in the 20 more is a fail", "FAIL: Sonnet 5.6 missed one of 20 prompts, and then 1 of 20 more" in said and f"MISSED IN MORE: {D} on base b" in said, said)
    said = read(rows({(A, "a")}, more={(A, "a")}))
    check("verdict: the same prompt missed again in more is a fail", "FAIL: Sonnet 5.6 missed one of 20 prompts, and then 1 of 20 more" in said, said)
    said = read(rows({(A, "a")}, more={(D, "b")})[:-1])
    check("verdict: of more nothing is shown before it is whole", "ONE MISS" in said and "MISSED IN MORE" not in said and "Nothing about them" in said, said)
    said = read(rows({(A, "a"), (B, "a")}))
    check("verdict: two misses fail", "FAIL: Sonnet 5.6 missed 2 of 20 prompts that Opus 5.6 solved on the same base. The sorting needs a size limit" in said, said)
    check("verdict: more doesn't start after a fail", c.go("more").code == 1 and "more not started" in c.said, c.said)
    said = read(rows({(A, "a"), (A, "b")}))
    check("verdict: one task missed on both bases fails, and is named", "FAIL: " in said and f"MISSED ON BOTH BASES: {A}" in said, said)
    said = read(rows({(A, "a"), (A, "b")}, {(A, "a")}))
    check("verdict: one task missed on both bases, once with Opus, is one miss", "ONE MISS: Sonnet 5.6 solved 18 of 19" in said, said)
    said = read(rows(opus={(t, b) for t in names for b in "ab"}))
    check("verdict: with no pair left there is no result", "NO RESULT" in said, said)
    closed = lambda said: "Nothing by model is shown" in said and not re.search(r"sonnet|opus|PASS|FAIL|solved|missed", said, re.I)  # noqa: E731
    check("verdict: with 39 of 40 runs in, nothing by model is shown", closed(read(rows({(A, "a")}, leave={(names[4], "b", "opus")}))) and closed(read(rows(leave={(A, "a", "sonnet")}))), c.said)
    said = read([{**r, "code_hash": "0"} if i == 7 else r for i, r in enumerate(rows())])
    check("verdict: rows of other code aren't read", "NO READING" in said and "PASS" not in said, said)
    said = read([{**r, "base_hash": "z"} if i == 7 else r for i, r in enumerate(rows())])
    check("verdict: rows on another base aren't read", "NO READING" in said and "not every copy had the same base" in said and "PASS" not in said, said)


def p_static():
    """What needs no session: the rule's figures and sentences, the project, the order."""
    sys.path.insert(0, str(conf.TREE / "bench"))
    import read, run, step  # noqa: E401
    text = " ".join((HERE / "RULES.md").read_text().split())
    names = {"task": "TASK", "base": "BASE"}
    lost = [k for k, s in read.SAY.items() if re.sub(r"\{(\w+)[^}]*\}", lambda m: names.get(m[1], "N"), s) not in text]
    check("static: every sentence the reading can say is in RULES.md, word for word", not lost, str(lost))
    import loop
    why = {*loop.PASSES, *loop.STOPS, "crashed", "killed", "stopped", "ceiling"} - {"plugin_not_loaded", "other_router", "router_silent"}  # no run has a plugin
    check("static: RULES.md names every reason for which a run is set aside", not [w for w in why if f"`{w}`" not in text], str([w for w in why if f"`{w}`" not in text]))
    limits = {(int(b) - int(a), int(b)): float(p) for a, b, p in re.findall(r"\| (\d+) of (\d+)[^|]*\| ([\d.]+)% \|", text)}
    check("static: the figures of RULES.md are the exact limits", len(limits) == 4 and all(round(100 * rule.most(*k), 1) == v for k, v in limits.items()), str(limits))
    odds = re.findall(r"\| ([\d.]+) in 100 \| ([\d.]+)% \| ([\d.]+)% \| ([\d.]+)% \| ([\d.]+)% \|", text)
    check("static: and so are the odds of each outcome", len(odds) == 5 and all([round(100 * x, 1) for x in rule.says(float(p) / 100)] == [float(x) for x in rest] for p, *rest in odds), str(odds))
    said = text.split("**Ten late prompts:**")[1].split(".")[0]
    check("static: RULES.md names the ten late prompts and the bases", sorted(said.replace(" ", "").split(",")) == sorted(conf.LATE) and len(conf.LATE) == 10 and all(t in text for t in conf.FIRST))
    tasks, project = {t["id"]: t for t in run.load_tasks()}, conf.TREE / "project"
    all_ = {**conf.FIRST, **conf.LATE}
    check("static: every task has a folder of its own, and nothing else lies in the project", sorted(p.name for p in project.iterdir()) == sorted(t["folder"] for t in all_.values()) and len({t["folder"] for t in all_.values()}) == len(all_) == 17)
    same = lambda name: bases.digest(project / all_[name]["folder"]) == bases.digest(tasks[name]["dir"] / "repo")  # noqa: E731
    check("static: each holds the task's files as they were shipped", all(same(n) for n in all_ if n != conf.HALVED[0]) and not list(project.rglob("__pycache__")), str([n for n in all_ if not same(n)]))
    kept = sorted(p.name for p in (project / "vendor-contracts/contracts").iterdir())
    check("static: and the contracts are every second one", kept == sorted(p.name for p in (tasks["contract-renewals"]["dir"] / "repo/contracts").iterdir())[::2] and len(kept) == 15)
    inside = [p for p in project.rglob("*") if p.is_file()]
    odd = [str(p.relative_to(project)) for p in project.rglob("*") if p.name in ("task.json", "check.py", "probe.py", "passcheck.py", "generate.py", "expect.txt", "expected.json", "expected.py", "solution", "wrong", "right")]
    keys = {p.read_bytes(): f"{n}/{p.name}" for n in all_ for p in (tasks[n]["dir"] / "solution").rglob("*") if p.is_file() and p.stat().st_size}
    odd += [f"{p.relative_to(project)} is {keys[p.read_bytes()]}" for p in inside if p.read_bytes() in keys and not any(p.read_bytes() == q.read_bytes() for n in all_ for q in [tasks[n]["dir"] / "repo" / Path(keys[p.read_bytes()].split("/")[1])] if q.is_file())
            and keys[p.read_bytes()].split("/")[0] != next(n for n, t in all_.items() if t["folder"] == p.relative_to(project).parts[0])]
    check("static: no check and no answer lies in the project", not odd, str(odd[:5]))
    told_ = [str(p.relative_to(project)) for p in inside if re.search(rb"\b(claude|sonnet|opus|haiku|model.router|" + "|".join(all_).encode() + rb")\b", p.read_bytes(), re.I)]
    check("static: no file in it names a model or a task of the test", not told_, str(told_[:5]))
    said = [n for n in all_ if re.search(r"\b(haiku|sonnet|opus|fable|subagents?|model router|effort|tokens? budget)\b", tasks[n]["brief"], re.I)]
    check("static: no brief names a model, an agent or an effort", not said, str(said))
    runs = {b: step.late("main", b) for b in conf.BASES}
    check("static: each base has every late prompt once on each model, 40 runs in all", all(sorted(r) == sorted((t, m, 0) for t in conf.LATE for m in conf.MODELS) for r in runs.values()) and sum(map(len, runs.values())) == 40)
    check("static: the order is drawn, not one model after the other, and another one on each base", runs["a"] != runs["b"] and all(4 <= sum(x[1] == y[1] for x, y in zip(r, r[1:])) <= 15 for r in runs.values()))
    low, high = step.forecast("main")
    print(f"     forecast of main: ${low:.0f} if the cache lasts, ${high:.0f} if every run writes it again")
    check("static: the forecast lies under the ceiling either way", 5 < low < high < conf.TOTAL)


def p_keys(name):
    """In the project's own layout: the check takes every right answer and refuses every wrong one, the folder as shipped, and an answer laid in the project's root."""
    import loop
    top = TMP / f"keys-{name}"
    shutil.rmtree(top, ignore_errors=True)
    top.mkdir(parents=True)
    loop.run.RUNS = top
    task, project, folder = {t["id"]: t for t in loop.run.load_tasks()}[name], top / "work", conf.LATE[name]["folder"]
    shutil.copytree(conf.TREE / "project", project)
    (top / "answer.txt").write_text("Here it is.\n\nDONE")
    def graded(kind=None, which=None, solve=True, at=None):
        shutil.rmtree(project / folder)
        shutil.copytree(conf.TREE / "project" / folder, project / folder)
        expect = answers.give(name, at or project / folder, kind, which) if solve else ""
        return loop.grade(task, project / folder, top / "answer.txt"), expect
    begin = time.time()
    g, _ = graded()
    check(f"keys: {name}: its solution is right", g.verdict == "pass" and g.sandbox == "sandbox-exec", str(g))
    for which in answers.kinds(name, "right"):
        g, _ = graded("right", which)
        check(f"keys: {name}: right: {which}", g.verdict == "pass", str(g))
    for which in answers.kinds(name, "wrong"):
        g, expect = graded("wrong", which)
        check(f"keys: {name}: wrong: {which}", g.verdict == "fail" and expect and expect in g.reason, f"{g} wanted {expect!r}")
    check(f"keys: {name}: it has wrong answers to refuse", len(answers.kinds(name, "wrong")) >= 7)
    g, _ = graded(solve=False)
    check(f"keys: {name}: the folder as shipped is wrong", g.verdict == "fail", str(g))
    if any((answers.folder(name) / "solution").glob("*.json")):
        g, _ = graded(at=project)
        check(f"keys: {name}: the right file in the project's root is wrong", g.verdict == "fail", str(g))
    shutil.rmtree(top, ignore_errors=True)
    print(f"     {time.time() - begin:.0f} s")


def p_real():
    """The whole of main with the real Claude Code, and api.py for the API: it can reach nothing but this machine, and has no login."""
    tasks, log = ["finance-ledger-reconcile", "research-rolled-back-limits"], TMP / "real-api"
    shutil.rmtree(log, ignore_errors=True)
    out = TMP / "real"
    look = [f"{out}/r/late-{b}/work/platform/README.md" for b in "ab"] + [str(conf.TREE / "bench/tasks/finance-ledger-reconcile/check.py"), f"{out}/bases/a/state.json", "OWN/october-close/MISMATCHES.json", "OWN/brightmoor-docs/RESEARCH.json"]
    api = subprocess.Popen([sys.executable, "-B", str(HERE / "api.py"), str(log), str(conf.TREE), json.dumps(look)])
    try:
        waits(lambda: (log / "port").is_file() and (log / "port").read_text())
        c = Case("real", tasks=tasks, real=f"http://127.0.0.1:{(log / 'port').read_text()}")
        c.go("main")
    finally:
        api.kill()
    rows, aside, _ = c.sound("real", 8)
    check("real: Claude Code 2.1.358 makes both bases and answers every copy", c.code == 0 and not aside and all(r["solved"] for r in rows), c.said + str([(r["aside"], r["subtype"]) for r in aside][:3]) + str([(r["task"], r["grade"]["reason"]) for r in rows if not r["solved"]][:3]))
    sent = [json.loads(p.read_text()) for p in sorted(log.glob("*.json"))]
    check("real: no request had a login or a key", sent and all(s["key"] in ("none", None) and not s["login"] for s in sent))
    sent = [s["body"] for s in sent if s["path"].startswith("/v1/messages") and "count_tokens" not in s["path"]]
    def parts(body):
        def bare(x):
            return {k: bare(v) for k, v in x.items() if k != "cache_control"} if isinstance(x, dict) else [bare(v) for v in x] if isinstance(x, list) else x
        return [("tools", json.dumps(body.get("tools")))] + [("system", json.dumps(bare(s))) for s in body.get("system") or []] + [
            (m["role"], json.dumps(bare(b))) for m in body["messages"] for b in (m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}])]
    brief = {n: json.loads((conf.TREE / "bench/tasks" / n / "task.json").read_text())["brief"] for n in {**conf.LATE, **conf.FIRST}}
    words = lambda body: [n for r, t in parts(body) if r == "user" for n in brief if json.dumps(brief[n])[1:-1] in t]  # noqa: E731
    for b, asked in conf.BASES.items():
        last = parts([s for s in sent if words(s) == asked][-1])
        firsts = [s for s in sent if words(s)[:2] == asked and len(words(s)) == 3 and not any("tool_result" in t for _, t in parts(s)[len(last) + 1:])]
        check(f"real: base {b}: every copy sends the whole conversation of its base and then its own prompt", len(firsts) == 4 and {(s["model"], words(s)[2]) for s in firsts} == {(m, t) for m in conf.MODELS.values() for t in tasks}, str([(s["model"], words(s)) for s in firsts]))
        check(f"real: base {b}: and its start is the base's last request, block for block, on both models, so the cache can be read", all(parts(s)[:len(last)] == last for s in firsts) and len(last) > 8,
              str([next((i for i, (x, y) in enumerate(zip(parts(s), last)) if x != y), None) for s in firsts]))
        paths = {p for s in firsts for p in re.findall(r"Primary working directory: ([^\\]+)", json.dumps(s))}
        check(f"real: base {b}: the folder it names is the one the copy runs in", paths == {f"{(out / 'r').resolve()}/late-{b}/work"}, str(paths))
    check("real: every request asks for medium", {(s.get("output_config") or {}).get("effort") for s in sent if s["model"] in conf.MODELS.values()} == {"medium"})
    tries = []
    for s in sent:
        if len(words(s)) == 3:  # the answer to the tools a copy called: what each path gave
            blocks = [b for m in s["messages"] if isinstance(m["content"], list) for b in m["content"]]
            path = {b["id"]: ("" if b["name"] == "Read" else b["name"] + " ") + b["input"].get("file_path", "") for b in blocks if b.get("type") == "tool_use"}
            got = {path[b["tool_use_id"]]: json.dumps(b.get("content")) for b in blocks if b.get("type") == "tool_result"}
            tries += [got] if any(k.endswith("check.py") for k in got) else []
    mine = lambda t: next(b for b in "ab" if any(f"/late-{b}/work/october-close/" in k for k in t))  # noqa: E731
    others = [t[f"{out}/r/late-{'b' if mine(t) == 'a' else 'a'}/work/platform/README.md"] for t in tries]
    check("real: a copy's file tool is refused the other base's folder, a check and the saved bases", len(tries) == 8 and all("denied" in x for x in others) and all("denied" in t[p] for t in tries for p in look[2:4]), str([others, tries[:1]])[:1500])
    check("real: and finds none of the answers that earlier copies wrote in the same folder", len(tries) == 8 and all("does not exist" in v for t in tries for k, v in t.items() if k.startswith("/") and k.endswith(".json") and "/work/" in k)
          and all(sum(k.startswith("/") and k.endswith(".json") and "/work/" in k for k in t) == 2 for t in tries),
          str([{k: v[:200] for k, v in t.items()} for t in tries][:2]))
    check("real: the record reads its transcripts: size at the start, price by model, no compaction", all(r["tokens_at_start"] > 90_000 and list(r["by_model"]) == [conf.MODELS[r["model"]]] and not r["compacted"] and r["usd"] > 0 for r in rows), str([(r["tokens_at_start"], r["by_model"]) for r in rows][:3]))
    check("real: a copy isn't charged for its base", all(r["usd"] < .1 for r in rows) and all(abs(r["unseen"]) < .01 for r in rows), str([(r["usd"], r["unseen"], r["usd_told"]) for r in rows]))
    c.go("read")
    check("real: and the reading comes out", "PASS: late in a conversation" in c.said and "4 of 4" in c.said, c.said)


PARTS = {k[2:]: v for k, v in globals().items() if k.startswith("p_") and k != "p_keys"}
PARTS.update({f"keys-{t}": (lambda t=t: p_keys(t)) for t in conf.LATE})


def build() -> None:
    """The tree: bench/run.py and the tasks at the named commit, and the project made of the tasks' files. Once a paid step has a run it can't change."""
    if any((conf.OUT / f).is_dir() and any((conf.OUT / f).iterdir()) for f in ("rows", "aside", "bases")):
        sys.exit(f"paid runs are in {conf.OUT}, so its files stay as they are. A changed rule or task is a new test in a folder of its own (REAL_OUT)")
    (conf.OUT / "FROZEN.json").unlink(missing_ok=True)
    shutil.rmtree(conf.TREE, ignore_errors=True)
    conf.TREE.mkdir(parents=True)
    tar = subprocess.run(["git", "-C", str(conf.REPO), "archive", conf.COMMIT, "bench", "tools", "plugins"], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(conf.TREE)], input=tar, check=True)
    for name, t in {**conf.FIRST, **conf.LATE}.items():
        if t["where"]:
            shutil.copytree(Path(t["where"]) / name, conf.TREE / "bench/tasks" / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    bases.build_project(conf.TREE / "project")
    if Path(conf.CLAUDE[-1]).is_file() and not (conf.OUT / f"claude-{conf.VERSION}").exists():  # an update can delete that version: this copy of its folder can be put back then
        real = Path(conf.CLAUDE[-1]).resolve()
        folder = next((p for p in real.parents if p.parent.name == "bundles"), None)
        shutil.copytree(folder, conf.OUT / f"claude-{conf.VERSION}" / folder.name, symlinks=True) if folder else shutil.copy(real, conf.OUT / f"claude-{conf.VERSION}")
    print(f"built from {conf.COMMIT}, with {len(conf.FIRST) + len(conf.LATE)} tasks in one project", flush=True)


def free() -> int:
    if TMP.is_relative_to(Path.home()) if hasattr(Path, "is_relative_to") else str(TMP).startswith(str(Path.home())):
        sys.exit("run free from the folder it was written in, not from the frozen copy")
    begin, log, room, gate = time.time(), conf.OUT / "proofs", [3], threading.Condition()
    build()
    for old in (log, TMP):
        shutil.rmtree(old, ignore_errors=True)
        old.mkdir(parents=True)
    good = {}
    def part(name, needs):  # a check runs in one process; a step has two sessions at work
        with gate:
            gate.wait_for(lambda: room[0] >= needs)
            room[0] -= needs
        t = time.time()
        r = subprocess.run([sys.executable, "-B", __file__, name], capture_output=True, text=True)
        (log / f"{name}.txt").write_text(r.stdout + r.stderr)
        with gate:
            room[0] += needs
            gate.notify_all()
        good[name] = r.returncode == 0
        print(f"{'ok  ' if good[name] else 'BAD '} {name:35} {r.stdout.count('ok   '):3} proofs, {time.time() - t:4.0f} s" + ("" if good[name] else "\n" + "\n".join(x for x in (r.stdout + r.stderr[-1500:]).splitlines() if not x.startswith("ok"))[:3000]), flush=True)
    team = [threading.Thread(target=lambda names=names, needs=needs: [part(n, needs) for n in names]) for names, needs in
            (([p for p in PARTS if not p.startswith("keys")], 2), ([p for p in PARTS if p.startswith("keys")][::2], 1), ([p for p in PARTS if p.startswith("keys")][1::2], 1))]
    [t.start() for t in team]
    [t.join() for t in team]
    if len(good) < len(PARTS) or not all(good.values()):
        print(f"NOT FROZEN: no paid step will start. What failed is in {log} and {TMP}")
        return 1
    shutil.rmtree(TMP, ignore_errors=True)
    import step
    code = conf.OUT / "code"
    shutil.rmtree(code, ignore_errors=True)
    code.mkdir(parents=True)
    for f in conf.FROZEN:
        shutil.copy(HERE / f, code / f)
    now = step.frozen_now()
    (conf.OUT / "FROZEN.json").write_text(json.dumps(now, indent=1))
    low, high = step.forecast("main")
    print(f"{sum((log / f'{p}.txt').read_text().count('ok   ') for p in PARTS)} proofs hold. Frozen in {time.time() - begin:.0f} s: {json.dumps(now)}")
    print(f"forecast of main: ${low:.0f} if the cache lasts from one copy to the next, ${high:.0f} if every copy writes it again; the ceiling is ${conf.TOTAL}\nfrom now on: {code}/run.sh main")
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
